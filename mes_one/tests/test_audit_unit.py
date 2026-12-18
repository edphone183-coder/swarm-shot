"""Phase-1 tests of the independent replay auditor.

These tests never touch the simulator: every bar fixture and every expected outcome below is
written out BY HAND (integer-tick arithmetic in ``make_record``), then the auditor (Decimal
index points / Decimal dollars) must agree with the honest record and must CATCH each
deliberately corrupted one. All bars here are hand-made SYNTHETIC fixtures, not market data.
"""
from __future__ import annotations

import copy
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from mesone.audit import (audit_backtest, audit_rejections, audit_trade, audit_trade_warnings, bars_to_raw,
                          replay_signal, rules_from_config, trade_to_record)
from mesone.core.instruments import get_instrument
from mesone.core.types import Bars, BracketPlan, ExecConfig, Rejection, Signal, Trade

MES = get_instrument("MES")
T0 = 1_700_000_040
PIVOT = 20000
TV = 125                      # MES cents per tick

BASE_RULES = dict(entry_delay_bars=0, exit_delay_bars=0, round_trip_cost_cents=700, entry_slippage_ticks=0,
                  stop_slippage_ticks=0, exit_slippage_ticks=0, target_fill_through_ticks=1,
                  same_bar_policy="stop_first", min_rr=3.0, min_risk_ticks=6, max_risk_ticks=80,
                  max_hold_bars=240, max_entry_gap_seconds=30,
                  tick_size="0.25", tick_value_cents=125, bar_seconds=60)


def rules(**kw):
    r = dict(BASE_RULES)
    r.update(kw)
    return r


def refl(side: int, p):
    """Fixtures are written in the LONG frame; a short is the mirror image around PIVOT."""
    if p is None:
        return None
    return p if side == 1 else 2 * PIVOT - p


def side_rows(side: int, rows):
    return [(refl(side, o), refl(side, l), refl(side, h), refl(side, c)) if side == -1 else (o, h, l, c)
            for (o, h, l, c) in rows]


def mk_raw(rows, ts=None):
    a = np.array(rows, dtype=np.int64)
    return {"ts": np.asarray(ts if ts is not None else T0 + 60 * np.arange(len(a)), dtype=np.int64),
            "open": a[:, 0] * 0.25, "high": a[:, 1] * 0.25, "low": a[:, 2] * 0.25, "close": a[:, 3] * 0.25}


def mk_bars(rows, ts=None):
    a = np.array(rows, dtype=np.int64)
    ts = np.asarray(ts if ts is not None else T0 + 60 * np.arange(len(a)), dtype=np.int64)
    return Bars("MES", ts, a[:, 0], a[:, 1], a[:, 2], a[:, 3], np.full(len(a), 100), 60, "hand-made synthetic", True)


def make_record(side, rows_long, *, fill, stop, entry, reward, exit_idx, exit_px, reason, mfe, mae,
                d=0, amb=False, qty=1, cost=700, sslip=0, hint=None, cap=None, expiry=3, ts=None):
    """Hand-specified trade (LONG-frame prices in ticks) -> record dict via plain integer arithmetic."""
    rows = side_rows(side, rows_long)
    ts = ts if ts is not None else [T0 + 60 * i for i in range(len(rows))]
    risk = entry - stop
    target = entry + reward
    pnl = exit_px - entry                     # long frame == side * (exit - entry) in the real frame
    gross = pnl * TV * qty
    net_risk = ((risk + sslip) * TV + cost) * qty
    net_reward = (reward * TV - cost) * qty
    marks = [((rows_long[j][3] - entry) * TV - cost) * qty for j in range(fill, exit_idx)]

    def both(name, ticks):
        return {f"{name}_ticks": refl(side, ticks), name: None if ticks is None else refl(side, ticks) * 0.25}

    rec = {"strategy": "hand", "decision_idx": d, "side": side, "max_reward_ticks": cap, "expiry_bars": expiry,
           "tick_size": "0.25", "tick_value_cents": TV, "plan_side": side,
           "risk_ticks": risk, "reward_ticks": reward, "qty": qty,
           "gross_risk_cents": risk * TV * qty, "gross_reward_cents": reward * TV * qty,
           "net_risk_cents": net_risk, "net_reward_cents": net_reward, "planned_rr": net_reward / net_risk,
           "fill_idx": fill, "exit_idx": exit_idx, "entry_ts": ts[fill], "exit_ts": ts[exit_idx],
           "exit_reason": reason, "ambiguous_same_bar": amb, "pnl_ticks": pnl,
           "gross_pnl_cents": gross, "cost_cents": cost * qty, "net_pnl_cents": gross - cost * qty,
           "mfe_ticks": mfe, "mae_ticks": mae, "bars_held": exit_idx - fill, "marks_cents": marks}
    rec.update(both("signal_stop", stop))
    rec.update(both("target_hint", hint))
    rec.update(both("entry", entry))
    rec.update(both("stop", stop))
    rec.update(both("target", target))
    rec.update(both("exit", exit_px))
    return rec


def to_trade(rec) -> Trade:
    sig = Signal(decision_idx=rec["decision_idx"], side=rec["side"], strategy=rec["strategy"],
                 stop_ticks=rec["signal_stop_ticks"], target_hint_ticks=rec["target_hint_ticks"],
                 max_reward_ticks=rec["max_reward_ticks"], expiry_bars=rec["expiry_bars"])
    plan = BracketPlan(rec["plan_side"], rec["entry_ticks"], rec["stop_ticks"], rec["target_ticks"],
                       rec["risk_ticks"], rec["reward_ticks"], rec["qty"], rec["gross_risk_cents"],
                       rec["gross_reward_cents"], rec["net_risk_cents"], rec["net_reward_cents"],
                       rec["planned_rr"])
    return Trade(sig, plan, rec["fill_idx"], rec["exit_idx"], rec["entry_ts"], rec["exit_ts"], rec["exit_ticks"],
                 rec["exit_reason"], rec["ambiguous_same_bar"], rec["pnl_ticks"], rec["gross_pnl_cents"],
                 rec["cost_cents"], rec["net_pnl_cents"], rec["mfe_ticks"], rec["mae_ticks"], rec["bars_held"],
                 np.array(rec["marks_cents"], dtype=np.int64))


# ---------------------------------------------------------------------------------------------
# hand-built scenarios (LONG frame). Base bracket: entry 20000, stop 19990 -> risk 10 ticks,
# net risk 10*125+700 = 1950c, min reward: r*125-700 >= 5850 -> r = 53 (52 gives 5800), target 20053.
# ---------------------------------------------------------------------------------------------
B0 = (20000, 20002, 19998, 20000)          # decision bar
B1 = (20000, 20010, 19995, 20008)          # fill bar (open 20000)
B2 = (20008, 20030, 20005, 20028)
BASE = dict(fill=1, stop=19990, entry=20000, reward=53)


def sc_target():
    rows = [B0, B1, B2, (20028, 20054, 20020, 20050), (20050, 20060, 20040, 20045)]
    return rows, {}, dict(BASE, exit_idx=3, exit_px=20053, reason="target", mfe=54, mae=5)


def sc_touch_then_stop():
    rows = [B0, B1, B2, (20028, 20053, 20020, 20050), (20050, 20052, 19989, 19995)]
    return rows, {}, dict(BASE, exit_idx=4, exit_px=19990, reason="stop", mfe=53, mae=10)


def sc_stop_on_fill_bar():
    rows = [B0, (20000, 20003, 19990, 19992), B2]
    return rows, {}, dict(BASE, exit_idx=1, exit_px=19990, reason="stop", mfe=3, mae=10)


def sc_stop_gap():
    rows = [B0, B1, (19985, 19988, 19980, 19986), B2]
    return rows, {}, dict(BASE, exit_idx=2, exit_px=19985, reason="stop_gap", mfe=10, mae=15)


def sc_stop_gap_slippage():
    # stop slippage 2: net risk (10+2)*125+700 = 2200c; r*125-700 >= 6600 -> r = 59 (58 gives 6550)
    rows = [B0, B1, (19985, 19988, 19980, 19986), B2]
    return rows, dict(stop_slippage_ticks=2), dict(BASE, reward=59, sslip=2, exit_idx=2, exit_px=19983,
                                                   reason="stop_gap", mfe=10, mae=17)


def sc_stop_slippage():
    rows = [B0, B1, (20008, 20009, 19990, 19995), B2]
    return rows, dict(stop_slippage_ticks=2), dict(BASE, reward=59, sslip=2, exit_idx=2, exit_px=19988,
                                                   reason="stop", mfe=10, mae=12)


def sc_ambiguous_stop_first():
    rows = [B0, B1, (20008, 20060, 19985, 20000), B2]
    return rows, {}, dict(BASE, exit_idx=2, exit_px=19990, reason="stop", amb=True, mfe=10, mae=10)


def sc_ambiguous_target_first():
    rows = [B0, B1, (20008, 20060, 19985, 20000), B2]
    return rows, dict(same_bar_policy="target_first"), dict(BASE, exit_idx=2, exit_px=20053, reason="target",
                                                            amb=True, mfe=53, mae=5)


TIME_ROWS = [B0, B1, (20008, 20012, 20002, 20010), (20011, 20015, 20005, 20012), (20012, 20014, 20006, 20007),
             (20007, 20009, 20001, 20003)]


def sc_time_exit():
    # fill 1, max_hold 2 -> bar 3 (3-1 >= 2) is scheduled and, with no delay, exits at its open 20011
    return TIME_ROWS, dict(max_hold_bars=2), dict(BASE, exit_idx=3, exit_px=20011, reason="time", mfe=12, mae=5)


def sc_time_exit_slippage():
    return TIME_ROWS, dict(max_hold_bars=2, exit_slippage_ticks=1), dict(BASE, exit_idx=3, exit_px=20010,
                                                                       reason="time", mfe=12, mae=5)


def sc_time_exit_delayed():
    # exit_delay 1: scheduled on bar 3, executed at the open of bar 4 (20012); bar 3 closes open
    return TIME_ROWS, dict(max_hold_bars=2, exit_delay_bars=1), dict(BASE, exit_idx=4, exit_px=20012,
                                                                    reason="time", mfe=15, mae=5)


def sc_stop_while_exit_pending():
    # bracket stays live on the bar before the delayed exit: bar 3 trades the stop
    rows = TIME_ROWS[:3] + [(20011, 20015, 19990, 19995)] + TIME_ROWS[4:]
    return rows, dict(max_hold_bars=2, exit_delay_bars=1), dict(BASE, exit_idx=3, exit_px=19990, reason="stop",
                                                                mfe=12, mae=10)


def sc_session_flat():
    return TIME_ROWS, dict(force_flat=[False, False, False, True, True, True]), dict(
        BASE, exit_idx=3, exit_px=20011, reason="session_flat", mfe=12, mae=5)


def sc_session_flat_delayed():
    return TIME_ROWS, dict(force_flat=[False, False, True, True, True, True], exit_delay_bars=2), dict(
        BASE, exit_idx=4, exit_px=20012, reason="session_flat", mfe=15, mae=5)


def sc_data_end():
    rows = TIME_ROWS[:4]
    return rows, {}, dict(BASE, exit_idx=3, exit_px=20012, reason="data_end", mfe=15, mae=5)


def sc_delay_slippage_qty():
    # entry delay 2 -> fill bar 3, entry slippage 1 -> entry 20005, risk 15, qty 3
    # net risk/contract 15*125+700 = 2575c; r*125-700 >= 7725 -> r = 68 (67 gives 7675); target 20073
    rows = [B0, (20000, 20004, 19996, 20002), (20002, 20006, 19998, 20004), (20004, 20008, 20000, 20006),
            (20006, 20075, 20003, 20070), (20070, 20071, 20060, 20065)]
    return rows, dict(entry_delay_bars=2, entry_slippage_ticks=1), dict(
        fill=3, stop=19990, entry=20005, reward=68, qty=3, exit_idx=4, exit_px=20073, reason="target",
        mfe=70, mae=5)


def sc_hint_extends_target():
    rows = [B0, B1, B2, (20028, 20060, 20020, 20058), (20058, 20071, 20050, 20066), (20066, 20068, 20060, 20061)]
    return rows, {}, dict(BASE, reward=70, hint=20070, cap=80, exit_idx=4, exit_px=20070, reason="target",
                          mfe=71, mae=5)


def sc_hint_closer_is_ignored():
    rows = [B0, B1, B2, (20028, 20054, 20020, 20050), (20050, 20060, 20040, 20045)]
    return rows, {}, dict(BASE, hint=20030, exit_idx=3, exit_px=20053, reason="target", mfe=54, mae=5)


SCENARIOS = [sc_target, sc_touch_then_stop, sc_stop_on_fill_bar, sc_stop_gap, sc_stop_gap_slippage,
             sc_stop_slippage, sc_ambiguous_stop_first, sc_ambiguous_target_first, sc_time_exit,
             sc_time_exit_slippage, sc_time_exit_delayed, sc_stop_while_exit_pending, sc_session_flat,
             sc_session_flat_delayed, sc_data_end, sc_delay_slippage_qty, sc_hint_extends_target,
             sc_hint_closer_is_ignored]


def build(sc, side):
    rows, rule_kw, rec_kw = sc()
    return make_record(side, rows, **rec_kw), mk_raw(side_rows(side, rows)), rules(**rule_kw)


def codes(msgs):
    return {m.split(":")[0].split("[")[0] for m in msgs}


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("sc", SCENARIOS, ids=lambda f: f.__name__)
def test_honest_hand_built_record_passes(sc, side):
    rec, raw, rl = build(sc, side)
    assert audit_trade(rec, raw, rl) == []


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("sc", SCENARIOS, ids=lambda f: f.__name__)
def test_replay_signal_matches_hand_outcome(sc, side):
    rec, raw, rl = build(sc, side)
    out = replay_signal(rec, rec["qty"], raw, rl)
    assert out["status"] == "trade"
    for key in ("fill_idx", "entry", "target", "exit_idx", "exit", "exit_reason", "ambiguous_same_bar",
                "gross_pnl_cents", "cost_cents", "net_pnl_cents", "marks_cents", "risk_ticks", "reward_ticks"):
        assert out[key] == rec[key], key


def test_hand_arithmetic_spot_checks():
    """Literal numbers, so the fixtures cannot silently drift with the helper."""
    rec, raw, rl = build(sc_target, 1)
    assert (rec["net_risk_cents"], rec["net_reward_cents"], rec["net_pnl_cents"]) == (1950, 5925, 5925)
    assert rec["marks_cents"] == [8 * 125 - 700, 28 * 125 - 700]
    rec, raw, rl = build(sc_delay_slippage_qty, -1)
    assert rec["entry"] == (2 * PIVOT - 20005) * 0.25 and rec["gross_pnl_cents"] == 68 * 125 * 3
    assert rec["cost_cents"] == 2100 and rec["marks_cents"] == [(1 * 125 - 700) * 3]
    assert audit_trade(rec, raw, rl) == []


# ---------------------------------------------------------------------------------------------
# mutation tests: the auditor must catch every corruption
# ---------------------------------------------------------------------------------------------
def repriced_exit(rec, side, new_exit_long, **over):
    """Change the exit and keep ALL arithmetic internally consistent (a 'clever' corruption)."""
    r = copy.deepcopy(rec)
    entry_long = refl(side, r["entry_ticks"])
    pnl = new_exit_long - entry_long
    r["exit_ticks"] = refl(side, new_exit_long)
    r["exit"] = r["exit_ticks"] * 0.25
    r["pnl_ticks"] = pnl
    r["gross_pnl_cents"] = pnl * TV * r["qty"]
    r["net_pnl_cents"] = r["gross_pnl_cents"] - r["cost_cents"]
    r.update(over)
    return r


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("sc", [sc_target, sc_touch_then_stop, sc_stop_gap, sc_time_exit, sc_data_end,
                                sc_session_flat], ids=lambda f: f.__name__)
@pytest.mark.parametrize("delta", [1, -1])
def test_mutation_exit_price_off_by_one_tick(sc, side, delta):
    rec, raw, rl = build(sc, side)
    bad = repriced_exit(rec, side, refl(side, rec["exit_ticks"]) + delta)
    msgs = audit_trade(bad, raw, rl)
    assert "EXIT_PRICE" in codes(msgs), msgs


@pytest.mark.parametrize("side", [1, -1])
def test_mutation_wrong_exit_reason(side):
    rec, raw, rl = build(sc_stop_gap, side)
    bad = dict(rec, exit_reason="stop")
    assert "EXIT_REASON" in codes(audit_trade(bad, raw, rl))
    rec, raw, rl = build(sc_time_exit, side)
    assert "EXIT_REASON" in codes(audit_trade(dict(rec, exit_reason="session_flat"), raw, rl))
    assert "EXIT_REASON" in codes(audit_trade(dict(rec, exit_reason="banana"), raw, rl))


@pytest.mark.parametrize("side", [1, -1])
def test_mutation_target_claimed_on_mere_touch(side):
    rows, rule_kw, kw = sc_touch_then_stop()
    # the cheat: bar 3 only TOUCHES 20053 but the record books a full target win there
    cheat = make_record(side, rows, **dict(kw, exit_idx=3, exit_px=20053, reason="target", mfe=53, mae=5))
    msgs = audit_trade(cheat, mk_raw(side_rows(side, rows)), rules(**rule_kw))
    assert {"EXIT_BAR", "EXIT_REASON", "EXIT_PRICE"} <= codes(msgs), msgs
    # with a zero trade-through requirement the very same record is legitimate
    assert audit_trade(cheat, mk_raw(side_rows(side, rows)), rules(target_fill_through_ticks=0)) == []


@pytest.mark.parametrize("side", [1, -1])
def test_mutation_fill_at_decision_bar_close(side):
    # decision bar closes at 19999, next bar opens 20003: filling at the close steals 4 ticks
    rows = [(20000, 20002, 19998, 19999), (20003, 20010, 19996, 20008), B2, (20028, 20055, 20020, 20050)]
    cheat = make_record(side, rows, fill=0, stop=19990, entry=19999, reward=50, exit_idx=3, exit_px=20049,
                        reason="target", mfe=56, mae=3)
    msgs = audit_trade(cheat, mk_raw(side_rows(side, rows)), rules())
    assert {"FILL_BAR", "FILL_PRICE"} <= codes(msgs), msgs
    # same bar index but the close price: still caught on price
    cheat2 = make_record(side, rows, fill=1, stop=19990, entry=19999, reward=50, exit_idx=3, exit_px=20049,
                         reason="target", mfe=56, mae=3)
    assert "FILL_PRICE" in codes(audit_trade(cheat2, mk_raw(side_rows(side, rows)), rules()))


@pytest.mark.parametrize("side", [1, -1])
def test_mutation_cost_omitted(side):
    rec, raw, rl = build(sc_target, side)
    bad = dict(rec, cost_cents=0, net_pnl_cents=rec["gross_pnl_cents"])
    assert "COST" in codes(audit_trade(bad, raw, rl))
    # cost charged once instead of per contract
    rec, raw, rl = build(sc_delay_slippage_qty, side)
    bad = dict(rec, cost_cents=700, net_pnl_cents=rec["gross_pnl_cents"] - 700)
    assert "COST" in codes(audit_trade(bad, raw, rl))


@pytest.mark.parametrize("qty", [1.5, 0, -1, True, 0.999, float("nan")])
def test_mutation_fractional_or_invalid_quantity(qty):
    rec, raw, rl = build(sc_target, 1)
    assert "QTY" in codes(audit_trade(dict(rec, qty=qty), raw, rl))


@pytest.mark.parametrize("side", [1, -1])
def test_mutation_stop_moved_after_decision(side):
    rows, rule_kw, kw = sc_touch_then_stop()
    rec = make_record(side, rows, **kw)
    # widen the plan stop by 2 ticks after the fact so the 19989 low no longer stops the trade
    bad = dict(rec, stop_ticks=refl(side, 19988), stop=refl(side, 19988) * 0.25)
    assert "STOP_MOVED" in codes(audit_trade(bad, mk_raw(side_rows(side, rows)), rules(**rule_kw)))


@pytest.mark.parametrize("side", [1, -1])
def test_mutation_lookahead_stop_raises_warning(side):
    # the stop sits exactly on the low of a FUTURE bar (19987), a price never traded before the decision
    rows = [B0, B1, (20008, 20012, 19987, 20010), (20010, 20070, 20005, 20066), B2]
    # hand bracket: risk 13 -> net risk 2325c -> r*125-700 >= 6975 -> r = 62
    peek = make_record(side, rows, fill=1, stop=19987, entry=20000, reward=62, exit_idx=2, exit_px=19987,
                       reason="stop", mfe=12, mae=13)
    raw, rl = mk_raw(side_rows(side, rows)), rules()
    assert audit_trade(peek, raw, rl) == []                       # arithmetic is fine ...
    warns = audit_trade_warnings(peek, raw, rl)                   # ... but the stop is suspicious
    assert warns and warns[0].startswith("LOOKAHEAD_SUSPECT")
    assert any(m.startswith("WARNING: LOOKAHEAD_SUSPECT") for m in audit_trade(peek, raw, dict(rl, include_warnings=True)))
    # a stop at a price that DID trade before the decision is not flagged
    ok, raw2, rl2 = build(sc_target, side)
    ok_rows = side_rows(side, [(20000, 20002, 19989, 20000)] + sc_target()[0][1:])
    assert audit_trade_warnings(ok, mk_raw(ok_rows), rl2) == []


def test_mutation_bracket_and_rr():
    rec, raw, rl = build(sc_target, 1)
    # a target one tick closer than the 3:1 net rule allows (record made self-consistent)
    rows = sc_target()[0]
    bad = make_record(1, rows, **dict(BASE, reward=52, exit_idx=3, exit_px=20052, reason="target", mfe=54, mae=5))
    got = codes(audit_trade(bad, raw, rl))
    assert {"TARGET", "REWARD", "RR_BELOW_MIN"} <= got, got
    assert "RR" in codes(audit_trade(dict(rec, planned_rr=3.5), raw, rl))
    assert "RISK" in codes(audit_trade(dict(rec, net_risk_cents=1250), raw, rl))


def test_mutation_marks_mfe_mae_ambiguity_and_types():
    rec, raw, rl = build(sc_target, 1)
    assert "MARKS" in codes(audit_trade(dict(rec, marks_cents=[300]), raw, rl))
    assert "MARKS" in codes(audit_trade(dict(rec, marks_cents=[300, 2801]), raw, rl))
    assert "MARKS" in codes(audit_trade(dict(rec, marks_cents=[1000, 3500]), raw, rl))     # cost left out
    assert "MFE" in codes(audit_trade(dict(rec, mfe_ticks=55), raw, rl))
    assert "MFE_LOW" in codes(audit_trade(dict(rec, mfe_ticks=52), raw, rl))
    assert "MAE" in codes(audit_trade(dict(rec, mae_ticks=6), raw, rl))
    assert "MAE_LOW" in codes(audit_trade(dict(rec, mae_ticks=4), raw, rl))
    stop_rec, raw2, rl2 = build(sc_stop_gap_slippage, -1)
    assert "MAE_BELOW_REALISED_LOSS" in codes(audit_trade(dict(stop_rec, mae_ticks=16), raw2, rl2))   # loss is 17
    amb, raw3, rl3 = build(sc_ambiguous_stop_first, 1)
    assert "AMBIGUOUS" in codes(audit_trade(dict(amb, ambiguous_same_bar=False), raw3, rl3))
    assert "AMBIGUOUS" in codes(audit_trade(dict(rec, ambiguous_same_bar=True), raw, rl))
    assert "TYPE" in codes(audit_trade(dict(rec, net_pnl_cents=5925.5), raw, rl))
    assert "PRICE_REPR" in codes(audit_trade(dict(rec, exit_ticks=rec["exit_ticks"] + 1), raw, rl))
    assert "BARS_HELD" in codes(audit_trade(dict(rec, bars_held=1), raw, rl))
    assert "EXIT_TS" in codes(audit_trade(dict(rec, exit_ts=rec["exit_ts"] + 60), raw, rl))
    assert "FILL_TS" in codes(audit_trade(dict(rec, entry_ts=rec["entry_ts"] - 60), raw, rl))
    assert "RECORD" in codes(audit_trade({k: v for k, v in rec.items() if k != "qty"}, raw, rl))
    assert "SIDE" in codes(audit_trade(dict(rec, plan_side=-1), raw, rl))


@pytest.mark.parametrize("side", [1, -1])
def test_trade_that_should_have_been_rejected_is_flagged(side):
    # (a) stale: 5-minute hole between the decision bar and the fill bar
    rows, _, kw = sc_target()
    ts = [T0, T0 + 360, T0 + 420, T0 + 480, T0 + 540]
    rec = make_record(side, rows, ts=ts, **kw)
    assert "SHOULD_BE_REJECTED" in codes(audit_trade(rec, mk_raw(side_rows(side, rows), ts), rules()))
    # (b) entry delay 1 and the stop traded on the skipped bar
    rows = [B0, (20000, 20001, 19990, 19996), (19996, 20010, 19995, 20008), (20008, 20080, 20005, 20070)]
    rec = make_record(side, rows, fill=2, stop=19990, entry=19996, reward=41, exit_idx=3, exit_px=20037,
                      reason="target", mfe=84, mae=1)
    msgs = audit_trade(rec, mk_raw(side_rows(side, rows)), rules(entry_delay_bars=1, min_risk_ticks=6))
    assert any(m.startswith("SHOULD_BE_REJECTED[invalidated_before_entry]") for m in msgs), msgs
    # (c) reward beyond the signal's achievability cap
    rec, raw, rl = build(sc_target, side)
    msgs = audit_trade(dict(rec, max_reward_ticks=40), raw, rl)
    assert any(m.startswith("SHOULD_BE_REJECTED[rr_unreachable]") for m in msgs), msgs
    # (d) risk outside the configured band, (e) entry delay beyond expiry
    assert any(m.startswith("SHOULD_BE_REJECTED[risk_too_small]") for m in audit_trade(rec, raw, rules(min_risk_ticks=11)))
    assert any(m.startswith("SHOULD_BE_REJECTED[risk_too_large]") for m in audit_trade(rec, raw, rules(max_risk_ticks=9)))
    assert any(m.startswith("SHOULD_BE_REJECTED[expired]") for m in audit_trade(dict(rec, expiry_bars=-1), raw, rl))


# ---------------------------------------------------------------------------------------------
# portfolio level
# ---------------------------------------------------------------------------------------------
def two_trade_book(side=1):
    """Two honest consecutive trades on one hand-made series: a target win, then a stop loss."""
    rows = [B0, B1, B2, (20028, 20054, 20020, 20050),            # trade A: d=0, fill 1, target on bar 3
            (20050, 20052, 20046, 20050),                        # bar 4 = decision bar of trade B
            (20050, 20055, 20039, 20041),                        # bar 5: fill 20050, stop 20040 hit
            (20041, 20045, 20035, 20040)]
    a = make_record(side, rows, **dict(BASE, exit_idx=3, exit_px=20053, reason="target", mfe=54, mae=5))
    b = make_record(side, rows, d=4, fill=5, stop=20040, entry=20050, reward=53, exit_idx=5, exit_px=20040,
                    reason="stop", mfe=5, mae=10)
    return mk_bars(side_rows(side, rows)), a, b


@pytest.mark.parametrize("side", [1, -1])
def test_audit_backtest_clean_book(side):
    bars, a, b = two_trade_book(side)
    res = audit_backtest([to_trade(a), to_trade(b)], bars, ExecConfig(), MES)
    assert res["checked"] == 2 and res["failed"] == 0 and res["discrepancies"] == [] and res["ok"]
    assert trade_to_record(to_trade(a), MES) == {k: a[k] for k in trade_to_record(to_trade(a), MES)}


def test_trade_to_record_is_plain():
    bars, a, _ = two_trade_book()
    rec = trade_to_record(to_trade(a), MES)
    for k, v in rec.items():
        vals = v if isinstance(v, list) else [v]
        assert all(x is None or type(x) in (int, float, str, bool) for x in vals), (k, v)
    assert rec["entry"] == 5000.0 and rec["entry_ticks"] == 20000 and rec["signal_stop"] == 4997.5
    assert rec["decision_idx"] == 0 and rec["expiry_bars"] == 3 and rec["max_reward_ticks"] is None


def test_portfolio_overlap_order_and_hidden_loser():
    bars, a, b = two_trade_book()
    cfg = ExecConfig()
    # out of chronological order
    res = audit_backtest([to_trade(b), to_trade(a)], bars, cfg, MES)
    assert any("ORDER" in m for m in res["discrepancies"]) and not res["ok"]
    # a second position opened while the first is still open (decision on bar 1, fill on bar 2)
    rows = [(int(o), int(h), int(l), int(c)) for o, h, l, c in zip(bars.o, bars.h, bars.l, bars.c)]
    c = make_record(1, rows, d=1, fill=2, stop=19998, entry=20008, reward=53, exit_idx=4, exit_px=20061,
                    reason="target", mfe=53, mae=3)
    res = audit_backtest([to_trade(a), to_trade(c), to_trade(b)], bars, cfg, MES)
    assert any("OVERLAP" in m for m in res["discrepancies"]) and res["portfolio_failed"] >= 1
    # re-entry on the very bar the previous trade exited is also an overlap
    e = make_record(1, rows, d=2, fill=3, stop=20018, entry=20028, reward=53, exit_idx=6, exit_px=20040,
                    reason="data_end", mfe=26, mae=0)
    res = audit_backtest([to_trade(a), to_trade(e)], bars, cfg, MES)
    assert any("OVERLAP" in m for m in res["discrepancies"])
    # hidden losing trade: the loser is dropped from the book although its signal was issued
    sigs = [to_trade(a).signal, to_trade(b).signal]
    res = audit_backtest([to_trade(a)], bars, cfg, MES, signals=sigs, rejections=[])
    assert any("COMPLETENESS" in m for m in res["discrepancies"]) and not res["ok"]
    res = audit_backtest([to_trade(a), to_trade(b)], bars, cfg, MES, signals=sigs, rejections=[])
    assert res["ok"], res["discrepancies"]
    # a fabricated trade with no signal behind it
    res = audit_backtest([to_trade(a), to_trade(b)], bars, cfg, MES, signals=sigs[:1], rejections=[])
    assert any("COMPLETENESS" in m for m in res["discrepancies"])


def test_portfolio_cost_totals_and_fractional_qty_through_trade_objects():
    bars, a, b = two_trade_book()
    cheap = dict(b, cost_cents=0, net_pnl_cents=b["gross_pnl_cents"])
    res = audit_backtest([to_trade(a), to_trade(cheap)], bars, ExecConfig(), MES)
    assert res["failed"] == 1 and any("COST_TOTAL" in m for m in res["discrepancies"])
    frac = dict(a, qty=1.5)
    res = audit_backtest([to_trade(frac), to_trade(b)], bars, ExecConfig(), MES)
    assert res["failed"] == 1 and any("QTY" in m for m in res["discrepancies"])


def test_audit_backtest_force_flat_and_length_check():
    side = 1
    rows, rule_kw, kw = sc_session_flat()
    rec = make_record(side, rows, **kw)
    ff = np.array(rule_kw["force_flat"])
    res = audit_backtest([to_trade(rec)], mk_bars(rows), ExecConfig(), MES, force_flat=ff)
    assert res["ok"], res["discrepancies"]
    # without the flags the same record is wrong (the position should have stayed open)
    assert not audit_backtest([to_trade(rec)], mk_bars(rows), ExecConfig(), MES)["ok"]
    with pytest.raises(ValueError):
        audit_backtest([to_trade(rec)], mk_bars(rows), ExecConfig(), MES, force_flat=ff[:-1])


# ---------------------------------------------------------------------------------------------
# rejections
# ---------------------------------------------------------------------------------------------
def _sig(d=0, side=1, stop=19990, **kw):
    return Signal(decision_idx=d, side=side, strategy="hand", stop_ticks=stop, **kw)


CLEAN = [B0, B1, B2, (20028, 20040, 20020, 20030)]


@pytest.mark.parametrize("side", [1, -1])
def test_rejections_justified_and_unjustified(side):
    def S(d=0, stop=19990, **kw):
        return _sig(d, side, refl(side, stop), **kw)

    clean = mk_bars(side_rows(side, CLEAN))
    cases = [
        ("no_data", clean, ExecConfig(), S(d=3)),
        ("expired", clean, ExecConfig(entry_delay_bars=2), S(expiry_bars=1)),
        ("stale_gap", mk_bars(side_rows(side, CLEAN), [T0, T0 + 600, T0 + 660, T0 + 720]), ExecConfig(), S()),
        ("invalidated_before_entry", mk_bars(side_rows(side, [B0, (20000, 20001, 19989, 19996), B2, B2])),
         ExecConfig(entry_delay_bars=1), S()),
        ("stop_not_protective", clean, ExecConfig(), S(stop=20000)),
        ("risk_too_small", clean, ExecConfig(), S(stop=19995)),
        ("risk_too_large", clean, ExecConfig(), S(stop=19900)),
        ("rr_unreachable", clean, ExecConfig(), S(max_reward_ticks=52)),
    ]
    for reason, bars, cfg, sig in cases:
        res = audit_rejections([Rejection(sig, reason)], bars, cfg, MES)
        assert res["checked"] == 1 and res["failed"] == 0, (reason, res)
        # the same reason against a perfectly tradable signal is NOT justified
        res = audit_rejections([Rejection(S(), reason)], clean, ExecConfig(), MES)
        assert res["failed"] == 1 and "UNJUSTIFIED" in res["discrepancies"][0], (reason, res)
    # boundary: a cap of exactly the required reward is reachable
    res = audit_rejections([Rejection(S(max_reward_ticks=53), "rr_unreachable")], clean, ExecConfig(), MES)
    assert res["failed"] == 1
    # boundary: a gap of exactly max_entry_gap_seconds is tolerated
    edge = mk_bars(side_rows(side, CLEAN), [T0, T0 + 90, T0 + 150, T0 + 210])
    assert audit_rejections([Rejection(S(), "stale_gap")], edge, ExecConfig(), MES)["failed"] == 1
    # codes that depend on state outside the bars are reported as unverified, not as failures
    res = audit_rejections([Rejection(S(), "risk_gate_refused")], clean, ExecConfig(), MES)
    assert res["unverified"] == 1 and res["failed"] == 0 and res["checked"] == 0


def test_replay_signal_reports_rejection():
    raw = mk_raw(CLEAN)
    sig = {"decision_idx": 0, "side": 1, "signal_stop": 19995 * 0.25, "target_hint": None,
           "max_reward_ticks": None, "expiry_bars": 3}
    out = replay_signal(sig, 1, raw, rules())
    assert out["status"] == "rejected" and out["reasons"] == ["risk_too_small"]


# ---------------------------------------------------------------------------------------------
# independence and conversions
# ---------------------------------------------------------------------------------------------
def test_auditor_does_not_import_simulator_or_bracket():
    src = pathlib.Path(__file__).resolve().parents[1] / "mesone" / "audit"
    for f in src.glob("*.py"):
        text = f.read_text()
        for line in text.splitlines():
            if line.strip().startswith(("import ", "from ")):
                assert "simulator" not in line and "bracket" not in line, (f.name, line)
    code = ("import sys, mesone.audit; "
            "bad=[m for m in sys.modules if m.endswith(('core.simulator','core.bracket'))]; "
            "sys.exit(1 if bad else 0)")
    assert subprocess.run([sys.executable, "-c", code], cwd=src.parents[1]).returncode == 0


def test_bars_to_raw_and_rules_roundtrip():
    bars = mk_bars(CLEAN)
    raw = bars_to_raw(bars, MES)
    assert raw["open"].dtype == np.float64 and raw["open"][0] == 5000.0 and raw["low"][1] == 19995 * 0.25
    assert list(raw["ts"]) == list(bars.ts)
    gold = get_instrument("MGC")                       # 0.1 tick: floats must still land on the grid
    gbars = Bars("MGC", bars.ts, bars.o + 3, bars.h + 3, bars.l + 3, bars.c + 3, bars.v)
    graw = bars_to_raw(gbars, gold)
    assert graw.exact("open")[0] * 10 == 20003
    rl = rules_from_config(ExecConfig(round_trip_cost_cents=450), MES, 60, force_flat=[0, 1, 0, 0])
    assert rl["round_trip_cost_cents"] == 450 and rl["tick_size"] == "0.25" and rl["force_flat"].dtype == bool
    with pytest.raises(KeyError):
        audit_trade({}, raw, {"tick_size": "0.25"})
