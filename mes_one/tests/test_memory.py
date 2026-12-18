"""Memory store tests. All market data used here is SYNTHETIC (engineering tests only)."""
import hashlib
import json
import sqlite3
import time

import numpy as np
import pytest
from hypothesis import given, settings, strategies as st

from mesone.core.instruments import get_instrument
from mesone.core.simulator import run_backtest
from mesone.core.synthetic import make_bars
from mesone.core.types import BracketPlan, ExecConfig, Rejection, Signal, Trade
from mesone.memory import (CATEGORIES, LATEST_VERSION, FrozenDecisionError, MemoryStore, RewardConfig,
                           calculate_reward, canonical_json, classify_trade, post_exit_path_from_bars,
                           reward_breakdown)
from mesone.memory.schema import GENESIS_HASH
from mesone.risk import RiskConfig, RiskEngine

MES = get_instrument("MES")
T0 = 1_704_897_000


@pytest.fixture
def store(tmp_path):
    s = MemoryStore(tmp_path / "memory.db")
    yield s
    s.close()


@pytest.fixture(scope="module")
def synthetic_run():
    """A small backtest on SYNTHETIC martingale bars; alternating sides, no edge implied."""
    bars = make_bars(days=6, seed=2, rth_only=True)
    sigs = []
    for k, d in enumerate(range(30, len(bars) - 300, 25)):
        side = 1 if k % 2 == 0 else -1
        sigs.append(Signal(d, side, "probe", int(bars.c[d]) - side * 14, level_ticks=int(bars.c[d]),
                           features={"k": float(k), "mod3": k % 3, "atr": np.float64(3.5 + k / 10)}))
    res = run_backtest(bars, sigs, ExecConfig(), MES)
    assert len(res.trades) >= 20
    return bars, res


def mk_trade(entry_ts: int, exit_ts: int, net_cents: int, features: dict, decision_idx: int = 5,
             side: int = 1, exit_reason: str | None = None) -> Trade:
    """Hand-built trade for store tests (1 contract, 20-tick stop, 80-tick target, $7 cost)."""
    sig = Signal(decision_idx, side, "unit", 20000 - side * 20, features=features)
    plan = BracketPlan(side, 20000, 20000 - side * 20, 20000 + side * 80, 20, 80, 1, 2500, 10000, 3200, 9300, 9300 / 3200)
    pnl_ticks = (net_cents + 700) // 125
    reason = exit_reason or ("target" if net_cents > 0 else "stop")
    return Trade(sig, plan, decision_idx + 1, decision_idx + 4, entry_ts, exit_ts, 20000 + side * pnl_ticks, reason,
                 False, pnl_ticks, pnl_ticks * 125, 700, net_cents, 10, 12, 3, np.array([-700, -450, -200]))


def add(store: MemoryStore, eid: int, trade: Trade, prediction: dict | None = None) -> tuple[int, int]:
    did = store.record_decision(eid, trade.signal, trade.entry_ts - 60, prediction)
    return did, store.record_trade(eid, did, trade)


def raw_without_triggers(path) -> sqlite3.Connection:
    """An attacker's connection: drops every protective trigger so rows can be edited."""
    con = sqlite3.connect(path, isolation_level=None)
    for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall():
        con.execute(f"DROP TRIGGER {name}")
    return con


# ---------------------------------------------------------------- schema / migrations
def test_schema_created_with_all_tables(store):
    expected = {"experiments", "decisions", "trades", "rejections", "shadow_trades", "model_registry", "promotions",
                "risk_events", "learning_notes", "research_runs", "audit_log", "schema_version"}
    assert expected <= set(store.tables())
    assert store.schema_version() == LATEST_VERSION == 2


def test_wal_and_foreign_keys_enabled(store):
    assert store._conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert store._conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    with pytest.raises(KeyError):
        store.record_decision(999, Signal(1, 1, "s", 100), T0)      # unknown experiment


def test_reopen_is_idempotent_and_data_survives_restart(tmp_path):
    p = tmp_path / "m.db"
    with MemoryStore(p) as s:
        eid = s.start_experiment("first", {"a": 1}, "datahash", "v0", "research_sim")
        add(s, eid, mk_trade(T0, T0 + 300, 9300, {"x": 1.0}))
        head = s.audit_head()
    for _ in range(3):
        with MemoryStore(p) as s:
            assert s.schema_version() == LATEST_VERSION
            assert s._conn.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0] == LATEST_VERSION
            assert len(s.trades(eid)) == 1 and s.audit_head() == head
            assert s.verify_all()["ok"]


def test_forward_migration_from_v1_preserves_data(tmp_path):
    p = tmp_path / "old.db"
    with MemoryStore(p, target_version=1) as old:
        assert old.schema_version() == 1 and "shadow_trades" not in old.tables()
        eid = old.start_experiment("legacy", {}, "h", "v0", "training")
        _, tid = add(old, eid, mk_trade(T0, T0 + 300, -3200, {"x": 2.0}))
    with MemoryStore(p) as new:
        assert new.schema_version() == 2 and "shadow_trades" in new.tables()
        assert [t["id"] for t in new.trades(eid)] == [tid]
        assert new.verify_all()["ok"]
        with pytest.raises(ValueError):
            MemoryStore(p, target_version=1)                        # no downgrades


def test_database_newer_than_code_is_refused(tmp_path):
    p = tmp_path / "future.db"
    MemoryStore(p).close()
    con = sqlite3.connect(p)
    con.execute("INSERT INTO schema_version VALUES (99, 'from the future', 'x')")
    con.commit()
    con.close()
    with pytest.raises(RuntimeError):
        MemoryStore(p)


def test_experiment_category_is_validated(store):
    for bad in ("all", "", "live", None):
        with pytest.raises(ValueError):
            store.start_experiment("x", {}, "h", "v", bad)
    eid = store.start_experiment("ok", {"cfg": [1, 2]}, "h", "v", "forward_paper")
    exp = store.experiment(eid)
    assert exp["category"] == "forward_paper" and exp["config"] == {"cfg": [1, 2]}
    with pytest.raises(sqlite3.IntegrityError):                     # the CHECK constraint backs the API up
        store._conn.execute("INSERT INTO experiments VALUES (50, 'n', 'live', '{}', 'h', 'v', 't')")


# ---------------------------------------------------------------- round trip of real simulator trades
def test_round_trip_of_real_simulator_trades(store, synthetic_run):
    bars, res = synthetic_run
    eid = store.start_experiment("synthetic probe", {"seed": 2}, "synthetic", "test", "synthetic_stress")
    for t in res.trades:
        did = store.record_decision(eid, t.signal, bars.ts, {"p_win": 0.25})
        store.record_trade(eid, did, t, {"note": "synthetic"})
    back = store.trade_objects(eid)
    assert back == res.trades                                       # signal, plan and every outcome field
    for a, b in zip(back, res.trades):
        assert np.array_equal(a.marks_cents, b.marks_cents)
        assert a.realised_r == b.realised_r and a.win == b.win
    rows = store.trades(eid)
    t0, r0 = res.trades[0], rows[0]
    for name in ("fill_idx", "exit_idx", "entry_ts", "exit_ts", "exit_ticks", "exit_reason", "ambiguous_same_bar",
                 "pnl_ticks", "gross_pnl_cents", "cost_cents", "net_pnl_cents", "mfe_ticks", "mae_ticks", "bars_held"):
        assert r0[name] == getattr(t0, name)
    for name in ("entry_ticks", "stop_ticks", "target_ticks", "risk_ticks", "reward_ticks", "qty", "gross_risk_cents",
                 "gross_reward_cents", "net_risk_cents", "net_reward_cents", "planned_rr"):
        assert r0[name] == getattr(t0.plan, name)
    assert r0["realised_r"] == t0.realised_r and r0["win"] == t0.win
    assert r0["extra"] == {"note": "synthetic"} and r0["frozen_prediction"] == {"p_win": 0.25}
    assert r0["features"] == {"k": 0.0, "mod3": 0, "atr": 3.5}
    assert r0["decision_ts"] == int(bars.ts[t0.signal.decision_idx]) and r0["category"] == "synthetic_stress"
    assert len(rows) == len(res.trades)                             # losers included: nothing dropped
    assert sum(not r["win"] for r in rows) == sum(not t.win for t in res.trades) > 0


def test_decision_hash_is_sha256_of_canonical_json(store):
    eid = store.start_experiment("h", {}, "h", "v", "research_sim")
    sig = Signal(7, -1, "fade", 20040, level_ticks=20030, target_hint_ticks=19900, max_reward_ticks=200,
                 expiry_bars=2, features={"z": 1.25, "a": 3})
    did = store.record_decision(eid, sig, T0, {"p_win": 0.31, "model": "logit-v0"})
    row = store.decisions(eid)[0]
    expected = canonical_json({
        "experiment_id": eid, "decision_ts": T0, "frozen_prediction": {"p_win": 0.31, "model": "logit-v0"},
        "signal": {"decision_idx": 7, "side": -1, "strategy": "fade", "stop_ticks": 20040, "level_ticks": 20030,
                   "target_hint_ticks": 19900, "max_reward_ticks": 200, "expiry_bars": 2,
                   "features": {"z": 1.25, "a": 3}}})
    assert row["id"] == did and row["sha256"] == hashlib.sha256(expected.encode()).hexdigest()
    assert row["frozen_prediction"] == {"p_win": 0.31, "model": "logit-v0"} and row["decision_ts"] == T0
    frozen = store.audit_events("decisions_frozen")[-1]
    assert frozen["seq"] == row["audit_seq"]
    assert frozen["event"]["digest"] == hashlib.sha256(row["sha256"].encode()).hexdigest()


def test_numpy_and_nan_features_are_stored_as_plain_json(store):
    eid = store.start_experiment("n", {}, "h", "v", "research_sim")
    t = mk_trade(T0, T0 + 300, 9300, {"i": np.int64(4), "f": np.float32(0.5), "nan": float("nan"), "b": np.bool_(True)})
    add(store, eid, t)
    assert store.trades(eid)[0]["features"] == {"i": 4, "f": 0.5, "nan": None, "b": True}
    with pytest.raises(TypeError):
        store.record_decision(eid, Signal(1, 1, "s", 100, features={"obj": object()}), T0)


# ---------------------------------------------------------------- frozen before reveal
def test_trade_requires_existing_decision(store):
    eid = store.start_experiment("f", {}, "h", "v", "research_sim")
    with pytest.raises(FrozenDecisionError):
        store.record_trade(eid, 12345, mk_trade(T0, T0 + 300, 9300, {"x": 1.0}))
    assert store.trades(eid) == []


def test_trade_must_match_the_frozen_signal(store):
    eid = store.start_experiment("f", {}, "h", "v", "research_sim")
    frozen = mk_trade(T0, T0 + 300, 9300, {"x": 1.0})
    did = store.record_decision(eid, frozen.signal, T0 - 60, {"p_win": 0.2})
    for changed in (mk_trade(T0, T0 + 300, 9300, {"x": 1.5}),        # features rewritten after the fact
                    mk_trade(T0, T0 + 300, 9300, {"x": 1.0}, side=-1),
                    mk_trade(T0, T0 + 300, 9300, {"x": 1.0}, decision_idx=6)):
        with pytest.raises(FrozenDecisionError):
            store.record_trade(eid, did, changed)
    assert store.record_trade(eid, did, frozen) == 1


def test_trade_cannot_precede_or_cross_experiments_or_duplicate(store):
    e1 = store.start_experiment("a", {}, "h", "v", "research_sim")
    e2 = store.start_experiment("b", {}, "h", "v", "historical_oos")
    t = mk_trade(T0, T0 + 300, -3200, {"x": 1.0})
    late = store.record_decision(e1, t.signal, T0)                   # "decision" stamped at the entry itself
    with pytest.raises(FrozenDecisionError):
        store.record_trade(e1, late, t)
    did = store.record_decision(e1, t.signal, T0 - 60)
    with pytest.raises(FrozenDecisionError):
        store.record_trade(e2, did, t)                               # decision belongs to another experiment
    store.record_trade(e1, did, t)
    with pytest.raises(sqlite3.IntegrityError):
        store.record_trade(e1, did, t)                               # one outcome per decision, no re-rolls
    assert len(store.trades(e1)) == 1 and store.trades(e2) == []


def test_database_trigger_enforces_frozen_before_reveal(store):
    eid = store.start_experiment("f", {}, "h", "v", "research_sim")
    did, _ = add(store, eid, mk_trade(T0, T0 + 300, 9300, {"x": 1.0}))
    cols = [r[1] for r in store._conn.execute("PRAGMA table_info(trades)")]
    row = list(store._conn.execute("SELECT * FROM trades WHERE id = 1").fetchone())
    d2 = store.record_decision(eid, Signal(9, 1, "unit", 19980, features={"x": 2.0}), T0 + 600)
    forged = dict(zip(cols, row), id=2, decision_id=d2, decision_sha256="0" * 64)   # wrong hash
    sql = f"INSERT INTO trades ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
    with pytest.raises(sqlite3.IntegrityError, match="frozen-before-reveal"):
        store._conn.execute(sql, list(forged.values()))
    sha = store.decisions(eid)[1]["sha256"]
    forged.update(decision_sha256=sha, entry_ts=T0 + 600)            # entry not after the decision bar
    with pytest.raises(sqlite3.IntegrityError, match="frozen-before-reveal"):
        store._conn.execute(sql, list(forged.values()))
    forged.update(entry_ts=T0 + 660, exit_ts=T0 + 900, audit_seq=store.decisions(eid)[1]["audit_seq"])
    with pytest.raises(sqlite3.IntegrityError, match="frozen-before-reveal"):
        store._conn.execute(sql, list(forged.values()))              # not recorded AFTER the decision's audit entry


def test_decision_is_committed_before_its_trade_in_the_audit_log(store):
    eid = store.start_experiment("f", {}, "h", "v", "research_sim")
    add(store, eid, mk_trade(T0, T0 + 300, 9300, {"x": 1.0}))
    d, t = store.decisions(eid)[0], store.trades(eid)[0]
    assert d["audit_seq"] < t["audit_seq"] and t["decision_sha256"] == d["sha256"]
    types = [e["event"]["type"] for e in store.audit_events()]
    assert types == ["experiment_started", "decisions_frozen", "trades_recorded"]


def test_failed_batch_rolls_back_completely(store):
    eid = store.start_experiment("f", {}, "h", "v", "research_sim")
    good = [mk_trade(T0 + 600 * k, T0 + 600 * k + 300, 9300, {"x": float(k)}, decision_idx=k) for k in range(5)]
    ids = store.record_decisions_bulk(eid, [t.signal for t in good], np.arange(10) * 600 + T0 - 60)
    head = store.audit_head()
    items = list(zip(ids, good))
    items[3] = (ids[3], mk_trade(T0, T0 + 300, 9300, {"x": 99.0}, decision_idx=3))   # does not match its decision
    with pytest.raises(FrozenDecisionError):
        store.record_trades_bulk(eid, items)
    assert store.trades(eid) == [] and store.audit_head() == head
    assert len(store.record_trades_bulk(eid, list(zip(ids, good)))) == 5


# ---------------------------------------------------------------- append-only
@pytest.mark.parametrize("sql", [
    "UPDATE trades SET net_pnl_cents = 99999 WHERE id = 1",
    "DELETE FROM trades WHERE net_pnl_cents < 0",
    "UPDATE decisions SET frozen_prediction_json = '{}' WHERE id = 1",
    "DELETE FROM decisions",
    "UPDATE audit_log SET event_json = '{}' WHERE seq = 1",
    "DELETE FROM audit_log WHERE seq = 1",
    "DELETE FROM rejections",
    "UPDATE experiments SET category = 'historical_oos'",
])
def test_append_only_triggers_block_update_and_delete(tmp_path, sql):
    p = tmp_path / "m.db"
    with MemoryStore(p) as s:
        eid = s.start_experiment("a", {}, "h", "v", "research_sim")
        loser = mk_trade(T0, T0 + 300, -3200, {"x": 1.0})
        add(s, eid, loser)
        s.record_rejection(eid, Rejection(loser.signal, "risk_refused", "daily_loss_limit"))
    con = sqlite3.connect(p)                                         # a different process, same file
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        con.execute(sql)
    con.close()
    with MemoryStore(p) as s:
        assert len(s.trades(eid)) == 1 and s.verify_all()["ok"]


def test_no_update_or_delete_api_exists():
    public = [n for n in dir(MemoryStore) if not n.startswith("_")]
    assert not [n for n in public if any(w in n.lower() for w in ("update", "delete", "remove", "drop", "reset"))]


# ---------------------------------------------------------------- audit chain
def test_audit_chain_appends_and_verifies(store):
    assert store.audit_head() == (0, GENESIS_HASH) and store.audit_verify()
    s1 = store.audit_append({"type": "note", "text": "first"})
    s2 = store.audit_append({"type": "note", "text": "second", "n": np.int64(3)})
    assert (s1, s2) == (1, 2) and store.audit_verify()
    rows = store._conn.execute("SELECT seq, event_json, prev_hash, hash FROM audit_log ORDER BY seq").fetchall()
    assert rows[0]["prev_hash"] == GENESIS_HASH and rows[1]["prev_hash"] == rows[0]["hash"]
    for r in rows:
        assert r["hash"] == hashlib.sha256((r["prev_hash"] + r["event_json"]).encode()).hexdigest()
    assert [e["event"]["text"] for e in store.audit_events("note")] == ["first", "second"]
    with pytest.raises(TypeError):
        store.audit_append("not a dict")


@pytest.mark.parametrize("attack", ["edit_event", "edit_and_rehash", "delete_middle", "edit_ts", "reorder"])
def test_audit_tampering_is_detected(tmp_path, attack):
    p = tmp_path / "m.db"
    with MemoryStore(p) as s:
        for k in range(5):
            s.audit_append({"type": "note", "k": k})
        assert s.audit_verify()
    con = raw_without_triggers(p)
    if attack == "edit_event":
        con.execute("UPDATE audit_log SET event_json = replace(event_json, '\"k\":2', '\"k\":7') WHERE seq = 3")
    elif attack == "edit_and_rehash":                               # attacker recomputes the edited row's own hash
        prev, ev = con.execute("SELECT prev_hash, event_json FROM audit_log WHERE seq = 3").fetchone()
        ev = ev.replace('"k":2', '"k":7')
        con.execute("UPDATE audit_log SET event_json = ?, hash = ? WHERE seq = 3",
                    (ev, hashlib.sha256((prev + ev).encode()).hexdigest()))
    elif attack == "delete_middle":
        con.execute("DELETE FROM audit_log WHERE seq = 3")
    elif attack == "edit_ts":
        con.execute("UPDATE audit_log SET ts = '1999-01-01T00:00:00+00:00' WHERE seq = 2")
    else:
        con.execute("UPDATE audit_log SET seq = 99 WHERE seq = 2")
    con.close()
    with MemoryStore(p) as s:
        assert s.audit_verify() is False
        assert s.audit_problems() and s.verify_all()["ok"] is False


def test_tampered_trade_and_decision_rows_are_detected(tmp_path):
    p = tmp_path / "m.db"
    with MemoryStore(p) as s:
        eid = s.start_experiment("a", {}, "h", "v", "research_sim")
        for k in range(4):
            add(s, eid, mk_trade(T0 + 600 * k, T0 + 600 * k + 300, -3200, {"x": float(k)}, decision_idx=k),
                {"p_win": 0.2})
        assert s.verify_all()["ok"]
    con = raw_without_triggers(p)
    con.execute("UPDATE trades SET net_pnl_cents = 9300, win = 1, realised_r = 2.9 WHERE id = 2")   # loser -> winner
    con.execute("UPDATE decisions SET frozen_prediction_json = '{\"p_win\":0.9}' WHERE id = 3")   # prediction rewritten
    con.close()
    with MemoryStore(p) as s:
        report = s.verify_all()
        assert report["ok"] is False
        text = " ".join(report["problems"])
        assert "trades: row 2" in text and "decisions: row 3" in text
        assert s.audit_verify()                                      # the chain itself was not touched


def test_deleting_a_losing_trade_is_detected(tmp_path):
    p = tmp_path / "m.db"
    with MemoryStore(p) as s:
        eid = s.start_experiment("a", {}, "h", "v", "research_sim")
        trades = [mk_trade(T0 + 600 * k, T0 + 600 * k + 300, -3200 if k % 2 else 9300, {"x": float(k)},
                           decision_idx=k) for k in range(6)]
        ids = s.record_decisions_bulk(eid, [t.signal for t in trades], np.arange(10) * 600 + T0 - 60)
        s.record_trades_bulk(eid, list(zip(ids, trades)))
    con = raw_without_triggers(p)
    con.execute("DELETE FROM trades WHERE net_pnl_cents < 0")
    con.close()
    with MemoryStore(p) as s:
        assert s.verify_all()["ok"] is False


# ---------------------------------------------------------------- category separation
def test_categories_are_never_merged(store):
    oos = store.start_experiment("oos", {}, "h", "v", "historical_oos")
    sim = store.start_experiment("sim", {}, "h", "v", "monte_carlo")
    for k in range(4):                                               # 1 win / 3 losses out of sample
        add(store, oos, mk_trade(T0 + 600 * k, T0 + 600 * k + 300, 9300 if k == 0 else -3200, {"x": float(k)}))
    for k in range(10):                                              # 10 wins in simulation
        add(store, sim, mk_trade(T0 + 600 * k, T0 + 600 * k + 300, 9300, {"x": float(k)}))
    a, b = store.summary("historical_oos"), store.summary("monte_carlo")
    assert (a["n_trades"], a["wins"], a["win_rate"]) == (4, 1, 0.25)
    assert (b["n_trades"], b["wins"], b["win_rate"]) == (10, 10, 1.0)
    assert a["net_pnl_cents"] == 9300 - 3 * 3200 and a["category"] == "historical_oos"
    assert a["win_rate_wilson_low"] < 0.25 < a["win_rate_wilson_high"]
    assert store.summary("training")["n_trades"] == 0 and store.summary("training")["win_rate"] is None
    for bad in (None, "all", "*", "", ["historical_oos", "monte_carlo"]):
        with pytest.raises((ValueError, TypeError)):
            store.summary(bad)
    every = store.summaries()
    assert set(every) == set(CATEGORIES) and "all" not in every
    assert sum(v["n_trades"] for v in every.values()) == 14        # each trade in exactly one bucket
    assert store.summary("historical_oos", oos)["n_trades"] == 4
    with pytest.raises(ValueError):
        store.summary("historical_oos", sim)                        # experiment is in another category
    assert [e["id"] for e in store.experiments("monte_carlo")] == [sim]


def test_rejections_are_recorded_and_counted_per_category(store, synthetic_run):
    bars, res = synthetic_run
    eid = store.start_experiment("r", {}, "h", "v", "shadow")
    sig = res.trades[0].signal
    did = store.record_decision(eid, sig, bars)
    store.record_rejection(eid, Rejection(sig, "risk_refused", "daily_loss_limit"), decision_id=did)
    store.record_rejections_bulk(eid, [Rejection(sig, "stale_gap"), Rejection(sig, "risk_refused", "kill_switch")])
    rows = store.rejections(eid)
    assert [r["reason"] for r in rows] == ["risk_refused", "stale_gap", "risk_refused"]
    assert rows[0]["detail"] == "daily_loss_limit" and rows[0]["decision_id"] == did
    assert rows[0]["signal"]["strategy"] == "probe" and rows[0]["signal"]["features"]["mod3"] == 0
    s = store.summary("shadow")
    assert s["n_rejections"] == 3 and s["rejection_reasons"] == {"risk_refused": 2, "stale_gap": 1}
    assert store.summary("training")["n_rejections"] == 0


def test_research_run_counters_stay_separate(store):
    a = store.start_experiment("oos", {}, "h", "v", "historical_oos")
    b = store.start_experiment("mc", {}, "h", "v", "monte_carlo")
    store.record_research_run(a, unique_market_dates=58, unique_signals=400, unique_trades=120)
    store.record_research_run(b, unique_market_dates=58, unique_signals=0, unique_trades=0,
                              simulated_scenarios=5_000, bootstrap_paths=1_000_000)
    oos, mc = store.research_counters("historical_oos"), store.research_counters("monte_carlo")
    assert oos["sum_unique_trades"] == 120 and oos["sum_bootstrap_paths"] == 0
    assert mc["sum_unique_trades"] == 0 and mc["sum_bootstrap_paths"] == 1_000_000
    assert mc["max_unique_market_dates"] == 58                      # a million paths are still 58 dates
    assert {"sum_unique_signals", "sum_unique_trades", "sum_training_examples", "sum_simulated_scenarios",
            "sum_bootstrap_paths", "max_unique_market_dates"} <= set(oos)
    with pytest.raises(ValueError):
        store.research_counters("all")
    with pytest.raises(ValueError):
        store.record_research_run(a, unique_market_dates=-1, unique_signals=0, unique_trades=0)
    with pytest.raises(TypeError):
        store.record_research_run(a, 58, 400, 120)                  # counters must be named, never positional


# ---------------------------------------------------------------- similarity
def _similarity_store(store, n=40, category="research_sim"):
    eid = store.start_experiment("s", {}, "h", "v", category)
    rng = np.random.default_rng(0)
    trades = []
    for k in range(n):
        feats = {"x": float(rng.normal()), "y": float(rng.normal() * 100), "only_some": 1.0 if k % 2 else None}
        feats = {a: b for a, b in feats.items() if b is not None}
        trades.append(mk_trade(T0 + 1_000 * k, T0 + 1_000 * k + 500, 9300 if k % 4 == 0 else -3200, feats,
                               decision_idx=k))
    ids = store.record_decisions_bulk(eid, [t.signal for t in trades], T0 - 60 + 1_000 * np.arange(n))
    store.record_trades_bulk(eid, list(zip(ids, trades)))
    return eid, trades


def test_similar_returns_nearest_by_standardised_distance(store):
    eid, trades = _similarity_store(store)
    q = dict(trades[7].signal.features)
    res = store.similar(q, T0 + 10**9, k=5)
    assert isinstance(res, list) and len(res) == 5
    assert res[0]["trade_id"] == 8 and res[0]["distance"] == pytest.approx(0.0)
    assert [r["distance"] for r in res] == sorted(r["distance"] for r in res)
    # brute-force check of the standardised distance on shared keys x, y
    xs = np.array([[t.signal.features["x"], t.signal.features["y"]] for t in trades])
    d = np.sqrt((((xs - xs[7]) / xs.std(axis=0)) ** 2).mean(axis=1))
    both = store.similar({"x": q["x"], "y": q["y"]}, T0 + 10**9, k=5)
    assert [r["trade_id"] for r in both] == [int(i) + 1 for i in np.argsort(d, kind="stable")[:5]]
    assert both[1]["distance"] == pytest.approx(np.sort(d)[1])
    s = both.summary
    assert s["n"] == 5 and s["wins"] == sum(r["win"] for r in both)
    assert s["win_rate_wilson_low"] <= s["win_rate"] <= s["win_rate_wilson_high"]
    assert s["mean_realised_r"] == pytest.approx(np.mean([r["realised_r"] for r in both]))
    assert s["features_used"] == ["x", "y"] and s["mixed_categories"] is False


def test_similar_has_no_future_leakage(store, tmp_path):
    eid, trades = _similarity_store(store)
    q = {"x": 0.1, "y": -20.0}
    for cut in (0, 9, 10, 25):
        before = trades[cut].exit_ts                                 # trade `cut` exits exactly AT before_ts
        res = store.similar(q, before, k=50)
        assert len(res) == cut and all(r["exit_ts"] < before for r in res)
        assert res.summary["n_eligible"] == cut
    # prefix invariance: the answer at time T equals the answer of a store that never saw the future
    cut = 15
    with MemoryStore(tmp_path / "prefix.db") as past:
        e2 = past.start_experiment("s", {}, "h", "v", "research_sim")
        ids = past.record_decisions_bulk(e2, [t.signal for t in trades[:cut]], T0 - 60 + 1_000 * np.arange(40))
        past.record_trades_bulk(e2, list(zip(ids, trades[:cut])))
        a = store.similar(q, trades[cut].entry_ts, k=6)
        b = past.similar(q, trades[cut].entry_ts, k=6)
        assert [(r["trade_id"], r["distance"]) for r in a] == [(r["trade_id"], r["distance"]) for r in b]
        assert a.summary["win_rate"] == b.summary["win_rate"]


def test_similar_sees_new_trades_and_handles_empty_cases(store):
    assert store.similar({"x": 1.0}, T0, k=3) == [] and store.similar({"x": 1.0}, T0).summary["n"] == 0
    eid, trades = _similarity_store(store, n=6)
    assert len(store.similar({"x": 0.0}, T0 + 10**9, k=50)) == 6
    add(store, eid, mk_trade(T0 + 50_000, T0 + 50_500, 9300, {"x": 0.0}, decision_idx=30))
    assert len(store.similar({"x": 0.0}, T0 + 10**9, k=50)) == 7     # incremental cache picks it up
    assert store.similar({"unknown_feature": 1.0}, T0 + 10**9) == []
    assert store.similar({"x": float("nan"), "flag": True}, T0 + 10**9) == []
    assert len(store.similar({"only_some": 1.0}, T0 + 10**9, k=50)) == 3   # only trades that HAVE the feature
    with pytest.raises(TypeError):
        store.similar({"x": 1.0}, 1.5e9)
    with pytest.raises(ValueError):
        store.similar({"x": 1.0}, T0, k=0)


def test_similar_does_not_pool_categories(store):
    _similarity_store(store, n=8, category="historical_oos")
    _similarity_store(store, n=8, category="monte_carlo")
    mixed = store.similar({"x": 0.0, "y": 0.0}, T0 + 10**9, k=16)
    assert mixed.summary["mixed_categories"] is True and mixed.summary["win_rate"] is None
    assert set(mixed.summary["by_category"]) == {"historical_oos", "monte_carlo"}
    assert sum(v["n"] for v in mixed.summary["by_category"].values()) == 16
    only = store.similar({"x": 0.0, "y": 0.0}, T0 + 10**9, k=16, category="historical_oos")
    assert {r["category"] for r in only} == {"historical_oos"} and only.summary["win_rate"] is not None
    with pytest.raises(ValueError):
        store.similar({"x": 0.0}, T0, category="all")


# ---------------------------------------------------------------- backup / restore / speed
def test_backup_and_restore(tmp_path, synthetic_run):
    bars, res = synthetic_run
    with MemoryStore(tmp_path / "live.db") as s:
        eid = s.start_experiment("b", {"k": 1}, "h", "v", "synthetic_stress")
        ids = s.record_decisions_bulk(eid, [t.signal for t in res.trades], bars)
        s.record_trades_bulk(eid, list(zip(ids, res.trades)))
        dest = s.backup(tmp_path / "backups" / "copy.db")
        with pytest.raises(FileExistsError):
            s.backup(dest)                                           # never overwrite an existing backup
        add(s, eid, mk_trade(int(bars.ts[-1]) + 600, int(bars.ts[-1]) + 900, 9300, {"k": 1.0}, decision_idx=len(bars) - 1))
        original_head = s.audit_head()
    with MemoryStore.restore(dest, tmp_path / "restored.db") as r:
        assert r.trade_objects(eid) == res.trades                   # state as of the backup, not later
        assert r.verify_all()["ok"] and r.audit_head() != original_head
        assert r.summary("synthetic_stress")["n_trades"] == len(res.trades)
    with pytest.raises(FileExistsError):
        MemoryStore.restore(dest, tmp_path / "restored.db")
    with pytest.raises(FileNotFoundError):
        MemoryStore.restore(tmp_path / "nope.db", tmp_path / "x.db")


def test_restore_refuses_a_tampered_backup(tmp_path):
    with MemoryStore(tmp_path / "live.db") as s:
        eid = s.start_experiment("b", {}, "h", "v", "research_sim")
        add(s, eid, mk_trade(T0, T0 + 300, -3200, {"x": 1.0}))
        dest = s.backup(tmp_path / "copy.db")
    con = raw_without_triggers(dest)
    con.execute("UPDATE trades SET net_pnl_cents = 9300")
    con.close()
    with pytest.raises(RuntimeError, match="failed verification"):
        MemoryStore.restore(dest, tmp_path / "restored.db")


def test_bulk_inserts_are_fast(store):
    n = 5_000
    eid = store.start_experiment("bulk", {}, "h", "v", "research_sim")
    trades = [mk_trade(T0 + 600 * k, T0 + 600 * k + 300, 9300 if k % 4 == 0 else -3200,
                       {"x": float(k), "y": k % 7, "z": 0.5}, decision_idx=k) for k in range(n)]
    ts = T0 - 60 + 600 * np.arange(n)
    t0 = time.perf_counter()
    ids = store.record_decisions_bulk(eid, [t.signal for t in trades], ts)
    t1 = time.perf_counter()
    tids = store.record_trades_bulk(eid, zip(ids, trades))
    t2 = time.perf_counter()
    assert len(ids) == len(tids) == n and tids == list(range(1, n + 1))
    assert n / (t1 - t0) > 2_000 and n / (t2 - t1) > 2_000          # "thousands per second"
    assert store.summary("research_sim")["n_trades"] == n
    assert len(store.audit_events()) == 3                           # one audit entry per batch, not per row
    assert store.verify_all()["ok"]


# ---------------------------------------------------------------- shadow trades, registry, risk events, notes
def test_shadow_trades_are_kept_apart_from_real_trades(store):
    eid = store.start_experiment("sh", {}, "h", "v", "shadow")
    t = mk_trade(T0, T0 + 300, 9300, {"x": 1.0})
    did = store.record_decision(eid, t.signal, T0 - 60)
    store.record_shadow_trade(eid, did, t, "delay0")
    store.record_shadow_trade(eid, did, mk_trade(T0, T0 + 300, -3200, {"x": 1.0}), "delay1")
    with pytest.raises(sqlite3.IntegrityError):
        store.record_shadow_trade(eid, did, t, "delay0")            # one outcome per decision and scenario
    with pytest.raises(FrozenDecisionError):
        store.record_shadow_trade(eid, 777, t, "delay0")
    with pytest.raises(ValueError):
        store.record_shadow_trade(eid, did, t, "")
    assert [r["scenario"] for r in store.shadow_trades(eid)] == ["delay0", "delay1"]
    assert store.trades(eid) == [] and store.summary("shadow")["n_trades"] == 0
    assert store.trade_objects(eid, "shadow_trades")[0] == t and store.verify_all()["ok"]


def test_model_registry_and_promotion_history(store):
    mid = store.register_model("gate", "0.1", "ab" * 32, "checkpoints/gate-0.1.pkl", {"auc": 0.52})
    with pytest.raises(sqlite3.IntegrityError):
        store.register_model("gate", "0.1", "cd" * 32)              # a version is never silently replaced
    store.record_promotion(mid, "rejected", "challenger", "challenger", ["sample too small"], {"n": 40})
    store.record_promotion(mid, "promoted", "challenger", "champion", ["passed all rules"])
    with pytest.raises(ValueError):
        store.record_promotion(mid, "maybe", "a", "b", [])
    assert store.models()[0]["metadata"] == {"auc": 0.52}
    hist = store.promotions(mid)
    assert [h["decision"] for h in hist] == ["rejected", "promoted"]   # rejections stay in the history
    assert hist[0]["reasons"] == ["sample too small"] and hist[0]["evidence"] == {"n": 40}


def test_risk_engine_events_and_audit_sink_integration(store):
    eid = store.start_experiment("risk", {}, "h", "v", "research_sim")
    eng = RiskEngine(RiskConfig(daily_loss_limit_fraction=1.0, weekly_loss_limit_fraction=1.0), 1_000_000,
                     audit_sink=store.audit_append)
    eng.size(T0, 3_200)
    eng.on_close(T0 + 60, -100_000)                                  # drawdown halt -> audit log
    eng.size(T0 + 600, 3_200)
    eng.size("garbage", 1)
    assert eng.manual_reset(T0 + 900, "operator", "reviewed") is True
    assert [e["event"]["type"] for e in store.audit_events()][-2:] == ["risk_halt", "risk_manual_reset"]
    assert store.record_risk_events(eid, eng.events) == len(eng.events)
    rows = store.risk_events(eid)
    assert [r["reason"] for r in rows if r["kind"] == "refusal"] == ["max_drawdown_halt", "invalid_input"]
    assert any(r["kind"] == "manual_reset" for r in rows) and store.audit_verify()


def test_learning_notes_carry_the_hindsight_flag(store):
    eid = store.start_experiment("n", {}, "h", "v", "research_sim")
    _, tid = add(store, eid, mk_trade(T0, T0 + 300, -3200, {"x": 1.0}))
    verdict = classify_trade(store.trades(eid)[0], {"max_favourable_ticks": 95, "max_adverse_ticks": 30})
    store.add_learning_note(verdict["category"], verdict["lesson"], experiment_id=eid, trade_id=tid,
                            uses_hindsight=verdict["uses_hindsight"], data=verdict["metrics"])
    note = store.learning_notes(eid)[0]
    assert note["uses_hindsight"] is True and note["category"] == "stopped_then_target_reached"
    assert note["trade_id"] == tid and note["data"]["exit_reason"] == "stop"


# ---------------------------------------------------------------- mistake taxonomy
def td(**kw):
    base = dict(exit_reason="stop", net_pnl_cents=-3200, risk_ticks=20, reward_ticks=80, mfe_ticks=5, mae_ticks=20,
                bars_held=30, ambiguous_same_bar=False, pnl_ticks=-20)
    base.update(kw)
    return base


@pytest.mark.parametrize("kw,post,category,avoidable,quality", [
    (dict(exit_reason="stop_gap", pnl_ticks=-31), None, "gap_or_slippage", False, "not_assessed"),
    (dict(pnl_ticks=-24), None, "gap_or_slippage", False, "not_assessed"),          # stop slipped 4 ticks
    (dict(), {"max_favourable_ticks": 80}, "stopped_then_target_reached", True, "questionable"),
    (dict(bars_held=2, mfe_ticks=4), None, "immediate_adverse", True, "poor"),
    (dict(bars_held=2, mfe_ticks=5), None, "target_never_threatened", False, "sound"),   # MFE = 0.25R: not "immediate"
    (dict(bars_held=4, mfe_ticks=0), None, "target_never_threatened", False, "sound"),
    (dict(mfe_ticks=64), None, "near_miss_target", False, "sound"),
    (dict(mfe_ticks=63), None, "stopped_after_partial_progress", False, "sound"),
    (dict(mfe_ticks=19), None, "target_never_threatened", False, "sound"),
    (dict(mfe_ticks=20), None, "stopped_after_partial_progress", False, "sound"),
    (dict(exit_reason="time", net_pnl_cents=-900, pnl_ticks=-2), None, "time_exit_loss", False, "sound"),
    (dict(exit_reason="session_flat", net_pnl_cents=-900, pnl_ticks=-2), None, "time_exit_loss", False, "sound"),
    (dict(exit_reason="target", net_pnl_cents=9300, pnl_ticks=80, mfe_ticks=80, mae_ticks=6), None,
     "clean_target", False, "sound"),
    (dict(exit_reason="target", net_pnl_cents=9300, pnl_ticks=80, mfe_ticks=80, mae_ticks=16), None,
     "lucky_win", False, "questionable"),
    (dict(exit_reason="target", net_pnl_cents=9300, pnl_ticks=80, mfe_ticks=80, mae_ticks=15), None,
     "clean_target", False, "sound"),
    (dict(exit_reason="time", net_pnl_cents=1800, pnl_ticks=20, mfe_ticks=40, mae_ticks=3), None,
     "time_exit_win", False, "sound"),
    (dict(exit_reason="time", net_pnl_cents=1800, pnl_ticks=20, mfe_ticks=40, mae_ticks=19), None,
     "lucky_win", False, "questionable"),
    (dict(exit_reason="time", net_pnl_cents=0, pnl_ticks=6), None, "scratch", False, "not_assessed"),
    (dict(exit_reason="mystery"), None, "other_loss", False, "not_assessed"),
])
def test_taxonomy_cases(kw, post, category, avoidable, quality):
    out = classify_trade(td(**kw), post)
    assert out["category"] == category and out["avoidable"] is avoidable and out["decision_quality"] == quality
    assert out["outcome"] == ("loss" if kw.get("net_pnl_cents", -3200) < 0 else
                              "win" if kw.get("net_pnl_cents", -3200) > 0 else "scratch")
    assert isinstance(out["lesson"], str) and len(out["lesson"]) > 20 and out["rules_fired"]
    assert out["uses_hindsight"] is (post is not None)


def test_hindsight_is_labelled_and_only_changes_analysis():
    plain = classify_trade(td())
    assert plain["uses_hindsight"] is False and plain["analysis_only"] is False and plain["hindsight_fields"] == []
    seen = classify_trade(td(), {"max_favourable_ticks": 200, "max_adverse_ticks": 5})
    assert seen["uses_hindsight"] is True and seen["analysis_only"] is True
    assert seen["hindsight_fields"] == ["max_adverse_ticks", "max_favourable_ticks"]
    assert seen["category"] == "stopped_then_target_reached" and "HINDSIGHT" in seen["lesson"]
    not_reached = classify_trade(td(), {"max_favourable_ticks": 79})
    assert not_reached["uses_hindsight"] is True                    # labelled even when it changed nothing
    assert not_reached["category"] == plain["category"] == "target_never_threatened"
    with pytest.raises(ValueError):
        classify_trade(td(), {"something_else": 1})


def test_most_losses_are_variance_not_mistakes():
    rng = np.random.default_rng(1)
    flagged = 0
    for _ in range(300):                                             # plain stop-outs with assorted excursions
        out = classify_trade(td(mfe_ticks=int(rng.integers(5, 79)), bars_held=int(rng.integers(4, 200))))
        flagged += out["avoidable"]
    assert flagged == 0


def test_ambiguous_same_bar_outcomes_are_never_judged():
    out = classify_trade(td(bars_held=1, mfe_ticks=0, ambiguous_same_bar=True))
    assert out["category"] == "immediate_adverse" and out["avoidable"] is False
    assert out["decision_quality"] == "not_assessed" and "same-bar policy" in out["lesson"]


def test_taxonomy_rejects_incomplete_or_invalid_trades():
    bad = td()
    del bad["mfe_ticks"]
    with pytest.raises(ValueError, match="mfe_ticks"):
        classify_trade(bad)
    with pytest.raises(ValueError):
        classify_trade(td(risk_ticks=0))
    with pytest.raises(ValueError):
        classify_trade(td(mae_ticks=float("nan")))


def test_taxonomy_on_real_store_rows_and_post_exit_helper(store, synthetic_run):
    bars, res = synthetic_run
    eid = store.start_experiment("tax", {}, "h", "v", "synthetic_stress")
    ids = store.record_decisions_bulk(eid, [t.signal for t in res.trades], bars.ts)
    store.record_trades_bulk(eid, list(zip(ids, res.trades)))
    for row, trade in zip(store.trades(eid), res.trades):
        out = classify_trade(row)
        assert out["outcome"] == ("win" if trade.net_pnl_cents > 0 else "loss" if trade.net_pnl_cents < 0 else "scratch")
        assert out["uses_hindsight"] is False
        last = min(len(bars) - 1, trade.exit_idx + 60)
        path = post_exit_path_from_bars(bars, trade, last)
        assert path["hindsight"] is True and path["max_favourable_ticks"] >= 0 and path["max_adverse_ticks"] >= 0
        seg = slice(trade.exit_idx + 1, last + 1)
        if path["bars_examined"]:
            best = int(bars.h[seg].max()) if trade.plan.side == 1 else int(bars.l[seg].min())
            assert path["max_favourable_ticks"] == max(0, trade.plan.side * (best - trade.plan.entry_ticks))
        assert classify_trade(row, path)["uses_hindsight"] is True
    with pytest.raises(ValueError):
        post_exit_path_from_bars(bars, res.trades[0], len(bars))


# ---------------------------------------------------------------- rewards
def test_no_trade_reward_is_exactly_zero():
    assert calculate_reward(traded=False) == 0.0
    assert calculate_reward(traded=False, net_pnl_cents=99_999, net_risk_cents=1, drawdown_r=5.0) == 0.0
    assert set(reward_breakdown(traded=False).values()) == {0.0}


def test_reward_is_realised_r_minus_penalties():
    cfg = RewardConfig()
    assert calculate_reward(traded=True, net_pnl_cents=9600, net_risk_cents=3200) == pytest.approx(3.0)
    r = calculate_reward(traded=True, net_pnl_cents=-3200, net_risk_cents=3200, drawdown_r=1.0,
                         calibration_error=0.25, exposure_fraction=0.5, avoidable_cost_r=0.1)
    assert r == pytest.approx(-1.0 - cfg.drawdown * 1.0 - cfg.calibration * 0.25 - cfg.exposure * 0.5
                              - cfg.execution_cost * 0.1)
    parts = reward_breakdown(traded=True, net_pnl_cents=-3200, net_risk_cents=3200, drawdown_r=1.0)
    assert parts["realised_r"] == -1.0 and parts["drawdown_penalty"] == pytest.approx(0.1)
    custom = RewardConfig(drawdown=0.0, calibration=0.0, exposure=0.0, execution_cost=0.0, risk_violation=0.0)
    assert calculate_reward(traded=True, net_pnl_cents=-1600, net_risk_cents=3200, drawdown_r=9.0,
                            config=custom) == -0.5


@pytest.mark.parametrize("kw", [
    dict(net_risk_cents=0), dict(net_risk_cents=-3200), dict(net_risk_cents=None), dict(net_risk_cents=3200.0),
    dict(net_pnl_cents=None), dict(net_pnl_cents=float("nan")), dict(net_pnl_cents=True),
    dict(drawdown_r=-1.0), dict(calibration_error=-0.1), dict(calibration_error=1.5),
    dict(exposure_fraction=2.0), dict(avoidable_cost_r=float("nan")), dict(avoidable_cost_r=-0.5),
    dict(risk_violation="no"),
])
def test_reward_rejects_invalid_risk_and_negative_penalties(kw):
    args = dict(traded=True, net_pnl_cents=3200, net_risk_cents=3200)
    args.update(kw)
    with pytest.raises(ValueError):
        calculate_reward(**args)


def test_risk_violation_can_never_be_rewarded():
    win = calculate_reward(traded=True, net_pnl_cents=32_000, net_risk_cents=3200, risk_violation=True)
    assert win == -RewardConfig().risk_violation                    # a rule-breaking 10R win earns the penalty only
    loss = calculate_reward(traded=True, net_pnl_cents=-3200, net_risk_cents=3200, risk_violation=True)
    assert loss == pytest.approx(-1.0 - RewardConfig().risk_violation) and loss < win < 0


def test_reward_config_rejects_negative_coefficients():
    for kw in (dict(drawdown=-0.1), dict(risk_violation=float("inf")), dict(calibration="0.5"), dict(exposure=True)):
        with pytest.raises(ValueError):
            RewardConfig(**kw)


@settings(max_examples=300, deadline=None)
@given(pnl=st.integers(-10**7, 10**7), risk=st.integers(1, 10**6), dd=st.floats(0, 50), cal=st.floats(0, 1),
       expo=st.floats(0, 1), cost=st.floats(0, 10), viol=st.booleans(),
       coef=st.lists(st.floats(0, 10), min_size=5, max_size=5))
def test_reward_never_exceeds_realised_r(pnl, risk, dd, cal, expo, cost, viol, coef):
    cfg = RewardConfig(*coef)
    r = calculate_reward(traded=True, net_pnl_cents=pnl, net_risk_cents=risk, drawdown_r=dd, calibration_error=cal,
                         exposure_fraction=expo, avoidable_cost_r=cost, risk_violation=viol, config=cfg)
    assert r <= pnl / risk                                           # no bonus term exists
    if viol:
        assert r <= 0.0 and r <= -cfg.risk_violation
    worse = calculate_reward(traded=True, net_pnl_cents=pnl, net_risk_cents=risk, drawdown_r=dd + 1.0,
                             calibration_error=cal, exposure_fraction=expo, avoidable_cost_r=cost + 1.0,
                             risk_violation=viol, config=cfg)
    assert worse <= r                                                # more penalty input never helps
    assert calculate_reward(traded=False, net_pnl_cents=pnl, net_risk_cents=risk, config=cfg) == 0.0
