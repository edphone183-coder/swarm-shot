"""Monte Carlo engine tests. Every input here is SYNTHETIC; nothing is a market result."""
import json
import time

import numpy as np
import pytest

from mesone.evaluation.synthetic_trades import make_trade, make_trade_series, et_ts
from mesone.research.challenge import challenge_10k_to_500k, growth_requirements
from mesone.research.montecarlo import DISCLAIMER, days_from_trades, describe_days, run_account_paths

SENTENCE = "Bootstrap paths re-use the same historical trades; they are not independent evidence."


def synth_days(n_days=250, seed=1, p_win=0.27, max_per_day=3):
    """SYNTHETIC days: 0..max_per_day trades, +3R winners with probability p_win, else -1R."""
    rng = np.random.default_rng(seed)
    days = []
    for _ in range(n_days):
        k = int(rng.integers(0, max_per_day + 1))
        risk = rng.integers(2000, 5000, k)
        win = rng.random(k) < p_win
        days.append(np.column_stack([risk, np.where(win, 3 * risk, -risk)]).astype(np.int64).reshape(-1, 2))
    return days


def strip(result):
    return {k: v for k, v in result.items() if k not in ("run", "resources")}


def reference_replay(days, start_idx, *, start, rf_ppm, max_contracts, margin, target=None, daily_limit=None):
    """Plain-Python account replay (contiguous, no wrap) used to check the vectorised engine."""
    eq, trades, skipped, peak, maxdd = start, 0, 0, start, 0
    for d in days[start_idx:]:
        if eq < margin or (eq * rf_ppm) // 1_000_000 < min(int(a[:, 0].min()) for a in days if len(a)):
            return eq, trades, skipped, maxdd, "ruin"
        day_pnl = 0
        for risk, pnl in d.tolist():
            if daily_limit is not None and day_pnl <= -daily_limit:
                break
            q = min(((eq * rf_ppm) // 1_000_000) // risk, max_contracts, eq // margin if margin else 10**9)
            if q <= 0:
                skipped += 1
                continue
            assert isinstance(q, int)
            eq += q * pnl
            day_pnl += q * pnl
            trades += 1
            peak = max(peak, eq)
            maxdd = max(maxdd, peak - eq)
            if target is not None and eq >= target:
                return eq, trades, skipped, maxdd, "target"
            if eq < margin or (eq * rf_ppm) // 1_000_000 < min(int(a[:, 0].min()) for a in days if len(a)):
                return eq, trades, skipped, maxdd, "ruin"
    return eq, trades, skipped, maxdd, "end"


def test_result_is_labelled_monte_carlo_with_separate_counters():
    days = synth_days()
    r = run_account_paths(days, 3000, horizon_days=30, seed=5, chunk_size=1000, return_paths=True)
    assert r["category"] == "monte_carlo" and r["disclaimer"] == SENTENCE == DISCLAIMER
    n_hist = sum(len(d) for d in days)
    assert r["unique_historical_days"] == 250 and r["unique_historical_trades"] == n_hist
    assert r["bootstrap_paths"] == 3000 == r["requested_paths"]
    assert r["simulated_trade_events"] == sum(r["paths"]["trades"])
    assert r["simulated_trade_events"] > 20 * n_hist                 # events are NOT unique trades
    assert r["simulated_path_days"] == 3000 * 30 == sum(r["paths"]["days"])
    keys = ("unique_historical_days", "unique_historical_trades", "bootstrap_paths", "simulated_trade_events")
    assert len({r[k] for k in keys}) == 4
    for k in ("ending_equity_usd_percentiles", "max_drawdown_usd_percentiles", "max_drawdown_pct_percentiles"):
        v = [r[k][f"p{p}"] for p in (5, 25, 50, 75, 95)]
        assert v == sorted(v)
    assert set(r["resources"]["after"]) >= {"loadavg_1m_5m_15m", "max_rss_mb", "disk_free_gb", "cpu_count"}
    json.dumps(r, allow_nan=False)


def test_deterministic_for_a_seed_and_different_across_seeds():
    days = synth_days()
    a = run_account_paths(days, 4000, horizon_days=60, seed=11, chunk_size=1500)
    b = run_account_paths(days, 4000, horizon_days=60, seed=11, chunk_size=1500)
    c = run_account_paths(days, 4000, horizon_days=60, seed=12, chunk_size=1500)
    assert strip(a) == strip(b)
    assert a["simulated_trade_events"] != c["simulated_trade_events"]


def test_vectorised_engine_matches_plain_python_reference():
    days = synth_days(n_days=120, seed=3, p_win=0.30)
    offsets = [0, 7, 31, 60, 90, 119]
    kw = dict(start_equity_cents=1_000_000, risk_fraction=0.02, max_contracts=4, margin_per_contract_cents=200_000)
    r = run_account_paths(days, len(offsets), start_day_offsets=offsets, mean_block_days=None, wrap=False,
                          target_equity_cents=1_300_000, daily_loss_limit_cents=15_000, return_paths=True, **kw)
    for i, o in enumerate(offsets):
        eq, tr, sk, dd, why = reference_replay(days, o, start=1_000_000, rf_ppm=20_000, max_contracts=4,
                                               margin=200_000, target=1_300_000, daily_limit=15_000)
        p = r["paths"]
        assert (p["ending_equity"][i], p["trades"][i], p["skipped"][i], p["max_dd_cents"][i]) == (eq, tr, sk, dd)
        assert (p["outcome_name"][i] == "target") == (why == "target")
        if why == "end":
            assert p["days"][i] == 120 - o                           # no wrap: stops with the data
    assert r["bootstrap_paths"] == 6


def test_integer_contracts_caps_and_skips():
    # every trade: risk $32, P&L +$96.75 or -$32 (multiples of 25 cents); equity moves in whole contracts only
    day_w, day_l = np.array([[3200, 9675]]), np.array([[3200, -3200]])
    days = [day_w, day_l, day_l, day_l]
    r = run_account_paths(days, 2000, start_equity_cents=1_000_000, risk_fraction=0.01, max_contracts=2,
                          margin_per_contract_cents=0, horizon_days=50, mean_block_days=1.0, seed=2, return_paths=True)
    eq = np.array(r["paths"]["ending_equity"])
    tr = np.array(r["paths"]["trades"])
    # floor(10000 * 1% / 32) = 3, capped at 2 -> every executed trade is exactly 2 contracts
    w = (eq - 1_000_000 + tr * 2 * 3200) / (2 * (9675 + 3200))        # implied number of winners per path
    assert np.all(w == np.round(w)) and np.all((w >= 0) & (w <= tr))
    assert r["skipped_trade_events"] == 0
    # risk budget of $16 cannot buy one $32-risk contract while a $10-risk trade still can: skip, do not force 1
    mixed = [np.array([[3200, 9675], [1000, -1000]])]
    s = run_account_paths(mixed, 3, start_equity_cents=160_000, risk_fraction=0.01, margin_per_contract_cents=0,
                          horizon_days=4, mean_block_days=None, return_paths=True)
    assert s["paths"]["skipped"] == [4, 4, 4] and s["paths"]["trades"] == [4, 4, 4]
    assert s["paths"]["ending_equity"] == [160_000 - 4 * 1000] * 3
    assert s["skipped_trade_events"] == 12 and s["simulated_trade_events"] == 12


def test_margin_cap_and_ruin_when_one_contract_cannot_be_funded():
    lose = [np.array([[10_000, -60_000]])]                                # a $600 loss per contract, every day
    r = run_account_paths(lose, 2, start_equity_cents=500_000, risk_fraction=0.5, margin_per_contract_cents=200_000,
                          max_contracts=100, horizon_days=50, mean_block_days=None, return_paths=True)
    # qty = min(floor(2500/100)=25, floor(5000/2000)=2) = 2 -> 5000 - 1200 = 3800 (1 contract) -> 3200 -> ... -> 1400
    assert r["paths"]["ending_equity"] == [140_000, 140_000]
    assert r["paths"]["trades"] == [5, 5] and r["paths"]["outcome_name"] == ["ruin_margin"] * 2
    assert r["p_ruin"] == 1.0 and r["p_target"] == 0.0 and r["outcomes"]["ruin_margin"] == 2
    # ruin by risk budget: 1% of $1,000 = $10 cannot fund the smallest ($32) risk in the history
    tiny = run_account_paths([np.array([[3200, 9675]])], 5, start_equity_cents=100_000, risk_fraction=0.01,
                             margin_per_contract_cents=0, horizon_days=10)
    assert tiny["outcomes"]["ruin_risk_budget"] == 5 and tiny["simulated_trade_events"] == 0 and tiny["p_ruin"] == 1.0


def test_daily_loss_limit_stops_trading_for_the_day_only():
    day = np.array([[10_000, -10_000], [10_000, -10_000], [10_000, -10_000]])
    kw = dict(start_equity_cents=10_000_000, risk_fraction=0.0015, margin_per_contract_cents=0, horizon_days=3,
              mean_block_days=None, return_paths=True)
    free = run_account_paths([day], 1, **kw)
    assert free["paths"]["trades"] == [9]
    lim = run_account_paths([day], 1, daily_loss_limit_cents=5_000, **kw)          # first loss ($100) breaches $50
    assert lim["paths"]["trades"] == [3] and lim["paths"]["ending_equity"] == [10_000_000 - 3 * 10_000]
    frac = run_account_paths([day], 1, daily_loss_limit_fraction=0.0015, **kw)      # 0.15% of equity = $150: 2 trades/day
    assert frac["paths"]["trades"] == [6]


def test_target_and_drawdown_breach_probabilities():
    win = [np.array([[3200, 9675]])]
    r = run_account_paths(win, 50, start_equity_cents=1_000_000, target_equity_cents=1_100_000, risk_fraction=0.01,
                          margin_per_contract_cents=0, horizon_days=100)
    assert r["p_target"] == 1.0 and r["outcomes"]["target"] == 50 and r["p_drawdown_breach"] == 0.0
    # 3 contracts x $96.75 = $290.25 per trade -> $1,000 needs 4 trades
    assert r["median_trades_to_target"] == 4.0
    lose = [np.array([[3200, -3200]])]
    d = run_account_paths(lose, 20, start_equity_cents=1_000_000, risk_fraction=0.02, margin_per_contract_cents=0,
                          drawdown_breach_fraction=0.10, horizon_days=40)
    assert d["p_drawdown_breach"] == 1.0 and d["p_target"] is not None and d["median_trades_to_target"] is None
    h = run_account_paths(lose, 20, start_equity_cents=1_000_000, risk_fraction=0.02, margin_per_contract_cents=0,
                          drawdown_breach_fraction=0.10, halt_on_drawdown_breach=True, horizon_days=40, return_paths=True)
    assert h["outcomes"]["drawdown_halt"] == 20
    assert all(0.10 <= x < 0.12 for x in h["paths"]["max_dd_pct"])                  # stopped right at the limit
    none = run_account_paths(lose, 5, drawdown_breach_fraction=None, margin_per_contract_cents=0, horizon_days=5)
    assert none["p_drawdown_breach"] == 0.0


@pytest.mark.parametrize("days", [
    [np.array([[2000, 2000]]), np.array([[2000, -2000]])],                               # fair coin, 1:1
    [np.array([[2000, 6000]]), np.array([[2000, -2000]]), np.array([[2000, -2000]]), np.array([[2000, -2000]])],
])
def test_zero_edge_cannot_beat_the_fair_game_bound(days):
    """With exactly zero expectancy the account is a fair game whatever the (integer) sizing, so by the
    optional-stopping theorem P(reach target) <= start / target. Sizing rules cannot manufacture an edge."""
    n = 6000
    r = run_account_paths(days, n, start_equity_cents=1_000_000, target_equity_cents=2_000_000, risk_fraction=0.05,
                          max_contracts=1000, margin_per_contract_cents=0, horizon_days=1500, mean_block_days=1.0,
                          seed=4, chunk_size=3000, drawdown_breach_fraction=None)
    bound = 0.5
    assert r["p_target"] <= bound + 3 * (bound * (1 - bound) / n) ** 0.5
    assert r["p_target"] > 0.2                                           # and the test is not vacuous
    med = r["ending_equity_usd_percentiles"]["p50"]
    assert med < 20_000


def test_a_real_planted_edge_is_detected():
    days = [np.array([[2000, 6000]]), np.array([[2000, 6000]]), np.array([[2000, -2000]])]     # 67% winners at 3:1
    r = run_account_paths(days, 2000, start_equity_cents=1_000_000, target_equity_cents=2_000_000, risk_fraction=0.02,
                          margin_per_contract_cents=0, horizon_days=400, mean_block_days=1.0, seed=1)
    assert r["p_target"] > 0.99 and r["p_ruin"] < 0.01


def test_block_bootstrap_preserves_day_to_day_dependence():
    # history: 20 losing days in a row then 20 winning days. Long blocks keep the losing streak together,
    # so deep drawdowns are far more common than under i.i.d. resampling of the same days.
    days = [np.array([[2000, -2000]])] * 20 + [np.array([[2000, 2000]])] * 20
    kw = dict(start_equity_cents=1_000_000, risk_fraction=0.02, margin_per_contract_cents=0, horizon_days=40,
              drawdown_breach_fraction=0.20, seed=3)
    iid = run_account_paths(days, 4000, mean_block_days=1.0, **kw)
    blk = run_account_paths(days, 4000, mean_block_days=20.0, **kw)
    assert blk["p_drawdown_breach"] > iid["p_drawdown_breach"] + 0.2


def test_checkpoint_resume_is_bit_identical(tmp_path):
    days = synth_days(seed=8)
    kw = dict(horizon_days=40, seed=21, chunk_size=1000, target_equity_cents=1_200_000, risk_fraction=0.02)
    full = run_account_paths(days, 5500, checkpoint_path=tmp_path / "full", **kw)
    part = run_account_paths(days, 5500, checkpoint_path=tmp_path / "resumed", stop_after_chunks=2, **kw)
    assert part["complete"] is False and part["bootstrap_paths"] == 2000 and part["run"]["stopped_early"]
    assert part["run"]["stop_reason"] == "stop_after_chunks"
    state = json.loads((tmp_path / "resumed.json").read_text())
    assert state["chunks_done"] == 2 and state["complete"] is False and state["category"] == "monte_carlo"
    rest = run_account_paths(days, 5500, checkpoint_path=tmp_path / "resumed", **kw)
    assert rest["run"]["resumed_from_chunk"] == 2 and rest["run"]["chunks_this_call"] == 4 and rest["complete"]
    assert strip(rest) == strip(full) == strip(run_account_paths(days, 5500, **kw))
    a, b = np.load(tmp_path / "full.npz"), np.load(tmp_path / "resumed.npz")
    assert sorted(a.files) == sorted(b.files)
    for k in a.files:
        assert a[k].dtype == b[k].dtype and np.array_equal(a[k], b[k]) and len(a[k]) == 5500
    again = run_account_paths(days, 5500, checkpoint_path=tmp_path / "resumed", **kw)        # nothing left to do
    assert again["run"]["chunks_this_call"] == 0 and strip(again) == strip(full)
    with pytest.raises(ValueError, match="different run"):
        run_account_paths(days, 5500, checkpoint_path=tmp_path / "resumed", **(kw | {"seed": 22}))
    assert [f.name for f in tmp_path.iterdir() if f.name.endswith(".tmp")] == []


def test_time_budget_stops_gracefully_and_reports_paths_run():
    days = synth_days()
    z = run_account_paths(days, 10_000, horizon_days=50, chunk_size=1000, max_seconds=0.0)
    assert z["bootstrap_paths"] == 0 and z["run"]["stopped_early"] and z["run"]["stop_reason"] == "max_seconds"
    assert z["p_target"] is None and z["p_ruin"] is None and z["ending_equity_usd_percentiles"] is None
    assert z["unique_historical_trades"] == sum(len(d) for d in days)        # evidence count is unaffected
    json.dumps(z, allow_nan=False)
    t0 = time.perf_counter()
    r = run_account_paths(days, 2_000_000, horizon_days=250, chunk_size=20_000, max_seconds=0.6)
    assert time.perf_counter() - t0 < 5.0
    assert 0 < r["bootstrap_paths"] < 2_000_000 and r["bootstrap_paths"] % 20_000 == 0
    assert r["complete"] is False and r["run"]["chunks_done"] * 20_000 == r["bootstrap_paths"]
    assert strip(r)["simulated_path_days"] == r["bootstrap_paths"] * 250


def test_throughput_at_least_one_million_path_days_in_a_few_seconds():
    days = synth_days()
    r = run_account_paths(days, 50_000, horizon_days=40, seed=3)
    assert r["simulated_path_days"] == 2_000_000
    assert r["run"]["elapsed_seconds"] < 5.0
    assert r["run"]["path_days_per_second"] > 400_000
    assert r["resources"]["after"]["max_rss_mb"] < 2000


def test_input_validation():
    days = synth_days(n_days=10)
    for kw in ({"risk_fraction": 0.0}, {"risk_fraction": 1.5}, {"seed": -1}, {"chunk_size": 0},
               {"target_equity_cents": 1_000_000}, {"mean_block_days": 0.5}, {"horizon_days": 0},
               {"start_day_offsets": [0, 1]}, {"drawdown_breach_fraction": 0.0}):
        with pytest.raises(ValueError):
            run_account_paths(days, 10, **kw)
    with pytest.raises(ValueError):
        run_account_paths([], 10)
    with pytest.raises(ValueError):
        run_account_paths([np.array([[0, 100]])], 10)                    # zero risk
    with pytest.raises(ValueError):
        run_account_paths([np.array([[100.5, 100]])], 10)                # fractional cents
    with pytest.raises(ValueError):
        run_account_paths([np.array([1, 2, 3])], 10)
    empty = run_account_paths([np.zeros((0, 2), np.int64)] * 5, 10)
    assert empty["unique_historical_trades"] == 0 and empty["simulated_trade_events"] == 0 and empty["p_ruin"] == 0.0


def test_days_from_trades_builds_per_contract_rows_including_empty_days():
    a = make_trade(et_ts("2024-03-04 10:00"), "target", qty=2)
    b = make_trade(et_ts("2024-03-04 12:00"), "stop")
    c = make_trade(et_ts("2024-03-06 10:00"), 8)
    days = days_from_trades([c, b, a], [20240304, 20240305, 20240306])
    assert [d.shape for d in days] == [(2, 2), (0, 2), (1, 2)] and all(d.dtype == np.int64 for d in days)
    assert days[0].tolist() == [[3200, 9675], [3200, -3200]]            # per contract, in entry order
    assert days[2].tolist() == [[3200, 300]]
    info = describe_days(days)
    assert info["unique_historical_trades"] == 3 and info["unique_historical_days"] == 3
    assert info["win_rate"] == pytest.approx(2 / 3) and info["trades_per_day"] == pytest.approx(1.0)
    with pytest.raises(ValueError):
        days_from_trades([a, c], [20240304])                             # a trade's day missing: never dropped
    r = run_account_paths([a, b, c], 100, trading_days=[20240304, 20240305, 20240306], margin_per_contract_cents=0)
    assert r["unique_historical_trades"] == 3 and r["unique_historical_days"] == 3
    with pytest.raises(ValueError):
        run_account_paths([a, b, c], 100)


def test_growth_requirements_is_exact_arithmetic():
    g = growth_requirements()
    assert g["per_trade_geometric_return"] == pytest.approx((500000 / 10000) ** (1 / 120000) - 1)
    assert g["per_trade_geometric_return_pct"] == pytest.approx(0.00326, abs=1e-5)
    assert (1 + g["per_trade_geometric_return"]) ** 120000 == pytest.approx(50.0)
    assert g["multiple"] == 50.0 and g["trades_per_doubling"] * g["doublings_needed"] == pytest.approx(120000)
    with pytest.raises(ValueError):
        growth_requirements(10, 5, 100)


def test_challenge_10k_to_500k_structure_and_honest_labels():
    trades, tdays = make_trade_series(60, [["target", "stop"], ["stop"], [], ["target"], ["stop", "stop"]])
    days = days_from_trades(trades, tdays)
    c = challenge_10k_to_500k(days, 600, horizon_trades=300, seed=2, chunk_size=300, n_offsets=4)
    assert c["category"] == "monte_carlo" and c["disclaimer"] == SENTENCE
    assert c["base"]["config"]["start_equity_cents"] == 1_000_000
    assert c["base"]["config"]["target_equity_cents"] == 50_000_000
    assert c["unique_historical_trades"] == len(trades) == 72 and c["unique_historical_days"] == 60
    assert c["bootstrap_paths"] == 600 and c["simulated_trade_events"] == c["base"]["simulated_trade_events"]
    assert c["simulated_trade_events"] <= 600 * 300
    assert sum(c["base"]["outcomes"].values()) == 600
    assert c["growth_requirements"]["n_trades"] == 300
    assert any("72 unique historical trades" in w for w in c["warnings"])
    reps = c["contiguous_offsets"]["replays"]
    assert [x["start_day_index"] for x in reps] == [0, 15, 30, 45]
    assert [x["days_replayed"] for x in reps] == [60, 45, 30, 15]        # true order, no wrap-around
    assert reps[0]["trades"] + reps[0]["skipped"] == 72
    assert c["sensitivity"] is None and "not implemented" in c["sensitivity_note"]
    assert c["sessions_needed_for_horizon_at_historical_frequency"] == pytest.approx(300 / 1.2)
    again = challenge_10k_to_500k(days, 600, horizon_trades=300, seed=2, chunk_size=300, n_offsets=4)
    assert strip(again["base"]) == strip(c["base"]) and again["contiguous_offsets"] == c["contiguous_offsets"]
    json.dumps(c, allow_nan=False)


def test_challenge_zero_edge_history_does_not_reach_500k():
    days = [np.array([[2000, 6000]]), np.array([[2000, -2000]]), np.array([[2000, -2000]]), np.array([[2000, -2000]])]
    c = challenge_10k_to_500k(days, 2000, horizon_trades=2000, seed=1, mean_block_days=1.0, chunk_size=1000,
                              margin_per_contract_cents=0, max_contracts=10_000)
    assert c["base"]["p_target"] <= 10_000 / 500_000 + 3 * (0.02 * 0.98 / 2000) ** 0.5
