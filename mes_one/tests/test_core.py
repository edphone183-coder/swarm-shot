import numpy as np
import pytest

from mesone.core.bracket import min_reward_ticks, plan_bracket
from mesone.core.instruments import get_instrument, validate_qty
from mesone.core.simulator import run_backtest, simulate_trade
from mesone.core.synthetic import make_bars
from mesone.core.timeutil import trading_day
from mesone.core.types import Bars, ExecConfig, Rejection, Signal, Trade

MES = get_instrument("MES")
ES = get_instrument("ES")


def bars_from(rows, t0=1_700_000_040):
    a = np.array(rows, dtype=np.int64)
    ts = t0 + 60 * np.arange(len(a))
    return Bars("MES", ts, a[:, 0], a[:, 1], a[:, 2], a[:, 3], np.full(len(a), 100))


def test_contract_values():
    assert MES.tick_value_cents == 125 and float(MES.multiplier) == 5.0
    assert ES.tick_value_cents == 1250 and float(ES.multiplier) == 50.0
    assert MES.to_ticks(5000.25) == 20001 and MES.from_ticks(20001) == 5000.25
    assert MES.ticks_to_cents(4, 2) == 1000          # one point, two contracts = $10
    with pytest.raises(ValueError):
        MES.to_ticks(5000.1, strict=True)


@pytest.mark.parametrize("bad", [0, -1, 1.5, True, "1", float("nan")])
def test_fractional_or_invalid_qty_rejected(bad):
    with pytest.raises(ValueError):
        validate_qty(bad)


def test_bracket_three_to_one_net():
    cfg = ExecConfig(round_trip_cost_cents=700)
    plan, why = plan_bracket(MES, 1, 20000, 19980, cfg)          # 20 ticks = $25 risk
    assert plan is not None, why
    assert plan.net_risk_cents == 2500 + 700
    assert plan.planned_rr >= 3.0
    # one tick less reward must violate the rule
    assert (plan.reward_ticks - 1) * 125 - 700 < 3.0 * plan.net_risk_cents
    assert plan.reward_ticks == min_reward_ticks(MES, 20, cfg)
    # short mirror
    p2, _ = plan_bracket(MES, -1, 20000, 20020, cfg)
    assert p2.target_ticks == 20000 - plan.reward_ticks


def test_bracket_rejections():
    cfg = ExecConfig()
    assert plan_bracket(MES, 1, 20000, 20004, cfg)[1] == "stop_not_protective"
    assert plan_bracket(MES, 1, 20000, 19998, cfg)[1] == "risk_too_small"
    assert plan_bracket(MES, 1, 20000, 19000, cfg)[1] == "risk_too_large"
    assert plan_bracket(MES, 1, 20000, 19980, cfg, max_reward_ticks=40)[1] == "rr_unreachable"
    assert plan_bracket(MES, 2, 20000, 19980, cfg)[1] == "invalid_side"
    assert plan_bracket(MES, 1, 20000, 19980, cfg, qty=0)[1] == "invalid_quantity"


def _sig(side=1, stop=19980, d=0, **kw):
    return Signal(decision_idx=d, side=side, strategy="t", stop_ticks=stop, **kw)


def test_long_target_requires_trade_through():
    cfg = ExecConfig()
    R = min_reward_ticks(MES, 20, cfg)
    tgt = 20000 + R
    rows = [(20000, 20001, 19999, 20000),            # decision bar
            (20000, 20010, 19995, 20005),            # fill at open 20000
            (20005, tgt, 20000, tgt - 2),            # touches target exactly: NOT filled
            (tgt - 2, tgt + 1, tgt - 5, tgt)]        # trades through by 1 tick: filled
    t = simulate_trade(bars_from(rows), _sig(), cfg, MES)
    assert isinstance(t, Trade) and t.exit_reason == "target" and t.exit_idx == 3
    assert t.net_pnl_cents == R * 125 - 700 and t.win
    assert t.realised_r >= 3.0


def test_short_stop_and_accounting():
    cfg = ExecConfig(stop_slippage_ticks=1)
    rows = [(20000, 20001, 19999, 20000), (20000, 20005, 19990, 19995), (19995, 20021, 19990, 20010)]
    t = simulate_trade(bars_from(rows), _sig(side=-1, stop=20020), cfg, MES)
    assert t.exit_reason == "stop" and t.exit_ticks == 20021
    assert t.pnl_ticks == -21 and t.net_pnl_cents == -21 * 125 - 700 and not t.win


def test_gap_through_stop_fills_at_open():
    cfg = ExecConfig()
    rows = [(20000, 20001, 19999, 20000), (20000, 20004, 19996, 20000), (19960, 19965, 19950, 19955)]
    t = simulate_trade(bars_from(rows), _sig(), cfg, MES)
    assert t.exit_reason == "stop_gap" and t.exit_ticks == 19960 and t.pnl_ticks == -40


def test_same_bar_ambiguity_is_conservative_and_flagged():
    cfg = ExecConfig()
    R = min_reward_ticks(MES, 20, cfg)
    rows = [(20000, 20001, 19999, 20000), (20000, 20000 + R + 5, 19970, 20010)]
    t = simulate_trade(bars_from(rows), _sig(), cfg, MES)
    assert t.ambiguous_same_bar and t.exit_reason == "stop"
    t2 = simulate_trade(bars_from(rows), _sig(), ExecConfig(same_bar_policy="target_first"), MES)
    assert t2.ambiguous_same_bar and t2.exit_reason == "target"


def test_delay_invalidation_and_pullback_tolerance():
    cfg = ExecConfig(entry_delay_bars=1)
    # pullback of 10 ticks during the delay (stop is 20 away): trade must still be taken
    rows = [(20000, 20001, 19999, 20000), (20000, 20002, 19990, 19992), (19992, 19999, 19990, 19995),
            (19995, 19999, 19990, 19995)]
    t = simulate_trade(bars_from(rows), _sig(), cfg, MES)
    assert isinstance(t, Trade) and t.fill_idx == 2 and t.plan.entry_ticks == 19992
    # stop level trades during the delay: structurally invalid, must be cancelled
    rows[1] = (20000, 20002, 19980, 19990)
    r = simulate_trade(bars_from(rows), _sig(), cfg, MES)
    assert isinstance(r, Rejection) and r.reason == "invalidated_before_entry"


def test_stale_gap_and_expiry():
    rows = [(20000, 20001, 19999, 20000), (20000, 20002, 19999, 20000), (20000, 20002, 19999, 20000)]
    b = bars_from(rows)
    b.ts[1:] += 600                                       # ten-minute hole after the decision bar
    assert simulate_trade(b, _sig(), ExecConfig(), MES).reason == "stale_gap"
    assert simulate_trade(bars_from(rows), _sig(expiry_bars=0), ExecConfig(entry_delay_bars=1), MES).reason == "expired"


def test_time_exit_and_force_flat_and_marks():
    rows = [(20000, 20001, 19999, 20000)] + [(20000, 20004, 19996, 20002)] * 6
    b = bars_from(rows)
    t = simulate_trade(b, _sig(), ExecConfig(max_hold_bars=3), MES)
    assert t.exit_reason == "time" and t.bars_held == 3 and len(t.marks_cents) == 3
    assert t.marks_cents[0] == 2 * 125 - 700
    ff = np.zeros(len(b), bool); ff[3] = True
    t2 = simulate_trade(b, _sig(), ExecConfig(exit_delay_bars=1), MES, force_flat=ff)
    assert t2.exit_reason == "session_flat" and t2.exit_idx == 4


def test_risk_gate_has_absolute_authority():
    rows = [(20000, 20001, 19999, 20000)] + [(20000, 20004, 19996, 20002)] * 4
    r = simulate_trade(bars_from(rows), _sig(), ExecConfig(), MES, sizer=lambda ts, risk: (0, "daily_loss_limit"))
    assert isinstance(r, Rejection) and r.reason == "risk_refused" and r.detail == "daily_loss_limit"


def test_backtest_single_position_and_conflicts():
    b = make_bars(days=2, seed=3, rth_only=True)
    sigs = [Signal(10, 1, "a", int(b.c[10]) - 20), Signal(10, -1, "b", int(b.c[10]) + 20),
            Signal(20, 1, "a", int(b.c[20]) - 20), Signal(21, 1, "a", int(b.c[21]) - 20)]
    res = run_backtest(b, sigs, ExecConfig(), MES)
    reasons = [r.reason for r in res.rejections]
    assert reasons.count("conflicting_signals") == 2
    assert len(res.trades) >= 1
    for a, c in zip(res.trades, res.trades[1:]):
        assert c.fill_idx > a.exit_idx                      # never two positions at once
    assert len(res.trades) + len(res.rejections) == len(sigs)   # nothing silently dropped


def test_bars_validation():
    with pytest.raises(ValueError):
        Bars("MES", np.array([0, 0]), *(np.array([1, 1]),) * 4, np.array([1, 1]))
    with pytest.raises(ValueError):
        Bars("MES", np.array([0, 60]), np.array([5, 5]), np.array([4, 5]), np.array([3, 5]), np.array([5, 5]), np.array([1, 1]))


def test_trading_day_rolls_at_1800_et_across_dst():
    import pandas as pd
    for date in ("2024-01-10", "2024-07-10"):          # winter and summer
        before = int(pd.Timestamp(f"{date} 17:59", tz="America/New_York").timestamp())
        after = int(pd.Timestamp(f"{date} 18:00", tz="America/New_York").timestamp())
        d = trading_day(np.array([before, after]))
        assert d[0] == int(date.replace("-", "")) and d[1] == d[0] + 1


def test_null_market_has_no_free_lunch():
    """On a driftless synthetic martingale a fixed bracket must lose roughly its costs.
    A clearly positive result here would mean the simulator leaks future information."""
    b = make_bars(days=30, seed=11, rth_only=True)
    rng = np.random.default_rng(5)                         # random sides are used ONLY to probe the simulator
    sigs = []
    for d in range(30, len(b) - 300, 45):
        side = 1 if rng.random() < 0.5 else -1
        sigs.append(Signal(d, side, "probe", int(b.c[d]) - side * 16))
    cfg0 = ExecConfig(round_trip_cost_cents=0, target_fill_through_ticks=0)
    res = run_backtest(b, sigs, cfg0, MES)
    r = np.array([t.pnl_ticks for t in res.trades], float)
    assert len(r) > 100
    assert abs(r.mean()) < 3 * r.std() / np.sqrt(len(r))   # indistinguishable from zero before costs
