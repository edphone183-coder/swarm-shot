"""SQLite memory store: experiment journal, frozen decisions, append-only trades, audit chain.

Guarantees (each one is tested in ``tests/test_memory.py``)
---------------------------------------------------------
* Survives restarts: SQLite file in WAL mode, foreign keys on, explicit transactions.
* **Frozen before reveal.** A decision (signal fields, feature snapshot, frozen prediction) is
  hashed (sha256 of canonical JSON) and committed to the hash-chained audit log *before* any
  outcome can be stored. A trade row is accepted only for an existing decision of the same
  experiment whose signal hash matches the trade's signal and whose audit sequence is earlier.
  NOTE: in a backtest both are written by the same process, so this proves ordering and
  immutability of the record, not that the producing code did not peek at the future -- that is
  what the prefix-invariance tests of the feature/strategy modules are for.
* **Append-only.** There is no update/delete API, and triggers abort UPDATE/DELETE on every data
  table. Losing trades cannot be dropped after the fact.
* **Tamper-evident.** ``audit_log.hash = sha256(prev_hash + event_json)``; decisions and trades
  carry content hashes whose batch digests are anchored in the audit log. ``audit_verify()``
  recomputes the chain; ``verify_all()`` also re-hashes decisions and trades. (A chain cannot by
  itself detect truncation of its newest rows: anchor ``audit_head()`` externally for that.)
* **Categories are never merged.** Every statistics query requires an experiment category
  (``summary(category)``); there is deliberately no all-categories headline number.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Sequence

import numpy as np

from mesone.core.types import Bars, BracketPlan, Rejection, Signal, Trade

from ._stats import wilson_interval
from .schema import CATEGORIES, GENESIS_HASH, LATEST_VERSION, MIGRATIONS, TRADE_COLUMNS

__all__ = ["MemoryStore", "FrozenDecisionError", "SimilarResult", "CATEGORIES", "canonical_json"]


class FrozenDecisionError(ValueError):
    """An outcome was offered without a matching decision frozen earlier."""


class SimilarResult(list):
    """``list[dict]`` of neighbours (nearest first) with a ``.summary`` dict attached."""

    summary: dict[str, Any]

    def __init__(self, rows: Iterable[dict[str, Any]] = (), summary: dict[str, Any] | None = None) -> None:
        super().__init__(rows)
        self.summary = summary or {}


# --------------------------------------------------------------------------------------
# canonical JSON + hashing
# --------------------------------------------------------------------------------------
def _jsonable(x: Any) -> Any:
    """Convert numpy scalars/arrays to plain JSON types. Non-finite floats become ``None``
    (JSON has no NaN). Unknown types raise ``TypeError`` instead of being silently stringified."""
    if x is None or isinstance(x, (str, bool)):
        return x
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        f = float(x)
        return f if math.isfinite(f) else None
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, np.ndarray):
        return [_jsonable(v) for v in x.tolist()]
    raise TypeError(f"value of type {type(x).__name__} is not JSON-serialisable: {x!r}")


def canonical_json(obj: Any) -> str:
    """Deterministic JSON: sorted keys, no whitespace, no NaN."""
    try:
        return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError):
        return json.dumps(_jsonable(obj), sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _opt_int(x: Any) -> int | None:
    return None if x is None else int(x)


def _signal_payload(sig: Signal) -> dict[str, Any]:
    return {
        "decision_idx": int(sig.decision_idx), "side": int(sig.side), "strategy": str(sig.strategy),
        "stop_ticks": int(sig.stop_ticks), "level_ticks": _opt_int(sig.level_ticks),
        "target_hint_ticks": _opt_int(sig.target_hint_ticks),
        "max_reward_ticks": _opt_int(sig.max_reward_ticks), "expiry_bars": int(sig.expiry_bars),
        "features": sig.features,
    }


def _decision_canonical(experiment_id: int, decision_ts: int, signal_json: str, prediction_json: str) -> str:
    # Equal to canonical_json({"decision_ts":…, "experiment_id":…, "frozen_prediction":…, "signal":…}).
    return (f'{{"decision_ts":{int(decision_ts)},"experiment_id":{int(experiment_id)},'
            f'"frozen_prediction":{prediction_json},"signal":{signal_json}}}')


def _row_digest(values: Sequence[Any]) -> str:
    """Digest of a trade row given values in TRADE_COLUMNS order WITHOUT the trailing row_sha256."""
    marks_at = TRADE_COLUMNS.index("marks_blob")
    vals = list(values)
    vals[marks_at] = hashlib.sha256(bytes(vals[marks_at])).hexdigest()
    return _sha(json.dumps(vals, separators=(",", ":"), allow_nan=False))


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


_TRADE_INSERT = (f"INSERT INTO {{table}} (id, {', '.join(TRADE_COLUMNS)}{{extra_cols}}) "
                 f"VALUES (?{', ?' * len(TRADE_COLUMNS)}{{extra_q}})")


class _SimilarityCache:
    """Columnar cache of closed trades' numeric decision features. Valid because trades are
    append-only: only rows with a larger id ever need to be loaded."""

    def __init__(self) -> None:
        self.last_id = 0
        self.n = 0
        self.meta: list[tuple[Any, ...]] = []      # (id, experiment_id, category, entry_ts, exit_ts, net, r, win, reason, side, strategy)
        self.cols: dict[str, list[float]] = {}


# --------------------------------------------------------------------------------------
# store
# --------------------------------------------------------------------------------------
class MemoryStore:
    """``MemoryStore(path)`` opens (and migrates) the journal database at ``path``.

    ``clock`` returns the wall-clock string stored in ``*_at`` columns (injectable for tests).
    ``synchronous`` is the SQLite durability level ("FULL" by default: an fsync per commit).
    """

    def __init__(self, path: str | os.PathLike[str], *, clock: Callable[[], str] | None = None,
                 synchronous: str = "FULL", target_version: int | None = None) -> None:
        if synchronous.upper() not in ("OFF", "NORMAL", "FULL", "EXTRA"):
            raise ValueError("synchronous must be OFF, NORMAL, FULL or EXTRA")
        self.path = str(path)
        self._clock = clock or _utc_now
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path, isolation_level=None)   # explicit transactions only
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.execute(f"PRAGMA synchronous={synchronous.upper()}")
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._in_tx = False
        self._sim = _SimilarityCache()
        self._migrate(LATEST_VERSION if target_version is None else int(target_version))

    # ---- lifecycle ------------------------------------------------------------------------
    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None  # type: ignore[assignment]

    def __enter__(self) -> "MemoryStore":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        """One explicit write transaction; nested use joins the outer transaction."""
        if self._in_tx:
            yield self._conn
            return
        self._conn.execute("BEGIN IMMEDIATE")
        self._in_tx = True
        try:
            yield self._conn
            self._conn.execute("COMMIT")
        except BaseException:
            self._conn.execute("ROLLBACK")
            raise
        finally:
            self._in_tx = False

    # ---- schema ---------------------------------------------------------------------------
    def schema_version(self) -> int:
        row = self._conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_version").fetchone()
        return int(row[0])

    def _migrate(self, target: int) -> None:
        self._conn.execute("CREATE TABLE IF NOT EXISTS schema_version ("
                           "version INTEGER PRIMARY KEY, description TEXT NOT NULL, applied_at TEXT NOT NULL)")
        current = self.schema_version()
        if current > LATEST_VERSION:
            raise RuntimeError(f"database schema v{current} is newer than this code (v{LATEST_VERSION}); "
                               "refusing to open it")
        if target > LATEST_VERSION or target < current:
            raise ValueError(f"cannot migrate from v{current} to v{target} (forward-only, latest v{LATEST_VERSION})")
        for version, description, statements in MIGRATIONS:
            if version <= current or version > target:
                continue
            with self._tx() as c:                                   # DDL is transactional in SQLite
                for stmt in statements:
                    c.execute(stmt)
                c.execute("INSERT INTO schema_version (version, description, applied_at) VALUES (?, ?, ?)",
                          (version, description, self._clock()))

    def tables(self) -> list[str]:
        rows = self._conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
        return [r[0] for r in rows]

    # ---- audit log ------------------------------------------------------------------------
    def _audit_head_tx(self, c: sqlite3.Connection) -> tuple[int, str]:
        row = c.execute("SELECT seq, hash FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
        return (0, GENESIS_HASH) if row is None else (int(row[0]), str(row[1]))

    def _audit_insert_tx(self, c: sqlite3.Connection, event: dict[str, Any]) -> int:
        seq, prev = self._audit_head_tx(c)
        seq += 1
        ts = self._clock()
        event_json = canonical_json({"seq": seq, "ts": ts, "event": event})
        c.execute("INSERT INTO audit_log (seq, ts, event_json, prev_hash, hash) VALUES (?, ?, ?, ?, ?)",
                  (seq, ts, event_json, prev, _sha(prev + event_json)))
        return seq

    def audit_append(self, event: dict[str, Any]) -> int:
        """Append an event to the hash chain; returns its sequence number."""
        if not isinstance(event, dict):
            raise TypeError("audit event must be a dict")
        with self._tx() as c:
            return self._audit_insert_tx(c, _jsonable(event))

    def audit_head(self) -> tuple[int, str]:
        """(last seq, last hash). Store it somewhere external to detect truncation."""
        return self._audit_head_tx(self._conn)

    def audit_events(self, event_type: str | None = None) -> list[dict[str, Any]]:
        out = []
        for row in self._conn.execute("SELECT seq, ts, event_json, hash FROM audit_log ORDER BY seq"):
            event = json.loads(row["event_json"])["event"]
            if event_type is None or event.get("type") == event_type:
                out.append({"seq": row["seq"], "ts": row["ts"], "hash": row["hash"], "event": event})
        return out

    def audit_problems(self) -> list[str]:
        """Recompute the whole chain; return a description of every inconsistency found."""
        problems: list[str] = []
        prev, expected_seq = GENESIS_HASH, 1
        for seq, ts, event_json, prev_hash, digest in self._conn.execute(
                "SELECT seq, ts, event_json, prev_hash, hash FROM audit_log ORDER BY seq"):
            if seq != expected_seq:
                problems.append(f"audit seq {seq}: expected {expected_seq} (row missing or inserted)")
            if prev_hash != prev:
                problems.append(f"audit seq {seq}: prev_hash does not match the previous row")
            if _sha(str(prev_hash) + str(event_json)) != digest:
                problems.append(f"audit seq {seq}: hash mismatch (row altered)")
            try:
                body = json.loads(event_json)
                if body.get("seq") != seq or body.get("ts") != ts:
                    problems.append(f"audit seq {seq}: seq/ts columns disagree with the hashed event")
            except (ValueError, AttributeError):
                problems.append(f"audit seq {seq}: event_json is not valid JSON")
            prev, expected_seq = digest, seq + 1
        return problems

    def audit_verify(self) -> bool:
        """True iff the audit hash chain is intact."""
        return not self.audit_problems()

    # ---- experiments ----------------------------------------------------------------------
    def start_experiment(self, name: str, config: dict[str, Any], dataset_hash: str, code_version: str,
                         category: str) -> int:
        if category not in CATEGORIES:
            raise ValueError(f"unknown experiment category {category!r}; allowed: {CATEGORIES}")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("experiment name is required")
        if not isinstance(config, dict):
            raise TypeError("experiment config must be a dict")
        config_json = canonical_json(config)
        with self._tx() as c:
            eid = int(c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM experiments").fetchone()[0])
            c.execute("INSERT INTO experiments (id, name, category, config_json, dataset_hash, code_version, "
                      "created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (eid, name, category, config_json, str(dataset_hash), str(code_version), self._clock()))
            self._audit_insert_tx(c, {"type": "experiment_started", "experiment_id": eid, "name": name,
                                      "category": category, "dataset_hash": str(dataset_hash),
                                      "code_version": str(code_version), "config_sha256": _sha(config_json)})
        return eid

    def experiment(self, experiment_id: int) -> dict[str, Any]:
        row = self._conn.execute("SELECT * FROM experiments WHERE id = ?", (int(experiment_id),)).fetchone()
        if row is None:
            raise KeyError(f"no experiment {experiment_id}")
        out = dict(row)
        out["config"] = json.loads(out.pop("config_json"))
        return out

    def experiments(self, category: str) -> list[dict[str, Any]]:
        self._check_category(category)
        rows = self._conn.execute("SELECT id FROM experiments WHERE category = ? ORDER BY id", (category,))
        return [self.experiment(r[0]) for r in rows.fetchall()]

    @staticmethod
    def _check_category(category: Any) -> None:
        if category not in CATEGORIES:
            raise ValueError(f"a single experiment category is required, one of {CATEGORIES}; got {category!r}. "
                             "Categories are never merged into one number.")

    def _require_experiment(self, c: sqlite3.Connection, experiment_id: int) -> None:
        if c.execute("SELECT 1 FROM experiments WHERE id = ?", (int(experiment_id),)).fetchone() is None:
            raise KeyError(f"no experiment {experiment_id}")

    # ---- decisions (frozen BEFORE the outcome) --------------------------------------------
    @staticmethod
    def _decision_ts(signal: Signal, bars_ts: Any) -> int:
        """``bars_ts`` may be the decision bar's open timestamp, the bars' ts array, or a ``Bars``."""
        if isinstance(bars_ts, Bars):
            bars_ts = bars_ts.ts
        if isinstance(bars_ts, (int, np.integer)) and not isinstance(bars_ts, bool):
            return int(bars_ts)
        arr = np.asarray(bars_ts)
        if arr.ndim != 1 or not np.issubdtype(arr.dtype, np.integer):
            raise TypeError("bars_ts must be an int timestamp, an integer ts array or a Bars")
        if not 0 <= signal.decision_idx < len(arr):
            raise IndexError("signal.decision_idx is outside bars_ts")
        return int(arr[signal.decision_idx])

    def record_decision(self, experiment_id: int, signal: Signal, bars_ts: Any,
                        frozen_prediction: dict[str, Any] | None = None) -> int:
        """Freeze one decision. Must be called before its outcome is simulated/recorded."""
        return self.record_decisions_bulk(experiment_id, [signal], bars_ts, [frozen_prediction])[0]

    def record_decisions_bulk(self, experiment_id: int, signals: Sequence[Signal], bars_ts: Any,
                              frozen_predictions: Sequence[dict[str, Any] | None] | None = None) -> list[int]:
        """Freeze many decisions in ONE transaction with one audit entry. Returns their ids.

        ``bars_ts`` must be the bars' ts array or a ``Bars`` (indexed by each signal's
        ``decision_idx``); a single int timestamp is accepted only for a single signal.
        """
        signals = list(signals)
        if len(signals) > 1 and isinstance(bars_ts, (int, np.integer)):
            raise TypeError("bulk decisions need the bars' ts array (or Bars), not one timestamp")
        if frozen_predictions is None:
            frozen_predictions = [None] * len(signals)
        if len(frozen_predictions) != len(signals):
            raise ValueError("frozen_predictions must align with signals")
        if not signals:
            return []
        eid = int(experiment_id)
        now = self._clock()
        prepared = []
        for sig, pred in zip(signals, frozen_predictions):
            if not isinstance(sig, Signal):
                raise TypeError("record_decision needs a core.types.Signal")
            if pred is not None and not isinstance(pred, dict):
                raise TypeError("frozen_prediction must be a dict or None")
            ts = self._decision_ts(sig, bars_ts)
            payload = _signal_payload(sig)
            features_json = canonical_json(payload["features"])
            payload["features"] = json.loads(features_json)
            signal_json = canonical_json(payload)
            prediction_json = canonical_json(pred)
            digest = _sha(_decision_canonical(eid, ts, signal_json, prediction_json))
            prepared.append((ts, payload, features_json, prediction_json, _sha(signal_json), digest))
        with self._tx() as c:
            self._require_experiment(c, eid)
            first = int(c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM decisions").fetchone()[0])
            ids = list(range(first, first + len(prepared)))
            seq = self._audit_insert_tx(c, {
                "type": "decisions_frozen", "experiment_id": eid, "first_id": ids[0], "last_id": ids[-1],
                "n": len(ids), "digest": _sha("".join(p[5] for p in prepared))})
            c.executemany(
                "INSERT INTO decisions (id, experiment_id, decision_ts, decision_idx, side, strategy, stop_ticks, "
                "level_ticks, target_hint_ticks, max_reward_ticks, expiry_bars, features_json, "
                "frozen_prediction_json, signal_sha256, sha256, audit_seq, recorded_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(i, eid, ts, p["decision_idx"], p["side"], p["strategy"], p["stop_ticks"], p["level_ticks"],
                  p["target_hint_ticks"], p["max_reward_ticks"], p["expiry_bars"], fj, pj, ssha, dsha, seq, now)
                 for i, (ts, p, fj, pj, ssha, dsha) in zip(ids, prepared)])
        return ids

    def decisions(self, experiment_id: int) -> list[dict[str, Any]]:
        out = []
        for row in self._conn.execute("SELECT * FROM decisions WHERE experiment_id = ? ORDER BY id",
                                      (int(experiment_id),)):
            d = dict(row)
            d["features"] = json.loads(d.pop("features_json"))
            d["frozen_prediction"] = json.loads(d.pop("frozen_prediction_json"))
            out.append(d)
        return out

    # ---- trades (append-only outcomes) ----------------------------------------------------
    @staticmethod
    def _trade_values(eid: int, decision_id: int, decision_sha: str, seq: int, trade: Trade,
                      extra: dict[str, Any] | None, now: str) -> list[Any]:
        p = trade.plan
        if int(p.net_risk_cents) <= 0:
            raise ValueError("trade has non-positive planned net risk; refusing to record it")
        net, risk = int(trade.net_pnl_cents), int(p.net_risk_cents)
        marks = np.asarray(trade.marks_cents, dtype="<i8").tobytes()
        vals: list[Any] = [
            eid, int(decision_id), decision_sha, seq,
            int(trade.signal.side), str(trade.signal.strategy), int(trade.signal.decision_idx),
            int(p.entry_ticks), int(p.stop_ticks), int(p.target_ticks), int(p.risk_ticks), int(p.reward_ticks),
            int(p.qty), int(p.gross_risk_cents), int(p.gross_reward_cents), risk, int(p.net_reward_cents),
            float(p.planned_rr),
            int(trade.fill_idx), int(trade.exit_idx), int(trade.entry_ts), int(trade.exit_ts),
            int(trade.exit_ticks), str(trade.exit_reason), int(bool(trade.ambiguous_same_bar)),
            int(trade.pnl_ticks), int(trade.gross_pnl_cents), int(trade.cost_cents), net,
            int(trade.mfe_ticks), int(trade.mae_ticks), int(trade.bars_held),
            net / risk, int(net > 0), marks, canonical_json(extra or {}), now,
        ]
        vals.append(_row_digest(vals))
        return vals

    def _record_outcomes(self, table: str, experiment_id: int,
                         items: Iterable[tuple[Any, ...]], scenario: str | None) -> list[int]:
        eid = int(experiment_id)
        batch: list[tuple[int, Trade, dict[str, Any] | None]] = []
        for item in items:
            if len(item) == 2:
                did, trade, extra = item[0], item[1], None
            elif len(item) == 3:
                did, trade, extra = item
            else:
                raise ValueError("each item must be (decision_id, trade) or (decision_id, trade, extra)")
            if not isinstance(trade, Trade):
                raise TypeError("outcome must be a core.types.Trade")
            if extra is not None and not isinstance(extra, dict):
                raise TypeError("extra must be a dict or None")
            batch.append((int(did), trade, extra))
        if not batch:
            return []
        now = self._clock()
        with self._tx() as c:
            self._require_experiment(c, eid)
            frozen: dict[int, sqlite3.Row] = {}
            wanted = sorted({b[0] for b in batch})
            for k in range(0, len(wanted), 500):
                chunk = wanted[k:k + 500]
                q = ("SELECT id, experiment_id, decision_ts, signal_sha256, sha256, audit_seq FROM decisions "
                     f"WHERE id IN ({','.join('?' * len(chunk))})")
                for row in c.execute(q, chunk):
                    frozen[int(row["id"])] = row
            seq = self._audit_head_tx(c)[0] + 1
            first = int(c.execute(f"SELECT COALESCE(MAX(id), 0) + 1 FROM {table}").fetchone()[0])
            rows, digests = [], []
            for offset, (did, trade, extra) in enumerate(batch):
                d = frozen.get(did)
                if d is None:
                    raise FrozenDecisionError(f"decision {did} does not exist: record_decision must come first")
                if int(d["experiment_id"]) != eid:
                    raise FrozenDecisionError(f"decision {did} belongs to experiment {d['experiment_id']}, not {eid}")
                payload = _signal_payload(trade.signal)
                if _sha(canonical_json(payload)) != d["signal_sha256"]:
                    raise FrozenDecisionError(f"trade signal differs from the signal frozen as decision {did}")
                if int(trade.entry_ts) <= int(d["decision_ts"]):
                    raise FrozenDecisionError(f"trade entry_ts is not after the decision bar of decision {did}")
                vals = self._trade_values(eid, did, d["sha256"], seq, trade, extra, now)
                digests.append(vals[-1])
                rows.append([first + offset, *vals] + ([scenario] if scenario is not None else []))
            ids = [r[0] for r in rows]
            event = {"type": "trades_recorded", "table": table, "experiment_id": eid, "first_id": ids[0],
                     "last_id": ids[-1], "n": len(ids), "digest": _sha("".join(digests))}
            if scenario is not None:
                event["scenario"] = scenario
            assert self._audit_insert_tx(c, event) == seq
            c.executemany(_TRADE_INSERT.format(table=table, extra_cols=", scenario" if scenario is not None else "",
                                               extra_q=", ?" if scenario is not None else ""), rows)
        return ids

    def record_trade(self, experiment_id: int, decision_id: int, trade: Trade,
                     extra: dict[str, Any] | None = None) -> int:
        """Record the outcome of a previously frozen decision (exactly one trade per decision)."""
        return self._record_outcomes("trades", experiment_id, [(decision_id, trade, extra)], None)[0]

    def record_trades_bulk(self, experiment_id: int, items: Iterable[tuple[Any, ...]]) -> list[int]:
        """``items``: ``(decision_id, trade)`` or ``(decision_id, trade, extra)``. One transaction,
        one audit entry, ``executemany``: tens of thousands of rows per second."""
        return self._record_outcomes("trades", experiment_id, items, None)

    def record_shadow_trade(self, experiment_id: int, decision_id: int, trade: Trade, scenario: str,
                            extra: dict[str, Any] | None = None) -> int:
        """Hypothetical outcome of a frozen decision under a named scenario (never mixed with ``trades``)."""
        return self.record_shadow_trades_bulk(experiment_id, [(decision_id, trade, extra)], scenario)[0]

    def record_shadow_trades_bulk(self, experiment_id: int, items: Iterable[tuple[Any, ...]],
                                  scenario: str) -> list[int]:
        if not isinstance(scenario, str) or not scenario.strip():
            raise ValueError("a shadow trade needs a scenario name")
        return self._record_outcomes("shadow_trades", experiment_id, items, scenario)

    def _outcome_dicts(self, table: str, experiment_id: int) -> list[dict[str, Any]]:
        q = (f"SELECT t.*, e.category, d.decision_ts, d.level_ticks, d.target_hint_ticks, d.max_reward_ticks, "
             f"d.expiry_bars, d.stop_ticks AS signal_stop_ticks, d.features_json, d.frozen_prediction_json "
             f"FROM {table} t JOIN decisions d ON d.id = t.decision_id JOIN experiments e ON e.id = t.experiment_id "
             f"WHERE t.experiment_id = ? ORDER BY t.id")
        out = []
        for row in self._conn.execute(q, (int(experiment_id),)):
            d = dict(row)
            d["marks_cents"] = np.frombuffer(d.pop("marks_blob"), dtype="<i8").tolist()
            d["extra"] = json.loads(d.pop("extra_json"))
            d["features"] = json.loads(d.pop("features_json"))
            d["frozen_prediction"] = json.loads(d.pop("frozen_prediction_json"))
            d["ambiguous_same_bar"] = bool(d["ambiguous_same_bar"])
            d["win"] = bool(d["win"])
            out.append(d)
        return out

    def trades(self, experiment_id: int) -> list[dict[str, Any]]:
        """Every recorded trade of ONE experiment, as plain dicts (winners and losers alike)."""
        return self._outcome_dicts("trades", experiment_id)

    def shadow_trades(self, experiment_id: int) -> list[dict[str, Any]]:
        return self._outcome_dicts("shadow_trades", experiment_id)

    def trade_objects(self, experiment_id: int, table: str = "trades") -> list[Trade]:
        """Rebuild ``core.types.Trade`` objects (signal, plan and marks included) for one experiment."""
        if table not in ("trades", "shadow_trades"):
            raise ValueError("table must be 'trades' or 'shadow_trades'")
        out = []
        for d in self._outcome_dicts(table, experiment_id):
            sig = Signal(d["decision_idx"], d["side"], d["strategy"], d["signal_stop_ticks"], d["level_ticks"],
                         d["target_hint_ticks"], d["max_reward_ticks"], d["expiry_bars"], d["features"])
            plan = BracketPlan(d["side"], d["entry_ticks"], d["stop_ticks"], d["target_ticks"], d["risk_ticks"],
                               d["reward_ticks"], d["qty"], d["gross_risk_cents"], d["gross_reward_cents"],
                               d["net_risk_cents"], d["net_reward_cents"], d["planned_rr"])
            out.append(Trade(sig, plan, d["fill_idx"], d["exit_idx"], d["entry_ts"], d["exit_ts"], d["exit_ticks"],
                             d["exit_reason"], d["ambiguous_same_bar"], d["pnl_ticks"], d["gross_pnl_cents"],
                             d["cost_cents"], d["net_pnl_cents"], d["mfe_ticks"], d["mae_ticks"], d["bars_held"],
                             np.asarray(d["marks_cents"], dtype=np.int64)))
        return out

    # ---- rejections -----------------------------------------------------------------------
    def record_rejection(self, experiment_id: int, rejection: Rejection, decision_id: int | None = None,
                         decision_ts: int | None = None) -> int:
        return self.record_rejections_bulk(experiment_id, [rejection], [decision_id], [decision_ts])[0]

    def record_rejections_bulk(self, experiment_id: int, rejections: Sequence[Rejection],
                               decision_ids: Sequence[int | None] | None = None,
                               decision_ts: Sequence[int | None] | None = None) -> list[int]:
        """Signals that did NOT become trades, with the reason code. Nothing is silently dropped."""
        rejections = list(rejections)
        n = len(rejections)
        decision_ids = list(decision_ids) if decision_ids is not None else [None] * n
        decision_ts = list(decision_ts) if decision_ts is not None else [None] * n
        if len(decision_ids) != n or len(decision_ts) != n:
            raise ValueError("decision_ids / decision_ts must align with rejections")
        if not n:
            return []
        eid, now = int(experiment_id), self._clock()
        rows = []
        for rej, did, ts in zip(rejections, decision_ids, decision_ts):
            if not isinstance(rej, Rejection):
                raise TypeError("record_rejection needs a core.types.Rejection")
            sj = canonical_json(_signal_payload(rej.signal))
            rows.append((eid, _opt_int(did), _opt_int(ts), str(rej.reason), str(rej.detail), sj, _sha(sj), now))
        with self._tx() as c:
            self._require_experiment(c, eid)
            first = int(c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM rejections").fetchone()[0])
            c.executemany("INSERT INTO rejections (id, experiment_id, decision_id, decision_ts, reason, detail, "
                          "signal_json, signal_sha256, recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                          [(first + k, *r) for k, r in enumerate(rows)])
        return list(range(first, first + n))

    def rejections(self, experiment_id: int) -> list[dict[str, Any]]:
        out = []
        for row in self._conn.execute("SELECT * FROM rejections WHERE experiment_id = ? ORDER BY id",
                                      (int(experiment_id),)):
            d = dict(row)
            d["signal"] = json.loads(d.pop("signal_json"))
            out.append(d)
        return out

    # ---- models, promotions, risk events, notes, research counters -----------------------
    def register_model(self, name: str, version: str, content_sha256: str, path: str = "",
                       metadata: dict[str, Any] | None = None) -> int:
        with self._tx() as c:
            mid = int(c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM model_registry").fetchone()[0])
            c.execute("INSERT INTO model_registry (id, name, version, content_sha256, path, metadata_json, "
                      "created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (mid, name, version, content_sha256, path, canonical_json(metadata or {}), self._clock()))
            self._audit_insert_tx(c, {"type": "model_registered", "model_id": mid, "name": name,
                                      "version": version, "content_sha256": content_sha256})
        return mid

    def record_promotion(self, model_id: int, decision: str, from_role: str, to_role: str,
                         reasons: list[str], evidence: dict[str, Any] | None = None) -> int:
        """Record a promotion DECISION (promoted / rejected / retired). Rejections are kept too."""
        if decision not in ("promoted", "rejected", "retired"):
            raise ValueError("decision must be 'promoted', 'rejected' or 'retired'")
        with self._tx() as c:
            pid = int(c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM promotions").fetchone()[0])
            c.execute("INSERT INTO promotions (id, model_id, decision, from_role, to_role, reasons_json, "
                      "evidence_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                      (pid, int(model_id), decision, from_role, to_role, canonical_json(list(reasons)),
                       canonical_json(evidence or {}), self._clock()))
            self._audit_insert_tx(c, {"type": "promotion_decision", "promotion_id": pid, "model_id": int(model_id),
                                      "decision": decision, "from_role": from_role, "to_role": to_role})
        return pid

    def models(self) -> list[dict[str, Any]]:
        out = []
        for row in self._conn.execute("SELECT * FROM model_registry ORDER BY id"):
            d = dict(row)
            d["metadata"] = json.loads(d.pop("metadata_json"))
            out.append(d)
        return out

    def promotions(self, model_id: int | None = None) -> list[dict[str, Any]]:
        q, args = "SELECT * FROM promotions", ()
        if model_id is not None:
            q, args = q + " WHERE model_id = ?", (int(model_id),)
        out = []
        for row in self._conn.execute(q + " ORDER BY id", args):
            d = dict(row)
            d["reasons"] = json.loads(d.pop("reasons_json"))
            d["evidence"] = json.loads(d.pop("evidence_json"))
            out.append(d)
        return out

    def record_risk_events(self, experiment_id: int | None, events: Iterable[dict[str, Any]]) -> int:
        """Persist ``RiskEngine.events`` (refusals, halts, kills, resets). Returns the row count."""
        now = self._clock()
        rows = [(_opt_int(experiment_id), _opt_int(e.get("ts")), str(e.get("kind", "")), str(e.get("reason", "")),
                 str(e.get("detail", "")), now) for e in events]
        if not rows:
            return 0
        with self._tx() as c:
            if experiment_id is not None:
                self._require_experiment(c, int(experiment_id))
            first = int(c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM risk_events").fetchone()[0])
            c.executemany("INSERT INTO risk_events (id, experiment_id, ts, kind, reason, detail, recorded_at) "
                          "VALUES (?, ?, ?, ?, ?, ?, ?)", [(first + k, *r) for k, r in enumerate(rows)])
            self._audit_insert_tx(c, {"type": "risk_events_recorded", "experiment_id": _opt_int(experiment_id),
                                      "first_id": first, "n": len(rows)})
        return len(rows)

    def risk_events(self, experiment_id: int | None = None) -> list[dict[str, Any]]:
        if experiment_id is None:
            cur = self._conn.execute("SELECT * FROM risk_events ORDER BY id")
        else:
            cur = self._conn.execute("SELECT * FROM risk_events WHERE experiment_id = ? ORDER BY id",
                                     (int(experiment_id),))
        return [dict(r) for r in cur]

    def add_learning_note(self, category: str, note: str, *, experiment_id: int | None = None,
                          trade_id: int | None = None, uses_hindsight: bool = False,
                          data: dict[str, Any] | None = None) -> int:
        """Free-text research note. ``uses_hindsight`` MUST be True for anything derived from
        post-exit information (e.g. ``classify_trade`` with a ``post_exit_path``)."""
        with self._tx() as c:
            nid = int(c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM learning_notes").fetchone()[0])
            c.execute("INSERT INTO learning_notes (id, experiment_id, trade_id, category, note, uses_hindsight, "
                      "data_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                      (nid, _opt_int(experiment_id), _opt_int(trade_id), str(category), str(note),
                       int(bool(uses_hindsight)), canonical_json(data or {}), self._clock()))
        return nid

    def learning_notes(self, experiment_id: int | None = None) -> list[dict[str, Any]]:
        if experiment_id is None:
            cur = self._conn.execute("SELECT * FROM learning_notes ORDER BY id")
        else:
            cur = self._conn.execute("SELECT * FROM learning_notes WHERE experiment_id = ? ORDER BY id",
                                     (int(experiment_id),))
        out = []
        for row in cur:
            d = dict(row)
            d["uses_hindsight"] = bool(d["uses_hindsight"])
            d["data"] = json.loads(d.pop("data_json"))
            out.append(d)
        return out

    def record_research_run(self, experiment_id: int, *, unique_market_dates: int, unique_signals: int,
                            unique_trades: int, training_examples: int = 0, simulated_scenarios: int = 0,
                            bootstrap_paths: int = 0, notes: str = "") -> int:
        """Sample-size counters that must never be conflated: a million bootstrap paths drawn from
        60 market dates are still 60 dates of evidence."""
        counters = dict(unique_market_dates=unique_market_dates, unique_signals=unique_signals,
                        unique_trades=unique_trades, training_examples=training_examples,
                        simulated_scenarios=simulated_scenarios, bootstrap_paths=bootstrap_paths)
        for k, v in counters.items():
            if isinstance(v, bool) or not isinstance(v, (int, np.integer)) or v < 0:
                raise ValueError(f"{k} must be an integer >= 0, got {v!r}")
        with self._tx() as c:
            self._require_experiment(c, int(experiment_id))
            rid = int(c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM research_runs").fetchone()[0])
            c.execute("INSERT INTO research_runs (id, experiment_id, unique_market_dates, unique_signals, "
                      "unique_trades, training_examples, simulated_scenarios, bootstrap_paths, notes, created_at) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (rid, int(experiment_id), *(int(v) for v in counters.values()), str(notes), self._clock()))
        return rid

    def research_counters(self, category: str) -> dict[str, Any]:
        """Counters for ONE category, each kept as its own number (dates use max: runs overlap)."""
        self._check_category(category)
        row = self._conn.execute(
            "SELECT COUNT(*) AS n_runs, COALESCE(MAX(r.unique_market_dates), 0) AS max_unique_market_dates, "
            "COALESCE(SUM(r.unique_signals), 0) AS sum_unique_signals, "
            "COALESCE(SUM(r.unique_trades), 0) AS sum_unique_trades, "
            "COALESCE(SUM(r.training_examples), 0) AS sum_training_examples, "
            "COALESCE(SUM(r.simulated_scenarios), 0) AS sum_simulated_scenarios, "
            "COALESCE(SUM(r.bootstrap_paths), 0) AS sum_bootstrap_paths "
            "FROM research_runs r JOIN experiments e ON e.id = r.experiment_id WHERE e.category = ?",
            (category,)).fetchone()
        out = dict(row)
        out["category"] = category
        out["note"] = ("simulated_scenarios and bootstrap_paths are resamples, not independent market evidence; "
                       "sums across runs may count the same signals/trades more than once")
        return out

    # ---- statistics (always per category) -------------------------------------------------
    def summary(self, category: str, experiment_id: int | None = None) -> dict[str, Any]:
        """Trade statistics for ONE experiment category (optionally one experiment within it).

        There is no way to ask for all categories at once: research simulations, Monte Carlo
        paths, synthetic stress runs and out-of-sample history must never share a headline number.
        """
        self._check_category(category)
        where, args = "e.category = ?", [category]
        if experiment_id is not None:
            if self.experiment(experiment_id)["category"] != category:
                raise ValueError(f"experiment {experiment_id} is not in category {category!r}")
            where, args = where + " AND e.id = ?", args + [int(experiment_id)]
        row = self._conn.execute(
            f"SELECT COUNT(*) AS n, COALESCE(SUM(t.net_pnl_cents > 0), 0) AS wins, "
            f"COALESCE(SUM(t.net_pnl_cents < 0), 0) AS losses, COALESCE(SUM(t.net_pnl_cents = 0), 0) AS flat, "
            f"COALESCE(SUM(t.net_pnl_cents), 0) AS net, COALESCE(SUM(t.gross_pnl_cents), 0) AS gross, "
            f"COALESCE(SUM(t.cost_cents), 0) AS cost, AVG(t.realised_r) AS mean_r, SUM(t.realised_r) AS sum_r, "
            f"AVG(CASE WHEN t.net_pnl_cents > 0 THEN t.realised_r END) AS mean_win_r, "
            f"AVG(CASE WHEN t.net_pnl_cents < 0 THEN t.realised_r END) AS mean_loss_r, "
            f"COALESCE(SUM(t.ambiguous_same_bar), 0) AS ambiguous, MIN(t.entry_ts) AS first_ts, "
            f"MAX(t.exit_ts) AS last_ts FROM trades t JOIN experiments e ON e.id = t.experiment_id WHERE {where}",
            args).fetchone()
        n, wins = int(row["n"]), int(row["wins"])
        lo, hi = wilson_interval(wins, n)
        by_reason = {r[0]: int(r[1]) for r in self._conn.execute(
            f"SELECT t.exit_reason, COUNT(*) FROM trades t JOIN experiments e ON e.id = t.experiment_id "
            f"WHERE {where} GROUP BY t.exit_reason ORDER BY t.exit_reason", args)}
        rej = {r[0]: int(r[1]) for r in self._conn.execute(
            f"SELECT t.reason, COUNT(*) FROM rejections t JOIN experiments e ON e.id = t.experiment_id "
            f"WHERE {where} GROUP BY t.reason ORDER BY t.reason", args)}
        n_dec = int(self._conn.execute(
            f"SELECT COUNT(*) FROM decisions t JOIN experiments e ON e.id = t.experiment_id WHERE {where}",
            args).fetchone()[0])
        n_exp = int(self._conn.execute(f"SELECT COUNT(*) FROM experiments e WHERE {where}", args).fetchone()[0])
        return {
            "category": category, "experiment_id": experiment_id, "n_experiments": n_exp,
            "n_decisions": n_dec, "n_trades": n, "wins": wins, "losses": int(row["losses"]),
            "flat": int(row["flat"]), "win_rate": (wins / n) if n else None,
            "win_rate_wilson_low": lo if n else None, "win_rate_wilson_high": hi if n else None,
            "net_pnl_cents": int(row["net"]), "gross_pnl_cents": int(row["gross"]), "cost_cents": int(row["cost"]),
            "mean_realised_r": row["mean_r"], "sum_realised_r": row["sum_r"],
            "mean_win_r": row["mean_win_r"], "mean_loss_r": row["mean_loss_r"],
            "ambiguous_same_bar": int(row["ambiguous"]), "exit_reasons": by_reason,
            "n_rejections": sum(rej.values()), "rejection_reasons": rej,
            "first_entry_ts": row["first_ts"], "last_exit_ts": row["last_ts"],
            "note": f"category '{category}' only; never combine with other categories",
        }

    def summaries(self) -> dict[str, dict[str, Any]]:
        """One separate summary per category (keyed by category; nothing is pooled)."""
        return {c: self.summary(c) for c in CATEGORIES}

    # ---- similarity (no future leakage) ---------------------------------------------------
    def _refresh_similarity_cache(self) -> None:
        sim = self._sim
        cur = self._conn.execute(
            "SELECT t.id, t.experiment_id, e.category, t.entry_ts, t.exit_ts, t.net_pnl_cents, t.realised_r, "
            "t.win, t.exit_reason, t.side, t.strategy, d.features_json FROM trades t "
            "JOIN decisions d ON d.id = t.decision_id JOIN experiments e ON e.id = t.experiment_id "
            "WHERE t.id > ? ORDER BY t.id", (sim.last_id,))
        nan = float("nan")
        for row in cur:
            feats = json.loads(row[11])
            for key, val in feats.items():
                if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
                    continue
                col = sim.cols.get(key)
                if col is None:
                    col = sim.cols[key] = [nan] * sim.n
                col.append(float(val))
            sim.n += 1
            for col in sim.cols.values():
                if len(col) < sim.n:
                    col.append(nan)
            sim.meta.append(tuple(row)[:11])
            sim.last_id = int(row[0])

    def similar(self, features: dict[str, Any], before_ts: int, k: int = 20, *, category: str | None = None,
                experiment_id: int | None = None, min_shared: int = 1) -> SimilarResult:
        """Nearest historical trades by standardised Euclidean distance over shared numeric features.

        ONLY trades whose exit timestamp is strictly ``< before_ts`` are eligible (and only they
        contribute to the standardisation), so nothing that happened at or after ``before_ts``
        can leak in. Pass the decision bar's open timestamp as ``before_ts``.

        Returns a list of neighbour dicts (nearest first) with ``.summary``. Headline numbers
        (win rate with Wilson interval, mean realised R) are given only when all neighbours come
        from one experiment category; otherwise they are ``None`` and ``by_category`` holds the
        separate figures.
        """
        if isinstance(before_ts, bool) or not isinstance(before_ts, (int, np.integer)):
            raise TypeError("before_ts must be an integer UTC epoch second")
        if isinstance(k, bool) or not isinstance(k, (int, np.integer)) or k < 1:
            raise ValueError("k must be a positive integer")
        if category is not None:
            self._check_category(category)
        self._refresh_similarity_cache()
        sim = self._sim
        query = {key: float(v) for key, v in features.items()
                 if not isinstance(v, (bool, np.bool_)) and isinstance(v, (int, float, np.integer, np.floating))
                 and math.isfinite(v)}
        keys = sorted(key for key in query if key in sim.cols)
        neighbours: list[dict[str, Any]] = []
        n_eligible = 0
        if sim.n and keys:
            exit_ts = np.fromiter((m[4] for m in sim.meta), dtype=np.int64, count=sim.n)
            mask = exit_ts < int(before_ts)
            if category is not None:
                mask &= np.fromiter((m[2] == category for m in sim.meta), dtype=bool, count=sim.n)
            if experiment_id is not None:
                mask &= np.fromiter((m[1] == int(experiment_id) for m in sim.meta), dtype=bool, count=sim.n)
            idx = np.flatnonzero(mask)
            n_eligible = int(len(idx))
            if n_eligible:
                x = np.column_stack([np.asarray(sim.cols[key], dtype=np.float64) for key in keys])[idx]
                present = ~np.isnan(x)
                count = present.sum(axis=0)
                safe = np.maximum(count, 1)
                mean = np.where(present, x, 0.0).sum(axis=0) / safe
                var = np.where(present, (x - mean) ** 2, 0.0).sum(axis=0) / safe
                std = np.sqrt(var)
                std[~(std > 0)] = 1.0
                z2 = ((x - np.array([query[key] for key in keys])) / std) ** 2
                shared = present.sum(axis=1)
                with np.errstate(invalid="ignore", divide="ignore"):
                    dist = np.sqrt(np.where(present, z2, 0.0).sum(axis=1) / shared)
                ok = shared >= max(1, int(min_shared))
                idx, dist, shared = idx[ok], dist[ok], shared[ok]
                order = np.lexsort((idx, dist))[: int(k)]
                for j in order:
                    m = sim.meta[int(idx[j])]
                    neighbours.append({
                        "trade_id": m[0], "experiment_id": m[1], "category": m[2], "entry_ts": m[3],
                        "exit_ts": m[4], "net_pnl_cents": m[5], "realised_r": m[6], "win": bool(m[7]),
                        "exit_reason": m[8], "side": m[9], "strategy": m[10],
                        "distance": float(dist[j]), "n_shared_features": int(shared[j])})

        def stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
            n = len(rows)
            wins = sum(1 for r in rows if r["win"])
            lo, hi = wilson_interval(wins, n)
            return {"n": n, "wins": wins, "win_rate": wins / n if n else None,
                    "win_rate_wilson_low": lo if n else None, "win_rate_wilson_high": hi if n else None,
                    "mean_realised_r": (sum(r["realised_r"] for r in rows) / n) if n else None}

        cats = sorted({r["category"] for r in neighbours})
        by_category = {c: stats([r for r in neighbours if r["category"] == c]) for c in cats}
        mixed = len(cats) > 1
        head = stats(neighbours) if not mixed else {
            "n": len(neighbours), "wins": None, "win_rate": None, "win_rate_wilson_low": None,
            "win_rate_wilson_high": None, "mean_realised_r": None}
        summary = {**head, "mixed_categories": mixed, "categories": cats, "by_category": by_category,
                   "before_ts": int(before_ts), "k": int(k), "n_eligible": n_eligible, "features_used": keys,
                   "note": "descriptive only: nearest past trades are not a forecast and are not independent"}
        return SimilarResult(neighbours, summary)

    # ---- integrity ------------------------------------------------------------------------
    def verify_all(self) -> dict[str, Any]:
        """Re-hash everything: audit chain, every decision, every trade / shadow trade, and the
        batch digests anchored in the audit log."""
        problems = [f"audit: {p}" for p in self.audit_problems()]
        events = {e["seq"]: e["event"] for e in self.audit_events()}

        def check_batches(label: str, event_type: str, groups: dict[int, list[tuple[int, str]]]) -> None:
            for seq, members in groups.items():
                ev = events.get(seq)
                ids = [m[0] for m in members]
                if (ev is None or ev.get("type") != event_type or ev.get("n") != len(ids)
                        or ev.get("first_id") != ids[0] or ev.get("last_id") != ids[-1]
                        or ev.get("digest") != _sha("".join(m[1] for m in members))):
                    problems.append(f"{label}: rows {ids[0]}..{ids[-1]} do not match audit entry {seq}")

        groups: dict[int, list[tuple[int, str]]] = {}
        for row in self._conn.execute("SELECT * FROM decisions ORDER BY id"):
            payload = {"decision_idx": row["decision_idx"], "side": row["side"], "strategy": row["strategy"],
                       "stop_ticks": row["stop_ticks"], "level_ticks": row["level_ticks"],
                       "target_hint_ticks": row["target_hint_ticks"], "max_reward_ticks": row["max_reward_ticks"],
                       "expiry_bars": row["expiry_bars"]}
            try:
                payload["features"] = json.loads(row["features_json"])
                signal_json = canonical_json(payload)
                digest = _sha(_decision_canonical(row["experiment_id"], row["decision_ts"], signal_json,
                                                  canonical_json(json.loads(row["frozen_prediction_json"]))))
            except ValueError:
                signal_json, digest = "", ""
            if _sha(signal_json) != row["signal_sha256"] or digest != row["sha256"]:
                problems.append(f"decisions: row {row['id']} content does not match its sha256")
            groups.setdefault(int(row["audit_seq"]), []).append((int(row["id"]), str(row["sha256"])))
        check_batches("decisions", "decisions_frozen", groups)

        cols = ", ".join(TRADE_COLUMNS)
        for table in ("trades", "shadow_trades"):
            groups = {}
            for row in self._conn.execute(f"SELECT id, {cols} FROM {table} ORDER BY id"):
                vals = list(row)[1:]
                if _row_digest(vals[:-1]) != vals[-1]:
                    problems.append(f"{table}: row {row['id']} content does not match its row_sha256")
                groups.setdefault(int(row["audit_seq"]), []).append((int(row["id"]), str(vals[-1])))
            check_batches(table, "trades_recorded", groups)
        fk = self._conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk:
            problems.append(f"foreign keys: {len(fk)} violation(s)")
        return {"ok": not problems, "problems": problems, "audit_head": self.audit_head(),
                "schema_version": self.schema_version()}

    # ---- backup / restore -----------------------------------------------------------------
    def backup(self, dest: str | os.PathLike[str]) -> str:
        """Consistent online copy via the SQLite backup API. Refuses to overwrite an existing file."""
        dest = str(dest)
        if os.path.exists(dest):
            raise FileExistsError(f"backup destination already exists: {dest}")
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        target = sqlite3.connect(dest)
        try:
            self._conn.backup(target)
        finally:
            target.close()
        return dest

    @classmethod
    def restore(cls, backup_path: str | os.PathLike[str], dest: str | os.PathLike[str], **kwargs: Any) -> "MemoryStore":
        """Copy a backup to ``dest`` (which must not exist), open it and verify its integrity."""
        if not os.path.exists(backup_path):
            raise FileNotFoundError(str(backup_path))
        if os.path.exists(dest):
            raise FileExistsError(f"restore destination already exists: {dest}")
        Path(str(dest)).parent.mkdir(parents=True, exist_ok=True)
        src = sqlite3.connect(f"file:{Path(str(backup_path)).resolve()}?mode=ro", uri=True)
        target = sqlite3.connect(str(dest))
        try:
            src.backup(target)
        finally:
            src.close()
            target.close()
        store = cls(dest, **kwargs)
        report = store.verify_all()
        if not report["ok"]:
            store.close()
            raise RuntimeError(f"restored database failed verification: {report['problems'][:3]}")
        return store
