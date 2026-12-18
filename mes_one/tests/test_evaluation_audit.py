"""Audit of the user-SUPPLIED (not reproduced) benchmark numbers: arithmetic must be right and labelled."""
import json
import math
import os

import pytest

from mesone.evaluation.benchmark_audit import (STATUS, SUPPLIED_ROWS, audit_supplied_benchmarks, render_markdown)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def audit():
    return audit_supplied_benchmarks()


def _row(section, key):
    return next(r for r in section["rows"] if r["key"] == key)


def test_labelled_supplied_not_reproduced_and_deterministic(audit):
    assert audit["status"] == STATUS == "supplied, not reproduced"
    assert audit["category"] == "supplied_unverified"
    assert audit == audit_supplied_benchmarks()
    json.dumps(audit, allow_nan=False)
    assert len(SUPPLIED_ROWS) == 9


def test_a_arithmetic(audit):
    a = audit["a_arithmetic"]
    assert _row(a, "V128 delay1")["win_rate"] == pytest.approx(133 / 231) == pytest.approx(0.5758, abs=5e-5)
    assert _row(a, "V132 delay1")["win_rate"] == pytest.approx(178 / 307) == pytest.approx(0.5798, abs=5e-5)
    r = _row(a, "V128 delay0")
    assert r["net_per_trade_usd"] == pytest.approx(4231.75 / 236)
    assert r["trades_per_session"] == pytest.approx(0.295)
    assert r["implied_gross_usd"] == pytest.approx(4231.75 + 7 * 236)
    assert r["implied_gross_ticks_one_contract"] == pytest.approx(4707.0)
    assert a["all_wins_not_above_trades"] and a["all_gross_whole_ticks_at_one_contract"]
    assert all(a["quoted_win_rates_match"].values())
    assert r["official_120k"]["official_winrate"] == pytest.approx(127 / 120000) and r["official_120k"]["preliminary"]
    assert a["observations"]["delay1_has_more_wins_than_delay0_in_every_version"] is True


def test_b_two_point_implied_sizes_reproduce_the_supplied_net(audit):
    for src, r in zip(SUPPLIED_ROWS, audit["b_implied_trade_sizes"]["rows"]):
        p, n = src["wins"] / src["trades"], src["trades"]
        w, l = r["implied_avg_win_usd"], r["implied_avg_loss_usd"]
        assert w / l == pytest.approx(1.41)
        assert n * (p * w - (1 - p) * l) == pytest.approx(src["net_usd"])          # sizes rebuild the net exactly
        sd = math.sqrt(p * (w - r["net_per_trade_usd"]) ** 2 + (1 - p) * (-l - r["net_per_trade_usd"]) ** 2)
        assert r["implied_sd_per_trade_usd"] == pytest.approx(sd)
        assert r["naive_t_stat"] == pytest.approx(r["net_per_trade_usd"] * math.sqrt(n) / sd)
        assert r["wilson95_lo"] < p < r["wilson95_hi"] < 0.75                       # none is a 75% system
    assert _row(audit["b_implied_trade_sizes"], "V128 delay0")["naive_t_stat"] == pytest.approx(3.80, abs=0.01)


def test_c_winrates_indistinguishable(audit):
    h = audit["c_winrate_comparison"]["headline"]
    assert h["p1"] == pytest.approx(133 / 231) and h["p2"] == pytest.approx(178 / 307)
    assert abs(h["z"]) < 0.2 and h["p_value"] > 0.9
    assert audit["c_winrate_comparison"]["smallest_p_value"] > 0.05
    assert audit["c_winrate_comparison"]["trades_per_system_needed_to_detect_this_gap"] > 100_000


def test_d_multiple_testing_haircut_grows_with_trials(audit):
    d = audit["d_multiple_testing"]
    e = d["expected_max_t_under_null"]
    assert e["132"] == pytest.approx(2.63, abs=0.02) and e["132"] < e["1000"] < e["10000"] < 4.0
    for r in d["rows"]:
        cells = [r["by_trials"][k] for k in ("132", "1000", "10000")]
        dsr = [c["deflated_sharpe_by_sd_inflation"]["1"] for c in cells]
        assert dsr[0] > dsr[1] > dsr[2]
        assert all(c["deflated_sharpe_by_sd_inflation"]["1.5"] < c["deflated_sharpe_by_sd_inflation"]["1"] for c in cells)
        assert cells[0]["sidak_adjusted_p"] < cells[1]["sidak_adjusted_p"] < cells[2]["sidak_adjusted_p"] <= 1.0
    s = d["summary"]
    assert s["132"]["1"]["rows_with_dsr_at_least_0.95"] >= s["10000"]["1"]["rows_with_dsr_at_least_0.95"]


def test_e_delay_sensitivity(audit):
    v = next(r for r in audit["e_delay_sensitivity"]["rows"] if r["version"] == "V128")
    assert v["loss_first_minute_fraction"] == pytest.approx((4231.75 - 3984.25) / 4231.75)
    assert v["loss_two_minutes_fraction"] == pytest.approx((4231.75 - 3194.50) / 4231.75)
    hl = v["exponential_half_life_minutes"]
    assert 4231.75 * 0.5 ** (2 / hl) == pytest.approx(3194.50)                      # the fit passes through delay 2
    assert 0.08 < audit["e_delay_sensitivity"]["mean_average_loss_per_minute_fraction"] < 0.14


def test_f_target_mathematics(audit):
    f = audit["f_target_mathematics"]
    assert f["breakeven_win_rate_at_payoff_3"] == pytest.approx(0.25)
    assert f["random_walk_prob_plus3R_before_minus1R"] == pytest.approx(0.25)
    assert f["breakeven_win_rate_at_payoff_1.41_net"] == pytest.approx(1 / 2.41)
    assert f["target_expectancy_R_per_trade"] == pytest.approx(2.0)
    g = f["equity_goal"]["required_geometric_return_per_trade"]
    assert g == pytest.approx((500000 / 10000) ** (1 / 120000) - 1) == pytest.approx(3.26e-5, rel=1e-3)
    assert (1 + g) ** 120000 == pytest.approx(50.0)
    one = next(x for x in f["growth_if_target_hit_rate_were_real"] if x["risk_fraction"] == 0.01)
    assert one["geometric_return_per_trade"] == pytest.approx(1.03 ** 0.75 * 0.99 ** 0.25 - 1)
    assert one["ratio_to_required_growth"] > 500 and one["trades_to_reach_target"] < 250
    p = one["win_rate_sufficient_for_equity_goal_at_payoff_3"]
    assert 0.25 < p < 0.26
    assert (1.03 ** p * 0.99 ** (1 - p)) ** 120000 == pytest.approx(50.0, rel=1e-6)
    grid = {r["win_rate"]: r["expectancy_by_payoff"] for r in f["win_rate_expectancy_grid"]["rows"]}
    assert grid[0.58]["1.41"] == pytest.approx(0.58 * 1.41 - 0.42) and grid[0.58]["0.5"] < 0 < grid[0.58]["1"]
    assert grid[0.25]["3"] == pytest.approx(0.0) and grid[0.75]["3"] == pytest.approx(2.0)
    need = {r["win_rate"]: r["payoff_needed_by_expectancy"] for r in f["payoff_needed_grid"]["rows"]}
    assert need[0.58]["0"] == pytest.approx(0.42 / 0.58) and need[0.75]["2"] == pytest.approx(3.0)
    assert f["the_58_percent_bot"]["breakeven_payoff"] == pytest.approx(0.42 / 0.58)
    for r in f["breakeven_at_payoff_1.41_if_ratio_is_before_costs"]:
        assert r["breakeven_win_rate_after_costs"] > f["breakeven_win_rate_at_payoff_1.41_net"]


def test_g_feasibility_and_h_sample_sizes(audit):
    g = audit["g_feasibility_120k"]
    q = g["at_supplied_frequency"]["quoted_0.29"]
    assert q["sessions_needed"] == pytest.approx(120000 / 0.29) and q["years_needed"] == pytest.approx(120000 / 0.29 / 252)
    assert g["mes_launch_date"] == "2019-05-06" and "VERIFY" in g["mes_launch_note"]
    five = next(x for x in g["frequency_needed"] if x["label"] == "5")
    assert five["trades_per_session_needed"] == pytest.approx(120000 / (5 * 252))
    assert g["cost_of_120k_round_trips_one_contract_usd"] == pytest.approx(840000.0)
    assert g["cost_of_120k_round_trips_one_contract_usd"] > g["profit_target_usd"] == pytest.approx(490000.0)
    assert g["share_of_target_possible_in_all_mes_history"] < 0.01
    h = audit["h_sample_sizes"]
    cases = {(c["from"], c["to"], c["power"]): c for c in h["cases"]}
    assert cases[(0.58, 0.75, 0.8)]["one_sample_trades"] == 62
    assert cases[(0.58, 0.6, 0.8)]["one_sample_trades"] == 4759
    assert cases[(0.58, 0.6, 0.95)]["one_sample_trades"] > 4759
    assert h["supplied_rows_already_exclude_75pct"] is True


def test_markdown_is_labelled_and_does_not_overclaim(audit):
    md = render_markdown(audit)
    assert "SUPPLIED, NOT REPRODUCED" in md and "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE" in md
    for heading in ("(a)", "(b)", "(c)", "(d)", "(e)", "(f)", "(g)", "(h)", "What this audit cannot tell you"):
        assert heading in md
    low = md.lower()
    for banned in ("proven edge exists", "guaranteed", "will reach", "is profitable"):
        assert banned not in low
    assert "0.00326%" in md and "57.58%" in md and "Assumptions:" in md
    assert "not proof of an edge" in md and "does not show that it did not" in md


def test_saved_reports_match_the_code():
    with open(os.path.join(ROOT, "reports", "benchmark_audit.json"), encoding="utf-8") as fh:
        saved = json.load(fh)
    fresh = audit_supplied_benchmarks(saved["as_of"])
    assert saved == fresh
    with open(os.path.join(ROOT, "reports", "benchmark_audit.md"), encoding="utf-8") as fh:
        assert fh.read() == render_markdown(fresh)
