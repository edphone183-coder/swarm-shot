"""Risk engine: the independent sizing and halting authority (SIMULATION ONLY).

Design rules
------------
* **Fail closed.** Any invalid input, internal error or unknown state yields quantity 0.
* **No martingale path exists.** The risk budget is a pure function of *current equity* and
  the *lifetime equity peak* (``RiskConfig.risk_budget_cents``). It is non-decreasing in equity,
  so a loss can never enlarge the next budget. Nothing in the engine reads the loss streak,
  the last trade's size or "amount to recover" when sizing.
* **Whole contracts only.** ``qty = floor(budget / (risk_per_contract + reserve))``.
* **Failure is never hidden.** Equity is only ever changed by ``on_close``. Bankruptcy is
  permanent. The drawdown halt is permanent until an explicit ``manual_reset`` that is itself
  recorded (and that never touches equity, the lifetime peak or the worst drawdown seen).
* Money is integer cents; limits are evaluated with exact rational arithmetic (``Fraction``).

Time attribution uses ``mesone.core.timeutil.trading_day`` / ``iso_week``: a trading day starts
at 18:00 America/New_York (DST-correct) and a trading week starts at Sunday 18:00 ET.

Refusal reason codes returned by ``size``::

    invalid_input | internal_error | bankrupt | kill_switch | max_drawdown_halt |
    weekly_loss_limit | daily_loss_limit | consecutive_losses_pause | max_trades_per_day |
    min_time_between_trades | zero_size_multiplier | risk_exceeds_budget |
    insufficient_margin | max_contracts_zero

An approval returns ``(qty >= 1, "ok")``.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from dataclasses import asdict, dataclass, fields
from datetime import datetime, time as dtime, timedelta
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

import numpy as np

from mesone.core.timeutil import NY, iso_week, trading_day

_NY_ZONE = ZoneInfo(NY)

#: Documented research range for ``risk_fraction`` (0.10% - 0.50% of equity per trade).
RESEARCH_RISK_FRACTION_RANGE: tuple[float, float] = (0.001, 0.005)
#: Absolute ceiling: a config asking for more than this per trade is rejected outright.
HARD_MAX_RISK_FRACTION: float = 0.02

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "risk" / "default.json"

STATE_FORMAT = "mesone.risk_state"
STATE_VERSION = 1


class RiskStateError(RuntimeError):
    """Persisted risk state is missing, corrupt or inconsistent. Callers must not trade."""


def _is_int(x: Any) -> bool:
    return isinstance(x, (int, np.integer)) and not isinstance(x, (bool, np.bool_))


def _is_real(x: Any) -> bool:
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, (bool, np.bool_))


def _ts_or_none(ts: Any) -> int | None:
    return int(ts) if _is_int(ts) else None


def _canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


# --------------------------------------------------------------------------------------
# configuration
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class RiskConfig:
    """Risk limits. Defaults are deliberately conservative for a $10,000 SIMULATED account.

    All fractions are of equity. Every number here is a research setting, not advice.
    """

    #: Fraction of CURRENT equity risked per trade. Research range 0.10%-0.50% (0.001-0.005).
    risk_fraction: float = 0.005
    #: Hard cap on the per-trade risk budget in cents, whatever equity is ($100).
    max_risk_per_trade_cents: int = 10_000
    #: Added to the per-contract risk before sizing: reserve for slippage beyond the plan ($2.50 = 2 MES ticks).
    execution_risk_reserve_cents: int = 250
    #: Absolute contract cap.
    max_contracts: int = 5
    #: PLACEHOLDER for MES initial margin: $2,500 per contract, deliberately above typical
    #: exchange minimums. The real figure is set by CME (and raised by brokers), CHANGES
    #: without notice, and must be checked at cmegroup.com before any use beyond simulation.
    margin_per_contract_cents: int = 250_000
    #: Margin-aware cap: qty <= floor(equity * max_margin_utilisation / margin_per_contract).
    max_margin_utilisation: float = 0.5
    #: No new trades once the trading day's realised loss reaches this fraction of day-start equity.
    daily_loss_limit_fraction: float = 0.02
    #: Same for the ISO trading week (starts Sunday 18:00 ET), on week-start equity.
    weekly_loss_limit_fraction: float = 0.04
    #: Drawdown from the equity high-water mark that triggers a PERMANENT halt (manual reset only).
    max_drawdown_fraction: float = 0.10
    #: This many consecutive losing trades pauses trading until the next trading day.
    max_consecutive_losses: int = 4
    #: Maximum approved entries per trading day.
    max_trades_per_day: int = 6
    #: Minimum seconds between two approved entries.
    min_seconds_between_trades: int = 300
    #: Static uncertainty multiplier in [0, 1]. It can only REDUCE size, never increase it.
    size_multiplier: float = 1.0
    #: Linearly shrink the risk fraction as drawdown from the lifetime peak deepens.
    drawdown_scaling: bool = True
    #: Share of ``risk_fraction`` still used at (or beyond) ``max_drawdown_fraction``; in (0, 1].
    drawdown_scaling_floor: float = 0.5

    def __post_init__(self) -> None:
        def real(name: str, lo: float, hi: float, lo_open: bool = False) -> None:
            v = getattr(self, name)
            if not _is_real(v) or not math.isfinite(v):
                raise ValueError(f"RiskConfig.{name} must be a finite number, got {v!r}")
            if v > hi or v < lo or (lo_open and v == lo):
                raise ValueError(f"RiskConfig.{name}={v!r} outside allowed range "
                                 f"{'(' if lo_open else '['}{lo}, {hi}]")

        def integer(name: str, lo: int) -> None:
            v = getattr(self, name)
            if not _is_int(v) or v < lo:
                raise ValueError(f"RiskConfig.{name} must be an integer >= {lo}, got {v!r}")

        real("risk_fraction", 0.0, HARD_MAX_RISK_FRACTION, lo_open=True)
        real("max_margin_utilisation", 0.0, 1.0, lo_open=True)
        real("daily_loss_limit_fraction", 0.0, 1.0, lo_open=True)
        real("weekly_loss_limit_fraction", 0.0, 1.0, lo_open=True)
        real("max_drawdown_fraction", 0.0, 1.0, lo_open=True)
        real("size_multiplier", 0.0, 1.0)
        real("drawdown_scaling_floor", 0.0, 1.0, lo_open=True)
        integer("max_risk_per_trade_cents", 1)
        integer("execution_risk_reserve_cents", 0)
        integer("max_contracts", 0)
        integer("margin_per_contract_cents", 1)
        integer("max_consecutive_losses", 1)
        integer("max_trades_per_day", 0)
        integer("min_seconds_between_trades", 0)
        if not isinstance(self.drawdown_scaling, bool):
            raise ValueError("RiskConfig.drawdown_scaling must be a bool")

    # ---- the only sizing formula in the project -------------------------------------
    def risk_budget_cents(self, equity_cents: int, peak_equity_cents: int, multiplier: float = 1.0) -> int:
        """Maximum cents that may be put at risk on one trade.

        A pure function of current equity and the lifetime equity peak (plus an optional
        multiplier that is clamped to [0, 1]). It is non-decreasing in ``equity_cents`` for a
        fixed peak, therefore a loss can never increase it: there is no martingale path.
        """
        if not _is_int(equity_cents) or not _is_int(peak_equity_cents):
            raise ValueError("equity and peak must be integer cents")
        if not _is_real(multiplier) or not math.isfinite(multiplier) or multiplier < 0:
            raise ValueError("multiplier must be a finite number >= 0")
        equity = int(equity_cents)
        if equity <= 0:
            return 0
        peak = max(int(peak_equity_cents), equity)
        frac = Fraction(str(self.risk_fraction)) * Fraction(str(self.size_multiplier))
        frac *= min(Fraction(float(multiplier)), Fraction(1))
        if self.drawdown_scaling:
            dd = Fraction(peak - equity, peak)
            depth = min(dd / Fraction(str(self.max_drawdown_fraction)), Fraction(1))
            frac *= 1 - (1 - Fraction(str(self.drawdown_scaling_floor))) * depth
        return min(math.floor(equity * frac), int(self.max_risk_per_trade_cents))

    def margin_cap_contracts(self, equity_cents: int) -> int:
        """floor(equity * max_margin_utilisation / margin_per_contract), never negative."""
        if int(equity_cents) <= 0:
            return 0
        usable = int(equity_cents) * Fraction(str(self.max_margin_utilisation))
        return math.floor(usable / int(self.margin_per_contract_cents))

    # ---- (de)serialisation ------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RiskConfig":
        """Keys starting with ``_`` are comments. Unknown keys are an error (fail closed)."""
        if not isinstance(data, dict):
            raise ValueError("risk config must be a JSON object")
        known = {f.name for f in fields(cls)}
        clean = {k: v for k, v in data.items() if not str(k).startswith("_")}
        unknown = sorted(set(clean) - known)
        if unknown:
            raise ValueError(f"unknown risk config keys: {unknown}")
        return cls(**clean)

    def to_json(self, path: str | os.PathLike[str]) -> None:
        doc: dict[str, Any] = {
            "_comment": "MES One risk limits. SIMULATION ONLY. margin_per_contract_cents is a conservative "
                        "placeholder; the real MES margin changes and must be checked at CME. "
                        "risk_fraction research range: 0.001-0.005.",
        }
        doc.update(self.to_dict())
        _atomic_write_text(Path(path), json.dumps(doc, indent=2) + "\n")

    @classmethod
    def from_json(cls, path: str | os.PathLike[str]) -> "RiskConfig":
        with open(path, "r", encoding="utf-8") as fh:
            return cls.from_dict(json.load(fh))

    @classmethod
    def load_default(cls) -> "RiskConfig":
        return cls.from_json(DEFAULT_CONFIG_PATH)


def _atomic_write_text(path: Path, text: str) -> None:
    """Write via a temp file in the same directory + fsync + os.replace (atomic on POSIX)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise
    try:                                            # best effort: make the rename itself durable
        dfd = os.open(str(path.parent), os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except OSError:
        pass


def _day_window(ts: int) -> tuple[int, int, int]:
    """(trading_day, iso_week, first ts of the NEXT trading day) for a UTC epoch second.

    Labels come from ``core.timeutil``; the validity window (next 18:00 ET roll) is computed with
    zoneinfo so the engine does not pay a pandas conversion on every call.
    """
    arr = np.array([ts], dtype=np.int64)
    day = int(trading_day(arr)[0])
    week = int(iso_week(arr)[0])
    loc = datetime.fromtimestamp(ts, _NY_ZONE)
    roll = int(datetime.combine(loc.date(), dtime(18, 0), tzinfo=_NY_ZONE).timestamp())
    if ts >= roll:
        roll = int(datetime.combine(loc.date() + timedelta(days=1), dtime(18, 0), tzinfo=_NY_ZONE).timestamp())
    return day, week, roll


_STATE_FIELDS = (
    "start_equity_cents", "equity_cents", "peak_equity_cents", "drawdown_reference_cents",
    "max_drawdown_fraction_seen", "trading_day", "iso_week", "day_start_equity_cents",
    "week_start_equity_cents", "day_pnl_cents", "week_pnl_cents", "entries_today", "closes_today",
    "consecutive_losses", "pause_trading_day", "last_ts", "last_entry_ts", "total_entries",
    "total_closes", "wins", "losses", "killed", "kill_reason", "drawdown_halted", "bankrupt",
    "invalid_input_count", "last_budget_cents", "last_approved_qty", "last_approved_risk_cents",
)


# --------------------------------------------------------------------------------------
# engine
# --------------------------------------------------------------------------------------
class RiskEngine:
    """Implements ``mesone.core.types.RiskGate``.

    ``size`` is asked at the fill time of a prospective trade, ``on_close`` is told the realised
    net P&L when that trade closes. An approval counts as an entry for the per-day trade cap and
    the minimum spacing (conservative: an approved order that is later not filled still counts).

    ``audit_sink`` (optional) receives every halt / kill / reset / bankruptcy event as a dict,
    e.g. ``MemoryStore.audit_append``. A manual reset is refused if the sink raises.
    """

    def __init__(self, config: RiskConfig, start_equity_cents: int,
                 audit_sink: Callable[[dict[str, Any]], Any] | None = None) -> None:
        if not isinstance(config, RiskConfig):
            raise TypeError("config must be a RiskConfig")
        if not _is_int(start_equity_cents) or int(start_equity_cents) <= 0:
            raise ValueError(f"start_equity_cents must be a positive integer, got {start_equity_cents!r}")
        self.config = config
        self.audit_sink = audit_sink
        eq = int(start_equity_cents)
        self.start_equity_cents = eq
        self.equity_cents = eq
        self.peak_equity_cents = eq                  # lifetime high-water mark: NEVER reset
        self.drawdown_reference_cents = eq           # reference for the halt; re-based only by manual_reset
        self.max_drawdown_fraction_seen = 0.0        # from the lifetime peak: NEVER reset
        self.trading_day: int | None = None
        self.iso_week: int | None = None
        self._day_valid_until = -1
        self.day_start_equity_cents = eq
        self.week_start_equity_cents = eq
        self.day_pnl_cents = 0
        self.week_pnl_cents = 0
        self.entries_today = 0
        self.closes_today = 0
        self.consecutive_losses = 0
        self.pause_trading_day: int | None = None    # paused while trading_day <= this
        self.last_ts: int | None = None
        self.last_entry_ts: int | None = None
        self.total_entries = 0
        self.total_closes = 0
        self.wins = 0
        self.losses = 0
        self.killed = False
        self.kill_reason = ""
        self.drawdown_halted = False
        self.bankrupt = False
        self.invalid_input_count = 0
        self.last_budget_cents: int | None = None
        self.last_approved_qty: int | None = None
        self.last_approved_risk_cents: int | None = None
        self.events: list[dict[str, Any]] = []       # every refusal / halt / reset, with timestamp
        self.refusal_counts: dict[str, int] = {}
        self.manual_resets: list[dict[str, Any]] = []
        self._check_bankrupt(None)

    # ---- public read-only views ---------------------------------------------------------
    @property
    def status(self) -> str:
        """bankrupt > killed > halted_drawdown > active (time-limited pauses show in ``state``)."""
        if self.bankrupt:
            return "bankrupt"
        if self.killed:
            return "killed"
        if self.drawdown_halted:
            return "halted_drawdown"
        return "active"

    @property
    def drawdown_fraction(self) -> float:
        """Current drawdown from the lifetime equity peak."""
        return (self.peak_equity_cents - self.equity_cents) / self.peak_equity_cents

    def risk_budget_cents(self, multiplier: float = 1.0) -> int:
        """Budget the engine would allow right now (ignores halts; see ``size``)."""
        return self.config.risk_budget_cents(self.equity_cents, self.peak_equity_cents, multiplier)

    def state(self, include_events: bool = False) -> dict[str, Any]:
        out: dict[str, Any] = {name: getattr(self, name) for name in _STATE_FIELDS}
        out["status"] = self.status
        out["drawdown_fraction"] = self.drawdown_fraction
        out["halt_drawdown_fraction"] = (
            (self.drawdown_reference_cents - self.equity_cents) / self.drawdown_reference_cents)
        out["risk_budget_cents"] = self.risk_budget_cents()
        out["margin_cap_contracts"] = self.config.margin_cap_contracts(self.equity_cents)
        out["daily_loss_limit_cents"] = self._limit_cents(self.day_start_equity_cents,
                                                          self.config.daily_loss_limit_fraction)
        out["weekly_loss_limit_cents"] = self._limit_cents(self.week_start_equity_cents,
                                                           self.config.weekly_loss_limit_fraction)
        out["refusal_counts"] = dict(self.refusal_counts)
        out["manual_resets"] = [dict(r) for r in self.manual_resets]
        out["n_events"] = len(self.events)
        out["config"] = self.config.to_dict()
        out["simulation_only"] = True
        if include_events:
            out["events"] = [dict(e) for e in self.events]
        return out

    # ---- RiskGate -------------------------------------------------------------------------
    def size(self, ts: int, risk_per_contract_cents: int) -> tuple[int, str]:
        """Return ``(qty, reason)``; qty 0 means refused. Never raises."""
        return self._guarded_size(ts, risk_per_contract_cents, 1.0)

    def size_with_confidence(self, ts: int, risk_per_contract_cents: int, multiplier: float) -> tuple[int, str]:
        """Like ``size`` with an uncertainty multiplier in [0, 1] that can only REDUCE the size.

        NaN / negative / non-numeric multipliers are refused (``invalid_input``). Values above 1
        are clamped to 1 and the attempt is recorded: confidence can never buy extra size.
        """
        return self._guarded_size(ts, risk_per_contract_cents, multiplier)

    def on_close(self, ts: int, net_pnl_cents: int) -> None:
        """Book a closed trade's net P&L (cents, after all costs). Never raises.

        Garbage P&L cannot be booked, so the engine kills itself (fail closed). A timestamp
        that goes backwards is clamped to the last seen time; the P&L is still booked (losses
        are never dropped) and the anomaly is recorded.
        """
        try:
            if not _is_int(net_pnl_cents):
                self.invalid_input_count += 1
                self._event(_ts_or_none(ts), "invalid_input", "invalid_close_input",
                            f"net_pnl_cents={net_pnl_cents!r}")
                self._kill(_ts_or_none(ts), "invalid_close_input")
                return
            pnl = int(net_pnl_cents)
            if not _is_int(ts) or int(ts) <= 0:
                self.invalid_input_count += 1
                self._event(None, "invalid_input", "invalid_close_timestamp", f"ts={ts!r}")
                if self.last_ts is None:
                    self._apply_pnl(None, pnl)
                    self._kill(None, "invalid_close_timestamp")
                    return
                t = self.last_ts
            else:
                t = int(ts)
                if self.last_ts is not None and t < self.last_ts:
                    self.invalid_input_count += 1
                    self._event(t, "invalid_input", "time_backwards_on_close",
                                f"ts={t} < last_ts={self.last_ts}; booked at last_ts")
                    t = self.last_ts
            self._roll(t)
            self.last_ts = t
            self._apply_pnl(t, pnl)
        except Exception as exc:                      # pragma: no cover - defensive
            self._kill(None, f"internal_error_on_close: {type(exc).__name__}: {exc}")

    # ---- operator controls ----------------------------------------------------------------
    def kill(self, reason: str) -> None:
        """Emergency kill switch: no further approvals until an explicit manual reset."""
        self._kill(self.last_ts, str(reason) if reason else "unspecified")

    def manual_reset(self, ts: int, operator: str, reason: str) -> bool:
        """Explicit, logged human action that lifts a kill or a drawdown halt.

        It re-bases the *halt reference* to current equity. It never changes equity, the lifetime
        peak (so drawdown-scaled sizing stays reduced) or the worst drawdown seen. Bankruptcy can
        never be reset: returns False. Returns True if a halt was lifted.
        """
        if not isinstance(operator, str) or not operator.strip():
            raise ValueError("manual_reset requires a named operator")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("manual_reset requires a written reason")
        if not _is_int(ts) or int(ts) <= 0 or (self.last_ts is not None and int(ts) < self.last_ts):
            raise ValueError("manual_reset requires a valid timestamp that does not go backwards")
        t = int(ts)
        if self.bankrupt:
            self._event(t, "manual_reset_refused", "bankrupt", f"operator={operator}; {reason}")
            return False
        record = {
            "ts": t, "operator": operator, "reason": reason, "status_before": self.status,
            "kill_reason_before": self.kill_reason, "equity_cents": self.equity_cents,
            "peak_equity_cents": self.peak_equity_cents,
            "drawdown_reference_before_cents": self.drawdown_reference_cents,
            "drawdown_fraction": self.drawdown_fraction,
        }
        if self.audit_sink is not None:
            # No audit record, no reset. Let the sink's exception propagate.
            self.audit_sink({"type": "risk_manual_reset", **record})
        lifted = self.killed or self.drawdown_halted
        self.manual_resets.append(record)
        self.killed = False
        self.kill_reason = ""
        self.drawdown_halted = False
        self.drawdown_reference_cents = self.equity_cents
        self.last_ts = t
        self.events.append({"ts": t, "kind": "manual_reset", "reason": reason,
                            "detail": f"operator={operator}; status_before={record['status_before']}"})
        return lifted

    # ---- persistence ----------------------------------------------------------------------
    def save(self, path: str | os.PathLike[str]) -> None:
        """Atomically persist the full state (temp file + fsync + ``os.replace``)."""
        payload = {
            "format": STATE_FORMAT, "version": STATE_VERSION, "simulation_only": True,
            "config": self.config.to_dict(),
            "state": {name: getattr(self, name) for name in _STATE_FIELDS},
            "refusal_counts": dict(self.refusal_counts),
            "manual_resets": self.manual_resets,
            "events": self.events,
        }
        doc = {"payload": payload, "sha256": hashlib.sha256(_canonical(payload).encode()).hexdigest()}
        _atomic_write_text(Path(path), json.dumps(doc, indent=1) + "\n")

    @classmethod
    def load(cls, path: str | os.PathLike[str], expected_config: RiskConfig | None = None,
             audit_sink: Callable[[dict[str, Any]], Any] | None = None) -> "RiskEngine":
        """Restore an engine. Raises ``RiskStateError`` on a missing, corrupt or edited file,
        or when ``expected_config`` differs from the persisted one (no silent limit changes)."""
        try:
            with open(path, "r", encoding="utf-8") as fh:
                doc = json.load(fh)
            payload = doc["payload"]
            digest = hashlib.sha256(_canonical(payload).encode()).hexdigest()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise RiskStateError(f"cannot read risk state {path}: {exc}") from exc
        if digest != doc.get("sha256"):
            raise RiskStateError(f"risk state {path} failed its checksum (corrupt or edited)")
        if payload.get("format") != STATE_FORMAT or payload.get("version") != STATE_VERSION:
            raise RiskStateError(f"unsupported risk state format/version in {path}")
        try:
            config = RiskConfig.from_dict(payload["config"])
            st = payload["state"]
            if expected_config is not None and expected_config != config:
                raise RiskStateError("persisted risk config differs from the expected config")
            eng = cls(config, st["start_equity_cents"])   # sink attached below: loading emits nothing
            for name in _STATE_FIELDS:
                setattr(eng, name, st[name])
            eng.refusal_counts = {str(k): int(v) for k, v in payload["refusal_counts"].items()}
            eng.manual_resets = list(payload["manual_resets"])
            eng.events = list(payload["events"])
        except RiskStateError:
            raise
        except (KeyError, TypeError, ValueError) as exc:
            raise RiskStateError(f"risk state {path} is incomplete or invalid: {exc}") from exc
        eng.audit_sink = audit_sink
        eng._day_valid_until = -1                         # recomputed lazily on the next call
        if eng.trading_day is not None and eng.last_ts is not None:
            eng._day_valid_until = _day_window(int(eng.last_ts))[2]
        return eng

    # ---- internals ------------------------------------------------------------------------
    def _guarded_size(self, ts: Any, rpc: Any, multiplier: Any) -> tuple[int, str]:
        try:
            return self._size(ts, rpc, multiplier)
        except Exception as exc:                      # fail closed on anything unexpected
            return self._refuse(_ts_or_none(ts), "internal_error",
                                f"{type(exc).__name__}: {exc}")

    def _size(self, ts: Any, rpc: Any, multiplier: Any) -> tuple[int, str]:
        # 1. input validation (fail closed, counted)
        problem = ""
        if not _is_int(ts) or int(ts) <= 0:
            problem = f"ts={ts!r}"
        elif not _is_int(rpc) or int(rpc) <= 0:
            problem = f"risk_per_contract_cents={rpc!r}"
        elif not _is_real(multiplier) or not math.isfinite(multiplier) or multiplier < 0:
            problem = f"multiplier={multiplier!r}"
        elif self.last_ts is not None and int(ts) < self.last_ts:
            problem = f"time going backwards: ts={int(ts)} < last_ts={self.last_ts}"
        if problem:
            self.invalid_input_count += 1
            return self._refuse(_ts_or_none(ts), "invalid_input", problem)
        t, risk_pc = int(ts), int(rpc)
        self._roll(t)
        self.last_ts = t
        if multiplier > 1:
            self._event(t, "multiplier_clamped", "multiplier_above_one", f"multiplier={multiplier!r} -> 1")
            multiplier = 1.0

        # 2. permanent / operator halts
        if self.bankrupt:
            return self._refuse(t, "bankrupt")
        if self.killed:
            return self._refuse(t, "kill_switch", self.kill_reason)
        if self.drawdown_halted:
            return self._refuse(t, "max_drawdown_halt")

        # 3. period limits
        cfg = self.config
        if -self.week_pnl_cents >= self._limit_cents(self.week_start_equity_cents, cfg.weekly_loss_limit_fraction):
            return self._refuse(t, "weekly_loss_limit", f"week_pnl_cents={self.week_pnl_cents}")
        if -self.day_pnl_cents >= self._limit_cents(self.day_start_equity_cents, cfg.daily_loss_limit_fraction):
            return self._refuse(t, "daily_loss_limit", f"day_pnl_cents={self.day_pnl_cents}")
        if self.pause_trading_day is not None:
            return self._refuse(t, "consecutive_losses_pause", f"until after trading day {self.pause_trading_day}")
        if self.entries_today >= cfg.max_trades_per_day:
            return self._refuse(t, "max_trades_per_day", f"entries_today={self.entries_today}")
        if self.last_entry_ts is not None and t - self.last_entry_ts < cfg.min_seconds_between_trades:
            return self._refuse(t, "min_time_between_trades", f"{t - self.last_entry_ts}s since last entry")

        # 4. sizing: budget depends on equity and drawdown ONLY
        if multiplier == 0 or cfg.size_multiplier == 0:
            return self._refuse(t, "zero_size_multiplier")
        budget = cfg.risk_budget_cents(self.equity_cents, self.peak_equity_cents, multiplier)
        self.last_budget_cents = budget
        per_contract = risk_pc + cfg.execution_risk_reserve_cents
        qty_risk = budget // per_contract
        if qty_risk < 1:
            return self._refuse(t, "risk_exceeds_budget", f"budget={budget} < per_contract={per_contract}")
        qty_margin = cfg.margin_cap_contracts(self.equity_cents)
        if qty_margin < 1:
            return self._refuse(t, "insufficient_margin", f"equity={self.equity_cents}")
        if cfg.max_contracts < 1:
            return self._refuse(t, "max_contracts_zero")
        qty = int(min(qty_risk, qty_margin, cfg.max_contracts))

        self.entries_today += 1
        self.total_entries += 1
        self.last_entry_ts = t
        self.last_approved_qty = qty
        self.last_approved_risk_cents = qty * per_contract
        return qty, "ok"

    @staticmethod
    def _limit_cents(base_equity_cents: int, fraction: float) -> int:
        """Loss (positive cents) at which a period limit trips; at least 1 cent."""
        return max(1, math.floor(max(0, int(base_equity_cents)) * Fraction(str(fraction))))

    def _roll(self, ts: int) -> None:
        """Advance the trading-day / ISO-week books when ``ts`` crosses an 18:00 ET boundary."""
        if self.trading_day is not None and ts < self._day_valid_until:
            return
        day, week, valid_until = _day_window(ts)
        self._day_valid_until = valid_until
        if self.trading_day is None or day > self.trading_day:
            self.trading_day = day
            self.day_start_equity_cents = self.equity_cents
            self.day_pnl_cents = 0
            self.entries_today = 0
            self.closes_today = 0
            if self.pause_trading_day is not None and day > self.pause_trading_day:
                self.pause_trading_day = None
                self.consecutive_losses = 0
                self.events.append({"ts": ts, "kind": "pause_lifted", "reason": "consecutive_losses_pause",
                                    "detail": f"new trading day {day}"})
        if self.iso_week is None or week > self.iso_week:
            self.iso_week = week
            self.week_start_equity_cents = self.equity_cents
            self.week_pnl_cents = 0

    def _apply_pnl(self, ts: int | None, pnl: int) -> None:
        self.equity_cents += pnl
        self.day_pnl_cents += pnl
        self.week_pnl_cents += pnl
        self.total_closes += 1
        self.closes_today += 1
        if pnl > 0:
            self.wins += 1
            self.consecutive_losses = 0
        elif pnl < 0:
            self.losses += 1
            self.consecutive_losses += 1
        if self.equity_cents > self.peak_equity_cents:
            self.peak_equity_cents = self.equity_cents
        if self.equity_cents > self.drawdown_reference_cents:
            self.drawdown_reference_cents = self.equity_cents
        self.max_drawdown_fraction_seen = max(self.max_drawdown_fraction_seen, self.drawdown_fraction)

        cfg = self.config
        if (pnl < 0 and self.pause_trading_day is None
                and self.consecutive_losses >= cfg.max_consecutive_losses and self.trading_day is not None):
            self.pause_trading_day = self.trading_day
            self._event(ts, "pause", "consecutive_losses_pause",
                        f"{self.consecutive_losses} consecutive losses; paused until the next trading day")
        ref = self.drawdown_reference_cents
        if (not self.drawdown_halted
                and Fraction(ref - self.equity_cents, ref) >= Fraction(str(cfg.max_drawdown_fraction))):
            self.drawdown_halted = True
            self._event(ts, "halt", "max_drawdown_halt",
                        f"equity={self.equity_cents} reference={ref}; permanent until manual reset")
            self._emit({"type": "risk_halt", "reason": "max_drawdown_halt", "ts": ts,
                        "equity_cents": self.equity_cents, "reference_cents": ref})
        self._check_bankrupt(ts)

    def _check_bankrupt(self, ts: int | None) -> None:
        """Equity <= 0, or unable to post margin for ONE contract even at 100% utilisation."""
        if self.bankrupt:
            return
        if self.equity_cents <= 0 or self.equity_cents < self.config.margin_per_contract_cents:
            self.bankrupt = True
            self._event(ts, "bankrupt", "bankrupt",
                        f"equity={self.equity_cents} cannot fund one contract "
                        f"(margin {self.config.margin_per_contract_cents}); permanent")
            self._emit({"type": "risk_bankrupt", "ts": ts, "equity_cents": self.equity_cents})

    def _kill(self, ts: int | None, reason: str) -> None:
        if not self.killed:
            self.killed = True
            self.kill_reason = reason
        self._event(ts, "kill", "kill_switch", reason)
        self._emit({"type": "risk_kill", "ts": ts, "reason": reason, "equity_cents": self.equity_cents})

    def _refuse(self, ts: int | None, reason: str, detail: str = "") -> tuple[int, str]:
        self.refusal_counts[reason] = self.refusal_counts.get(reason, 0) + 1
        self.events.append({"ts": ts, "kind": "refusal", "reason": reason, "detail": detail})
        return 0, reason

    def _event(self, ts: int | None, kind: str, reason: str, detail: str = "") -> None:
        self.events.append({"ts": ts, "kind": kind, "reason": reason, "detail": detail})

    def _emit(self, event: dict[str, Any]) -> None:
        if self.audit_sink is None:
            return
        try:
            self.audit_sink(event)
        except Exception as exc:
            self.events.append({"ts": event.get("ts"), "kind": "audit_sink_error",
                                "reason": str(event.get("type")), "detail": f"{type(exc).__name__}: {exc}"})
