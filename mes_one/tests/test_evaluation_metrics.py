"""Metrics tests. All trades here are SYNTHETIC (hand-computable engineering fixtures, not market results)."""
import json
import math

import numpy as np
import pytest

from mesone.core.instruments import get_instrument
from mesone.core.simulator import run_backtest
from mesone.core.synthetic import make_bars
from mesone.core.timeutil import trading_day
from mesone.core.types import ExecConfig, Signal
from mesone.evaluation.metrics import (PRELIMINARY_TEXT, compute_metrics, concentration_diagnostics, daily_pnl,
                                       incremental_concentration, official_120k_winrate)
from mesone.evaluation.synthetic_trades import et_ts, make_trade, make_trade_series

WIN, LOSS = 9675, -3200          # 20-tick risk at $7 costs: target = 83 ticks -> +$96.75; stop -> -$32.00
START = 1_000_000


def five_trades():
    """target, stop, stop, breakeven, small win -- on Mon..Fri 2024-03-04..08 at 10:00 ET."""
    d = ["2024-03-04", "2024-03-05", "2024-03-06", "2024-03-07", "2024-03-08"]
    return [
        make_trade(et_ts(d[0] + " 10:00"), "target", strategy="a"),
        make_trade(et_ts(d[1] + " 10:00"), "stop", strategy="a", side=-1),
        make_trade(et_ts(d[2] + " 11:00"), "stop", strategy="b"),
        make_trade(et_ts(d[3] + " 10:00"), 6, cost_cents=750, strategy="b"),       # 6 ticks = $7.50 = cost -> 0
        make_trade(et_ts(d[4] + " 14:00"), 8, strategy="b", side=-1),              # $10 - $7 = +$3
    ], [20240304, 20240305, 20240306, 20240307, 20240308]


def test_fixture_accounting_matches_core_bracket_rule():
    t, _ = five_trades()
    assert [x.net_pnl_cents for x in t] == [WIN, LOSS, LOSS, 0, 300]
    assert t[0].plan.planned_rr >= 3.0 and t[0].plan.net_risk_cents == 3200


def test_counts_winrate_and_breakeven_stays_in_denominator():
    t, days = five_trades()
    m = compute_metrics(t, START, "syn", "synthetic", days)
    assert m["counts"] == {"n": 5, "completed": 5, "wins": 2, "losses": 2, "breakevens": 1}
    assert m["win_rate"]["value"] == pytest.approx(0.4)          # 2 / 5, not 2 / 4
    assert m["win_rate"]["wilson95_lo"] < 0.4 < m["win_rate"]["wilson95_hi"]
    assert m["label"] == "syn" and m["category"] == "synthetic"
    assert m["unique_trades"] == 5 and m["duplicate_trades"] == 0 and m["unique_trading_days"] == 5


def test_pnl_expectancy_payoff_and_costs():
    t, days = five_trades()
    m = compute_metrics(t, START, "syn", "synthetic", days)
    assert m["pnl"]["net_cents"] == WIN + 2 * LOSS + 300 == 3575
    assert m["pnl"]["gross_profit_cents"] == 9975 and m["pnl"]["gross_loss_cents"] == -6400
    assert m["pnl"]["profit_factor"] == pytest.approx(9975 / 6400)
    assert m["pnl"]["total_costs_cents"] == 4 * 700 + 750
    assert m["pnl"]["before_costs_usd"] == pytest.approx((3575 + 3550) / 100)
    e = m["expectancy"]
    assert e["cents_per_trade"] == pytest.approx(715.0) and e["usd_per_trade"] == pytest.approx(7.15)
    assert e["avg_win_usd"] == pytest.approx(49.875) and e["avg_loss_usd"] == pytest.approx(-32.0)
    assert e["median_win_usd"] == pytest.approx(49.875) and e["median_loss_usd"] == pytest.approx(-32.0)
    rr = m["reward_risk"]
    assert rr["realised_payoff_ratio"] == pytest.approx(4987.5 / 3200)
    assert rr["planned_rr_mean"] >= 3.0 and rr["planned_rr_min"] >= 3.0
    assert rr["realised_payoff_ratio"] < rr["planned_rr_mean"]            # planned 3:1 is not realised payoff
    exp_r = np.mean([x.net_pnl_cents / x.plan.net_risk_cents for x in t])
    assert rr["mean_realised_r"] == pytest.approx(exp_r) == pytest.approx(e["r_per_trade"])
    assert rr["breakeven_win_rate_at_realised_payoff"] == pytest.approx(1 / (1 + 4987.5 / 3200))


def test_exit_breakdown_target_rate_and_capture():
    t, days = five_trades()
    m = compute_metrics(t, START, "syn", "synthetic", days)
    ex = m["exits"]
    assert ex["target_hit_rate"] == pytest.approx(0.2)
    assert ex["by_reason"]["target"]["n"] == 1 and ex["by_reason"]["stop"]["n"] == 2 and ex["by_reason"]["time"]["n"] == 2
    assert ex["by_reason"]["stop"]["share"] == pytest.approx(0.4)
    assert ex["by_reason"]["stop"]["net_usd"] == pytest.approx(-64.0)
    assert sum(v["n"] for v in ex["by_reason"].values()) == 5
    planned = sum(x.plan.net_reward_cents for x in t)
    assert ex["pct_planned_target_captured_all"] == pytest.approx(100 * 3575 / planned)
    assert ex["pct_planned_target_captured_winners"] == pytest.approx(100 * (1.0 + 300 / t[4].plan.net_reward_cents) / 2)
    assert m["by_exit_reason"] == ex["by_reason"]


def test_closed_drawdown_streaks_and_duration():
    t, days = five_trades()
    m = compute_metrics(t, START, "syn", "synthetic", days)
    dd = m["drawdown"]
    assert dd["closed"]["max_cents"] == 6400                       # two stops after the win
    assert dd["closed"]["max_pct"] == pytest.approx(100 * 6400 / (START + WIN))
    assert m["streaks"] == {"n": 5, "longest_win": 1, "longest_loss": 2}
    assert dd["duration"]["max_trading_days"] == 4 and dd["duration"]["current_trading_days"] == 4
    assert dd["duration"]["recovered_by_end"] is False
    assert m["end_equity_cents"] == START + 3575


def test_marked_drawdown_sees_unrealised_losses():
    # one trade that was $50 under water, then +$20, and closed +$3: closed DD 0, marked DD $50
    t = [make_trade(et_ts("2024-03-04 10:00"), 8, marks_cents=[-5000, 2000])]
    m = compute_metrics(t, START, "syn", "synthetic", [20240304])
    assert m["drawdown"]["closed"]["max_cents"] == 0
    assert m["drawdown"]["marked"]["max_cents"] == 5000
    assert m["drawdown"]["marked"]["n_marks"] == 2 and m["drawdown"]["marked"]["trades_with_incomplete_marks"] == 0
    # a second trade: peak is the unrealised high of trade 2, not only closed equity
    t.append(make_trade(et_ts("2024-03-05 10:00"), "stop", marks_cents=[8000, -1000]))
    m2 = compute_metrics(t, START, "syn", "synthetic", [20240304, 20240305])
    # path: 0, -5000, 2000, 300, 8300, -700, 300-3200=-2900 -> worst decline 8300 -> -2900 = 11200
    assert m2["drawdown"]["marked"]["max_cents"] == 11200
    assert m2["drawdown"]["closed"]["max_cents"] == 3200
    assert m2["drawdown"]["marked"]["max_cents"] >= m2["drawdown"]["closed"]["max_cents"]


def test_missing_marks_are_flagged_not_hidden():
    t = make_trade(et_ts("2024-03-04 10:00"), "stop", bars_held=5)
    object.__setattr__(t, "marks_cents", np.zeros(0, np.int64))       # marks lost: bars_held says 5
    m = compute_metrics([t], START, "syn", "synthetic", [20240304])
    assert m["drawdown"]["marked"]["trades_with_incomplete_marks"] == 1
    assert any("marked drawdown is understated" in n for n in m["notes"])


def test_daily_sharpe_sortino_include_zero_trade_days_and_name_annualisation():
    t, days = five_trades()
    days = days + [20240311, 20240312]                              # two zero-trade days
    m = compute_metrics(t, START, "syn", "synthetic", days)
    x = np.array([WIN, LOSS, LOSS, 0, 300, 0, 0], float)
    sr = x.mean() / x.std(ddof=1)
    d = m["daily"]
    assert d["n_days"] == 7 and d["n_days_with_trades"] == 5
    assert d["sharpe_daily"] == pytest.approx(sr)
    assert d["sharpe_annualised"] == pytest.approx(sr * math.sqrt(252))
    so = x.mean() / math.sqrt(np.mean(np.minimum(x, 0) ** 2))
    assert d["sortino_daily"] == pytest.approx(so) and d["sortino_annualised"] == pytest.approx(so * math.sqrt(252))
    assert "252" in d["annualisation"]
    assert d["var95_usd"] is None and d["es95_usd"] is None and "< 60" in d["var_es_reason"]
    # leaving zero-trade days out changes the ratio, and the output says so
    m2 = compute_metrics(t, START, "syn", "synthetic")
    assert m2["daily"]["n_days"] == 5 and "UNKNOWN" in m2["daily"]["trading_days_source"]
    assert m2["daily"]["sharpe_daily"] != pytest.approx(sr)


def test_var_and_expected_shortfall_need_sixty_days():
    trades, days = make_trade_series(64, [["stop"], ["target"], ["stop"], [8]])
    m = compute_metrics(trades, START, "syn", "synthetic", days)
    x = daily_pnl(trades, days).to_numpy().astype(float)
    q = np.quantile(x, 0.05)
    assert m["daily"]["var95_usd"] == pytest.approx(-q / 100)
    assert m["daily"]["es95_usd"] == pytest.approx(-x[x <= q].mean() / 100)
    assert m["daily"]["es95_usd"] >= m["daily"]["var95_usd"]


def test_groupings_direction_strategy_weekday_hour():
    t, days = five_trades()
    m = compute_metrics(t, START, "syn", "synthetic", days)
    assert m["by_direction"]["long"]["n"] == 3 and m["by_direction"]["short"]["n"] == 2
    assert m["by_direction"]["short"]["net_usd"] == pytest.approx((LOSS + 300) / 100)
    assert m["by_strategy"]["a"]["n"] == 2 and m["by_strategy"]["b"]["wins"] == 1
    assert list(m["by_weekday"]) == ["Mon", "Tue", "Wed", "Thu", "Fri"]
    assert m["by_weekday"]["Mon"]["win_rate"] == 1.0
    assert m["by_et_hour"]["10"]["n"] == 3 and m["by_et_hour"]["11"]["n"] == 1 and m["by_et_hour"]["14"]["n"] == 1
    for block in ("by_direction", "by_strategy", "by_weekday", "by_et_hour"):
        assert sum(v["n"] for v in m[block].values()) == 5
        assert sum(v["net_usd"] for v in m[block].values()) == pytest.approx(35.75)


def test_excursions_ambiguity_and_holding():
    a = make_trade(et_ts("2024-03-04 10:00"), "target", mfe_ticks=83, mae_ticks=10, bars_held=4)
    b = make_trade(et_ts("2024-03-05 10:00"), "stop", mfe_ticks=40, mae_ticks=20, ambiguous=True, bars_held=8)
    m = compute_metrics([a, b], START, "syn", "synthetic", [20240304, 20240305])
    assert m["excursions"]["mfe_r"]["mean"] == pytest.approx((83 / 20 + 40 / 20) / 2)
    assert m["excursions"]["mae_r"]["max"] == pytest.approx(1.0)
    assert m["excursions"]["mfe_r_losers"]["mean"] == pytest.approx(2.0)       # the loser was +2R before failing
    assert m["excursions"]["mae_r_winners"]["mean"] == pytest.approx(0.5)
    assert m["ambiguity"]["ambiguous_same_bar_count"] == 1
    assert m["ambiguity"]["net_usd_on_ambiguous"] == pytest.approx(-32.0)
    assert m["ambiguity"]["net_usd_excluding_ambiguous"] == pytest.approx(96.75)
    assert m["holding"]["avg_bars_held"] == pytest.approx(6.0)


def test_empty_input_gives_nulls_not_zeros_or_nan():
    m = compute_metrics([], START, "empty", "synthetic", [20240304])
    json.dumps(m, allow_nan=False)
    assert m["counts"]["completed"] == 0 and m["preliminary"] is True
    assert m["win_rate"]["value"] is None and m["pnl"]["profit_factor"] is None
    assert m["expectancy"]["usd_per_trade"] is None and m["reward_risk"]["realised_payoff_ratio"] is None
    assert m["daily"]["sharpe_daily"] is None and m["streaks"]["longest_win"] is None
    assert m["drawdown"]["closed"]["max_cents"] == 0


def test_undefined_ratios_are_null_when_no_losses():
    m = compute_metrics([make_trade(et_ts("2024-03-04 10:00"), "target")], START, "one", "synthetic", [20240304])
    assert m["pnl"]["profit_factor"] is None and m["reward_risk"]["realised_payoff_ratio"] is None
    assert m["daily"]["sharpe_daily"] is None               # one day: no standard deviation


def test_preliminary_banner_and_official_winrate():
    t, days = five_trades()
    m = compute_metrics(t, START, "syn", "synthetic", days)
    assert m["preliminary"] is True and m["preliminary_text"] == PRELIMINARY_TEXT
    assert PRELIMINARY_TEXT == "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE"
    o = official_120k_winrate(2, 5)
    assert o == m["official_120k"]
    assert o["official_winrate"] == pytest.approx(2 / 120000) and o["observed_winrate"] == pytest.approx(0.4)
    assert o["preliminary"] is True and o["banner"] == PRELIMINARY_TEXT and o["remaining_trades"] == 119995
    done = official_120k_winrate(70000, 120000)
    assert done["preliminary"] is False and done["banner"] is None
    assert done["official_winrate"] == pytest.approx(70000 / 120000)
    assert official_120k_winrate(0, 0)["observed_winrate"] is None
    for bad in ((6, 5), (-1, 5), (True, 5)):
        with pytest.raises(ValueError):
            official_120k_winrate(*bad)


def test_daily_pnl_uses_exit_trading_day_with_1800_et_roll():
    a = make_trade(et_ts("2024-03-04 17:30"), "target", bars_held=5)       # closes 17:35 Monday -> 20240304
    b = make_trade(et_ts("2024-03-04 18:30"), "stop", bars_held=5)         # evening session -> Tuesday 20240305
    s = daily_pnl([a, b])
    assert s.to_dict() == {20240304: WIN, 20240305: LOSS}
    full = daily_pnl([a, b], [20240301, 20240304, 20240305, 20240306])
    assert full.tolist() == [0, WIN, LOSS, 0] and str(full.dtype) == "int64"
    with pytest.raises(ValueError):
        daily_pnl([a, b], [20240304])                       # a trade's day missing: never silently dropped
    with pytest.raises(ValueError):
        daily_pnl([a], [20240304, 20240304])


def test_concentration_diagnostics_by_hand():
    # daily nets: +96.75, +96.75, -32, -32, +3, +96.75  (6 days, two ISO weeks)
    trades, days = make_trade_series(6, [["target"], ["target"], ["stop"], ["stop"], [8], ["target"]])
    c = concentration_diagnostics(trades, days + [20240312])
    total = 3 * WIN + 2 * LOSS + 300
    assert c["net_cents"] == total and c["n_days_with_trades"] == 6 and c["n_trading_days"] == 7
    assert c["net_excl_best_1_day_usd"] == pytest.approx((total - WIN) / 100)
    assert c["net_excl_best_3_days_usd"] == pytest.approx((total - 3 * WIN) / 100)
    assert c["net_excl_best_3_days_cents"] == 2 * LOSS + 300 < 0          # the profit is three days
    assert c["net_excl_best_5_days_usd"] == pytest.approx(LOSS / 100)
    week1 = 2 * WIN + 2 * LOSS + 300
    assert c["n_weeks"] == 2 and c["net_excl_best_week_usd"] == pytest.approx((total - week1) / 100)
    assert c["pct_profitable_days_with_trades"] == pytest.approx(100 * 4 / 6)
    assert c["pct_profitable_days_all_days"] == pytest.approx(100 * 4 / 7)
    assert c["pct_profitable_weeks"] == pytest.approx(100.0)
    assert c["median_day_with_trades_usd"] == pytest.approx((300 + WIN) / 200)
    assert c["top3_days_share_of_net"] == pytest.approx(3 * WIN / total)
    pos = np.array([WIN, WIN, WIN, 300], float)
    assert c["herfindahl_positive_days"] == pytest.approx(np.sum((pos / pos.sum()) ** 2))
    few = concentration_diagnostics(trades[:2])
    assert few["net_excl_best_3_days_usd"] is None and few["net_excl_best_1_day_usd"] == pytest.approx(WIN / 100)


def test_incremental_concentration_removes_three_best_incremental_days():
    champ, _ = make_trade_series(6, [["stop"]])
    cand, _ = make_trade_series(6, [["target"], ["target"], ["target"], ["stop"], ["stop"], ["stop"]])
    inc = incremental_concentration(cand, champ)
    assert inc["incremental_net_cents"] == 3 * (WIN - LOSS)
    assert inc["incremental_net_excl_best3_days_cents"] == 0 and inc["positive_after_exclusion"] is False
    assert len(inc["best3_incremental_days"]) == 3
    better, _ = make_trade_series(6, [["target"], ["target"], ["target"], [8], ["stop"], ["stop"]])
    assert incremental_concentration(better, champ)["incremental_net_excl_best3_days_cents"] == 300 - LOSS


def test_duplicates_and_bad_arguments():
    t, days = five_trades()
    m = compute_metrics(t + [t[0]], START, "dup", "synthetic", days)
    assert m["unique_trades"] == 5 and m["duplicate_trades"] == 1 and any("duplicate" in n for n in m["notes"])
    with pytest.raises(ValueError):
        compute_metrics(t, START, "", "synthetic")
    with pytest.raises(ValueError):
        compute_metrics(t, 10_000.5, "x", "synthetic")


def test_real_simulator_trades_roundtrip_and_invariants():
    """SYNTHETIC bars through the real core simulator: accounting identities must hold."""
    b = make_bars(days=12, seed=4, rth_only=True)
    sigs = [Signal(d, 1 if (k % 2 == 0) else -1, "probe", int(b.c[d]) - (1 if k % 2 == 0 else -1) * 16)
            for k, d in enumerate(range(30, len(b) - 300, 45))]           # alternating sides: a simulator probe only
    res = run_backtest(b, sigs, ExecConfig(), get_instrument("MES"))
    days = sorted(set(trading_day(b.ts).tolist()))
    m = compute_metrics(res.trades, START, "synthetic-probe", "synthetic", days)
    json.dumps(m, allow_nan=False)
    n = len(res.trades)
    assert n > 30 and m["counts"]["completed"] == n
    assert m["counts"]["wins"] + m["counts"]["losses"] + m["counts"]["breakevens"] == n
    assert m["pnl"]["net_cents"] == res.net_cents == m["end_equity_cents"] - START
    assert m["pnl"]["net_cents"] == m["pnl"]["gross_profit_cents"] + m["pnl"]["gross_loss_cents"]
    assert m["drawdown"]["marked"]["max_cents"] >= m["drawdown"]["closed"]["max_cents"]
    assert m["drawdown"]["marked"]["trades_with_incomplete_marks"] == 0
    assert m["unique_trading_days"] == 12 and m["reward_risk"]["planned_rr_min"] >= 3.0
    assert int(daily_pnl(res.trades, days).sum()) == res.net_cents
