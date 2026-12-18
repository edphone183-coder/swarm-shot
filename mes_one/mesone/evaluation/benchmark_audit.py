"""Mathematical audit of the USER-SUPPLIED benchmark numbers (V128 / V131 / V132).

STATUS OF THE INPUTS: **supplied, not reproduced.** The figures below were typed in by the
user from a previous system that this project cannot access. Nothing here re-runs that
system. The audit only checks what the numbers imply IF they are taken at face value, and
states every assumption it has to make. No performance number in this module is a result of
MES One.

Run ``python -m mesone.evaluation.benchmark_audit`` to write ``reports/benchmark_audit.json``
and ``reports/benchmark_audit.md``.
"""
from __future__ import annotations

import json
import math
import os
from typing import Any

import numpy as np
from scipy import stats as _sps

from .metrics import OFFICIAL_TRADE_COUNT, PRELIMINARY_TEXT, official_120k_winrate
from .stats import (deflated_sharpe, expected_max_tstat, min_track_record_length, required_sample_size,
                    required_sample_size_two_sample, two_proportion_test, wilson_interval)

STATUS = "supplied, not reproduced"

# ---- supplied by the user (unverified) --------------------------------------------------
SUPPLIED_ROUND_TRIP_COST_USD = 7.00
SUPPLIED_SESSIONS = 800              # "about 800 historical sessions"
SUPPLIED_MODEL_VERSIONS = 132        # "~132 model versions" tried on those same sessions
SUPPLIED_PAYOFF_RATIO = 1.41         # "realised payoff was sometimes only ~1.41 despite planned 3:1"
SUPPLIED_ROWS: tuple[dict[str, Any], ...] = (
    {"version": "V128", "delay": 0, "trades": 236, "wins": 127, "net_usd": 4231.75, "marked_dd_usd": 352.75},
    {"version": "V128", "delay": 1, "trades": 231, "wins": 133, "net_usd": 3984.25, "marked_dd_usd": 301.75},
    {"version": "V128", "delay": 2, "trades": 224, "wins": 127, "net_usd": 3194.50, "marked_dd_usd": 340.25},
    {"version": "V131", "delay": 0, "trades": 329, "wins": 171, "net_usd": 4530.75, "marked_dd_usd": 452.75},
    {"version": "V131", "delay": 1, "trades": 322, "wins": 177, "net_usd": 4158.50, "marked_dd_usd": 389.00},
    {"version": "V131", "delay": 2, "trades": 313, "wins": 171, "net_usd": 3612.75, "marked_dd_usd": 407.00},
    {"version": "V132", "delay": 0, "trades": 313, "wins": 169, "net_usd": 5067.75, "marked_dd_usd": 452.75},
    {"version": "V132", "delay": 1, "trades": 307, "wins": 178, "net_usd": 4767.25, "marked_dd_usd": 358.75},
    {"version": "V132", "delay": 2, "trades": 296, "wins": 166, "net_usd": 3995.50, "marked_dd_usd": 407.00},
)
TARGET_WIN_RATE = 0.75
TARGET_PAYOFF = 3.0
TARGET_START_USD = 10_000.0
TARGET_END_USD = 500_000.0
TARGET_TRADES = OFFICIAL_TRADE_COUNT
OTHER_BOT_WIN_RATE = 0.58            # "a different bot gets stuck at 58% win rate after 100k trades"
OTHER_BOT_TRADES = 100_000

# ---- facts used by the audit (to be verified against primary sources) --------------------
MES_TICK_VALUE_USD = 1.25            # mesone.core.instruments: MES tick = 0.25 index points = $1.25
MES_LAUNCH_DATE = "2019-05-06"       # CME Micro E-mini launch date -- KNOWN FACT TO VERIFY against CME
SESSIONS_PER_YEAR = 252              # convention; CME equity-index futures trade slightly more sessions
RTH_MINUTES = 390                    # 09:30-16:00 ET
GLOBEX_MINUTES = 23 * 60             # 18:00-17:00 ET
TRIAL_COUNTS = (132, 1_000, 10_000)
SD_INFLATIONS = (1.0, 1.25, 1.5)

__all__ = ["audit_supplied_benchmarks", "render_markdown", "write_reports", "STATUS", "SUPPLIED_ROWS"]


def _key(row: dict[str, Any]) -> str:
    return f"{row['version']} delay{row['delay']}"


# ============================================================================ (a)
def _arithmetic() -> dict[str, Any]:
    rows = []
    for r in SUPPLIED_ROWS:
        n, w = r["trades"], r["wins"]
        gross = r["net_usd"] + SUPPLIED_ROUND_TRIP_COST_USD * n
        ticks = gross / MES_TICK_VALUE_USD
        rows.append({
            "key": _key(r), **r,
            "win_rate": w / n,
            "net_per_trade_usd": r["net_usd"] / n,
            "trades_per_session": n / SUPPLIED_SESSIONS,
            "total_cost_usd": SUPPLIED_ROUND_TRIP_COST_USD * n,
            "implied_gross_usd": gross,
            "implied_gross_ticks_one_contract": ticks,
            "gross_is_whole_ticks": abs(ticks - round(ticks)) < 1e-9,
            "cost_share_of_gross": SUPPLIED_ROUND_TRIP_COST_USD * n / gross,
            "net_over_marked_dd": r["net_usd"] / r["marked_dd_usd"],
            "wins_not_above_trades": w <= n,
            "official_120k": official_120k_winrate(w, n),
        })
    by = {r["key"]: r for r in rows}
    quoted = {"V128 delay1": 0.5758, "V132 delay1": 0.5798}
    quoted_ok = {k: abs(round(by[k]["win_rate"], 4) - v) < 5e-5 for k, v in quoted.items()}
    wins_up = all(by[f"{v} delay1"]["wins"] > by[f"{v} delay0"]["wins"] for v in ("V128", "V131", "V132"))
    net_down = all(by[f"{v} delay1"]["net_usd"] < by[f"{v} delay0"]["net_usd"] for v in ("V128", "V131", "V132"))
    same_dd = [(a["key"], b["key"]) for i, a in enumerate(rows) for b in rows[i + 1:]
               if a["marked_dd_usd"] == b["marked_dd_usd"]]
    return {
        "rows": rows,
        "all_wins_not_above_trades": all(r["wins_not_above_trades"] for r in rows),
        "all_gross_whole_ticks_at_one_contract": all(r["gross_is_whole_ticks"] for r in rows),
        "quoted_win_rates_match": quoted_ok,
        "trades_per_session_range": [min(r["trades_per_session"] for r in rows),
                                     max(r["trades_per_session"] for r in rows)],
        "observations": {
            "delay1_has_more_wins_than_delay0_in_every_version": wins_up,
            "delay1_has_less_net_than_delay0_in_every_version": net_down,
            "identical_marked_drawdowns": same_dd,
        },
        "assumptions": [
            "win = the supplied 'wins' count; trades = supplied completed trades",
            f"sessions = {SUPPLIED_SESSIONS} exactly (the user said 'about 800')",
            f"the whole-tick check assumes ONE MES contract per trade, ${SUPPLIED_ROUND_TRIP_COST_USD:.2f} "
            f"round trip and ${MES_TICK_VALUE_USD} per tick",
        ],
    }


# ============================================================================ (b)
def _two_point(n: int, wins: int, net_usd: float, payoff: float) -> dict[str, Any]:
    """Two-point approximation: every win is +W, every loss is -L, W / L = payoff.

    mean per trade  mu = p W - q L           ->  L = mu / (payoff p - q),  W = payoff L
    std per trade   sd = (W + L) sqrt(p q)   (the SMALLEST possible sd for these p, W, L means)
    naive t         t  = mu sqrt(n) / sd     (assumes independent trades; an UPPER bound)
    """
    p = wins / n
    q = 1.0 - p
    mu = net_usd / n
    edge = payoff * p - q
    if edge <= 0:
        return {"feasible": False, "reason": "a positive net is impossible at this win rate and payoff"}
    loss = mu / edge
    win = payoff * loss
    sd = (win + loss) * math.sqrt(p * q)
    lo, hi = wilson_interval(wins, n)
    return {
        "feasible": True, "win_rate": p, "wilson95_lo": lo, "wilson95_hi": hi,
        "net_per_trade_usd": mu, "implied_avg_win_usd": win, "implied_avg_loss_usd": loss,
        "implied_sd_per_trade_usd": sd, "naive_t_stat": mu * math.sqrt(n) / sd,
        "sharpe_per_trade": mu / sd,
        "skew": (q - p) / math.sqrt(p * q),
        "kurtosis": 3.0 + (1.0 - 6.0 * p * q) / (p * q),
        "expectancy_in_avg_losses": edge,
        "breakeven_win_rate_at_payoff": 1.0 / (1.0 + payoff),
    }


def _implied_sizes() -> dict[str, Any]:
    rows = []
    for r in SUPPLIED_ROWS:
        tp = _two_point(r["trades"], r["wins"], r["net_usd"], SUPPLIED_PAYOFF_RATIO)
        tp3 = _two_point(r["trades"], r["wins"], r["net_usd"], TARGET_PAYOFF)
        rows.append({"key": _key(r), "n": r["trades"], **tp,
                     "marked_dd_in_avg_losses": r["marked_dd_usd"] / tp["implied_avg_loss_usd"],
                     "if_payoff_were_3": {k: tp3[k] for k in ("implied_avg_win_usd", "implied_avg_loss_usd",
                                                               "implied_sd_per_trade_usd", "naive_t_stat")}})
    return {
        "payoff_assumed": SUPPLIED_PAYOFF_RATIO,
        "rows": rows,
        "assumptions": [
            f"payoff ratio {SUPPLIED_PAYOFF_RATIO} applies to every row (the user said it was 'sometimes' about 1.41; "
            "the payoff of these specific runs was not supplied)",
            "two-point approximation: all wins equal, all losses equal, no breakevens",
            "trades are independent (they are not: same sessions, sequential positions)",
            "the two-point distribution has the SMALLEST variance compatible with the win rate and the average "
            "win and loss, so the naive t-statistic is an upper bound under these assumptions",
        ],
    }


# ============================================================================ (c)
def _winrate_comparison() -> dict[str, Any]:
    by = {_key(r): r for r in SUPPLIED_ROWS}
    pairs = []
    for d in (0, 1, 2):
        for a, b in (("V128", "V132"), ("V128", "V131"), ("V131", "V132")):
            ra, rb = by[f"{a} delay{d}"], by[f"{b} delay{d}"]
            t = two_proportion_test(ra["wins"], ra["trades"], rb["wins"], rb["trades"])
            pairs.append({"a": f"{a} delay{d}", "b": f"{b} delay{d}", **t})
    head = next(p for p in pairs if p["a"] == "V128 delay1" and p["b"] == "V132 delay1")
    need = required_sample_size_two_sample(head["p1"], head["p2"], 0.05, 0.80)
    return {
        "headline": head,
        "trades_per_system_needed_to_detect_this_gap": need,
        "all_pairs": pairs,
        "smallest_p_value": min(p["p_value"] for p in pairs),
        "assumptions": [
            "pooled two-proportion z-test, two-sided, treating the two versions' trades as INDEPENDENT samples",
            "the versions were run on the same ~800 sessions and almost certainly share most trades; "
            "independence is therefore overstated and the comparison is even less informative than the "
            "p-value suggests (a paired analysis of the trades that differ would be required)",
        ],
    }


# ============================================================================ (d)
def _multiple_testing(sizes: dict[str, Any]) -> dict[str, Any]:
    emax = {str(n): expected_max_tstat(n) for n in TRIAL_COUNTS}
    rows = []
    for s in sizes["rows"]:
        n, t, sr = s["n"], s["naive_t_stat"], s["sharpe_per_trade"]
        p_one = float(_sps.norm.sf(t))
        entry: dict[str, Any] = {"key": s["key"], "n": n, "naive_t_stat": t, "naive_one_sided_p": p_one,
                                 "min_track_record_trades_95": min_track_record_length(sr, s["skew"], s["kurtosis"]),
                                 "by_trials": {}}
        for trials in TRIAL_COUNTS:
            cell: dict[str, Any] = {
                "expected_max_t_under_null": emax[str(trials)],
                "t_minus_expected_max": t - emax[str(trials)],
                "sidak_adjusted_p": float(-math.expm1(trials * math.log1p(-p_one))),
                "deflated_sharpe_by_sd_inflation": {},
            }
            for k in SD_INFLATIONS:
                if k == 1.0:
                    dsr = deflated_sharpe(sr, n, s["skew"], s["kurtosis"], trials, 1.0 / (n - 1))
                else:   # wins/losses of varying size: sd larger than two-point; moments unknown -> normal
                    dsr = deflated_sharpe(sr / k, n, 0.0, 3.0, trials, 1.0 / (n - 1))
                cell["deflated_sharpe_by_sd_inflation"][f"{k:g}"] = dsr
            entry["by_trials"][str(trials)] = cell
        rows.append(entry)

    def count(trials: int, k: float, bar: float) -> int:
        return sum(1 for r in rows if r["by_trials"][str(trials)]["deflated_sharpe_by_sd_inflation"][f"{k:g}"] >= bar)

    summary = {str(tr): {f"{k:g}": {"rows_with_dsr_at_least_0.95": count(tr, k, 0.95),
                                    "rows_with_dsr_at_least_0.50": count(tr, k, 0.50), "rows": len(rows)}
                         for k in SD_INFLATIONS} for tr in TRIAL_COUNTS}
    return {
        "trial_counts": list(TRIAL_COUNTS),
        "expected_max_t_under_null": emax,
        "sd_inflations": list(SD_INFLATIONS),
        "rows": rows,
        "summary": summary,
        "assumptions": [
            "the t-statistics come from the two-point approximation at payoff 1.41 (an upper bound, see section b)",
            "expected maximum of N INDEPENDENT standard-normal t-statistics, Bailey & Lopez de Prado approximation "
            "(1-g) Phi^-1(1-1/N) + g Phi^-1(1-1/(N e)), g = Euler-Mascheroni constant",
            "deflated Sharpe uses the per-trade Sharpe, n = trades, and a cross-trial Sharpe variance of 1/(n-1) "
            "(the value expected if every version had zero true edge); the real dispersion across the ~132 "
            "versions was not supplied",
            "the true number of configurations ever tried is unknown: 132 named versions is a floor for the "
            "number of attempts but the versions are correlated (fewer effective trials) while unrecorded "
            "parameter choices add trials -- hence a range of 132 / 1,000 / 10,000",
            "sd inflation 1.25 / 1.5 = per-trade standard deviation that much larger than the two-point minimum "
            "(wins and losses of varying size); skew 0, kurtosis 3 assumed for those cases",
            "none of this can detect look-ahead, unrealistic fills or accounting errors in the inaccessible system",
        ],
    }


# ============================================================================ (e)
def _delay_sensitivity() -> dict[str, Any]:
    by = {_key(r): r for r in SUPPLIED_ROWS}
    out = []
    for v in ("V128", "V131", "V132"):
        r0, r1, r2 = (by[f"{v} delay{d}"] for d in (0, 1, 2))
        p0, p1, p2 = r0["net_usd"], r1["net_usd"], r2["net_usd"]
        lam = -math.log(p2 / p0) / 2.0
        per_trade = [r["net_usd"] / r["trades"] for r in (r0, r1, r2)]
        out.append({
            "version": v, "net_usd_by_delay": [p0, p1, p2],
            "trades_by_delay": [r0["trades"], r1["trades"], r2["trades"]],
            "net_per_trade_usd_by_delay": per_trade,
            "loss_first_minute_fraction": (p0 - p1) / p0,
            "loss_second_minute_fraction": (p1 - p2) / p0,
            "loss_two_minutes_fraction": (p0 - p2) / p0,
            "average_loss_per_minute_fraction": (p0 - p2) / p0 / 2.0,
            "exponential_half_life_minutes": math.log(2.0) / lam,
            "linear_zero_profit_delay_minutes": p0 / ((p0 - p2) / 2.0),
            "second_minute_costs_more_than_first": (p1 - p2) > (p0 - p1),
            "one_tick_extra_slippage_share_of_net_per_trade": MES_TICK_VALUE_USD / per_trade[0],
            "net_per_trade_in_ticks": per_trade[0] / MES_TICK_VALUE_USD,
        })
    return {
        "rows": out,
        "mean_average_loss_per_minute_fraction": float(np.mean([o["average_loss_per_minute_fraction"] for o in out])),
        "half_life_range_minutes": [min(o["exponential_half_life_minutes"] for o in out),
                                    max(o["exponential_half_life_minutes"] for o in out)],
        "assumptions": [
            "'delay N' = N one-minute bars of extra entry delay (as described by the user)",
            "half-life: profit(d) = profit(0) * exp(-lambda d) fitted through the delay-0 and delay-2 points only",
            "three points cannot establish the shape of the decay; the half-life and the zero-profit delay are "
            "rough extrapolations, not measurements",
            "delay also removes trades (fewer completed trades at longer delay), so part of the loss is missed "
            "trades rather than worse prices",
        ],
    }


# ============================================================================ (f)
def _log_growth(p: float, payoff: float, f: float) -> float:
    """Expected log growth per trade risking fraction f of equity: p ln(1 + payoff f) + (1-p) ln(1 - f)."""
    return p * math.log1p(payoff * f) + (1.0 - p) * math.log1p(-f)


def _win_rate_for_growth(g: float, payoff: float, f: float) -> float:
    return (g - math.log1p(-f)) / (math.log1p(payoff * f) - math.log1p(-f))


def _target_mathematics(arith: dict[str, Any]) -> dict[str, Any]:
    multiple = TARGET_END_USD / TARGET_START_USD
    g_req = math.log(multiple) / TARGET_TRADES
    per_trade = (TARGET_END_USD / TARGET_START_USD) ** (1.0 / TARGET_TRADES) - 1.0
    exp_r = TARGET_WIN_RATE * TARGET_PAYOFF - (1.0 - TARGET_WIN_RATE)
    growth = []
    for f in (0.0025, 0.005, 0.01, 0.02):
        g = _log_growth(TARGET_WIN_RATE, TARGET_PAYOFF, f)
        growth.append({
            "risk_fraction": f, "log_growth_per_trade": g, "geometric_return_per_trade": math.expm1(g),
            "ratio_to_required_growth": g / g_req,
            "trades_to_reach_target": math.log(multiple) / g,
            "log10_equity_multiple_after_120k_trades": TARGET_TRADES * g / math.log(10.0),
            "win_rate_sufficient_for_equity_goal_at_payoff_3": _win_rate_for_growth(g_req, TARGET_PAYOFF, f),
            "win_rate_sufficient_for_equity_goal_at_payoff_1.41": _win_rate_for_growth(g_req, SUPPLIED_PAYOFF_RATIO, f),
        })
    # breakeven after costs at payoff 1.41 under both readings of "payoff"
    be_net = 1.0 / (1.0 + SUPPLIED_PAYOFF_RATIO)
    gross_reading = []
    for r in arith["rows"]:
        p = r["win_rate"]
        mu_g = r["implied_gross_usd"] / r["trades"]
        lg = mu_g / (SUPPLIED_PAYOFF_RATIO * p - (1.0 - p))
        wg = SUPPLIED_PAYOFF_RATIO * lg
        c = SUPPLIED_ROUND_TRIP_COST_USD
        gross_reading.append({"key": r["key"], "implied_gross_avg_win_usd": wg, "implied_gross_avg_loss_usd": lg,
                              "breakeven_win_rate_after_costs": (lg + c) / (wg + lg),
                              "net_payoff_after_costs": (wg - c) / (lg + c)})
    win_rates = (0.25, 0.30, 0.40, 0.4149, 0.50, 0.55, 0.58, 0.60, 0.75)
    payoffs = (0.5, 0.724, 1.0, 1.41, 2.0, 3.0)
    grid = [{"win_rate": p, "expectancy_by_payoff": {f"{r:g}": p * r - (1.0 - p) for r in payoffs}} for p in win_rates]
    targets = (0.0, 0.1, 0.25, 0.5, 1.0, 2.0)
    needed = [{"win_rate": p, "payoff_needed_by_expectancy": {f"{e:g}": (e + (1.0 - p)) / p for e in targets}}
              for p in (0.30, 0.40, 0.50, 0.58, 0.60, 0.75)]
    lo58, hi58 = wilson_interval(int(round(OTHER_BOT_WIN_RATE * OTHER_BOT_TRADES)), OTHER_BOT_TRADES)
    return {
        "breakeven_win_rate_formula": "p_breakeven = 1 / (1 + R), R = average win / average loss (both after costs)",
        "breakeven_win_rate_at_payoff_3": 1.0 / (1.0 + TARGET_PAYOFF),
        "breakeven_win_rate_at_payoff_1.41_net": be_net,
        "breakeven_at_payoff_1.41_if_ratio_is_before_costs": gross_reading,
        "random_walk_prob_plus3R_before_minus1R": 1.0 / (1.0 + TARGET_PAYOFF),
        "random_walk_note": ("For a driftless random walk (a fair game) the chance of gaining +aR before losing "
                             "-bR is b / (a + b) = 1/4 for a = 3, b = 1: a 3:1 bracket with no edge wins 25% of "
                             "the time and earns exactly nothing before costs"),
        "target_expectancy_R_per_trade": exp_r,
        "kelly_fraction_at_target": TARGET_WIN_RATE - (1.0 - TARGET_WIN_RATE) / TARGET_PAYOFF,
        "equity_goal": {
            "start_usd": TARGET_START_USD, "end_usd": TARGET_END_USD, "trades": TARGET_TRADES,
            "multiple": multiple,
            "required_geometric_return_per_trade": per_trade,
            "required_geometric_return_per_trade_pct": per_trade * 100.0,
            "required_log_growth_per_trade": g_req,
            "verified_expression": "(500000/10000)**(1/120000) - 1",
        },
        "growth_if_target_hit_rate_were_real": growth,
        "win_rate_expectancy_grid": {"payoffs": list(payoffs), "rows": grid,
                                     "unit": "expectancy per trade in units of the average loss: p*R - (1-p)"},
        "payoff_needed_grid": {"expectancies": list(targets), "rows": needed,
                               "unit": "payoff R needed so that p*R - (1-p) equals the stated expectancy"},
        "the_58_percent_bot": {
            "win_rate": OTHER_BOT_WIN_RATE, "trades": OTHER_BOT_TRADES,
            "wilson95": [lo58, hi58],
            "breakeven_payoff": (1.0 - OTHER_BOT_WIN_RATE) / OTHER_BOT_WIN_RATE,
            "expectancy_at_payoff_1.41": OTHER_BOT_WIN_RATE * SUPPLIED_PAYOFF_RATIO - (1.0 - OTHER_BOT_WIN_RATE),
            "expectancy_at_payoff_3": OTHER_BOT_WIN_RATE * TARGET_PAYOFF - (1.0 - OTHER_BOT_WIN_RATE),
            "status": STATUS,
        },
        "assumptions": [
            "growth figures use ideal fractional sizing (risking exactly the stated fraction of current equity on "
            "every trade, every win exactly +3R and every loss exactly -1R after costs); real accounts trade "
            "whole contracts with position limits, which slows growth",
            "payoff grids are pure algebra and assume nothing about any market",
        ],
    }


# ============================================================================ (g)
def _feasibility(arith: dict[str, Any], as_of: str) -> dict[str, Any]:
    lo, hi = arith["trades_per_session_range"]
    freq = {"quoted_0.29": 0.29, "lowest_supplied": lo, "highest_supplied": hi}
    at = {k: {"trades_per_session": v, "sessions_needed": TARGET_TRADES / v,
              "years_needed": TARGET_TRADES / v / SESSIONS_PER_YEAR} for k, v in freq.items()}
    weekdays = int(np.busday_count(MES_LAUNCH_DATE, as_of))
    years_listed = weekdays / 260.89
    horizons = []
    for label, years in (("1", 1.0), ("2", 2.0), ("5", 5.0), ("10", 10.0),
                         (f"{years_listed:.1f} (all MES history to date)", years_listed)):
        per_session = TARGET_TRADES / (years * SESSIONS_PER_YEAR)
        horizons.append({"label": label, "years": years, "trades_per_session_needed": per_session,
                         "minutes_between_trades_rth_only": RTH_MINUTES / per_session,
                         "minutes_between_trades_full_globex": GLOBEX_MINUTES / per_session})
    return {
        "target_trades": TARGET_TRADES,
        "at_supplied_frequency": at,
        "mes_launch_date": MES_LAUNCH_DATE,
        "mes_launch_note": "KNOWN FACT TO VERIFY: CME listed Micro E-mini S&P 500 (MES) futures on 6 May 2019",
        "as_of": as_of,
        "weekdays_since_launch": weekdays,
        "years_since_launch": years_listed,
        "trades_possible_in_all_mes_history_at_0.29": weekdays * 0.29,
        "share_of_target_possible_in_all_mes_history": weekdays * 0.29 / TARGET_TRADES,
        "frequency_needed": horizons,
        "cost_of_120k_round_trips_one_contract_usd": TARGET_TRADES * SUPPLIED_ROUND_TRIP_COST_USD,
        "profit_target_usd": TARGET_END_USD - TARGET_START_USD,
        "assumptions": [
            f"{SESSIONS_PER_YEAR} sessions per year",
            "weekdays since launch are counted without removing exchange holidays (slightly too many)",
            "one position at a time; 'minutes between trades' is the average spacing of entries",
            f"cost figure assumes ONE contract per trade at the supplied ${SUPPLIED_ROUND_TRIP_COST_USD:.2f} round trip",
        ],
    }


# ============================================================================ (h)
def _sample_sizes(sizes: dict[str, Any]) -> dict[str, Any]:
    cases = []
    for p0, p1 in ((0.58, 0.75), (0.58, 0.60)):
        for power in (0.80, 0.95):
            cases.append({
                "from": p0, "to": p1, "alpha_two_sided": 0.05, "power": power,
                "one_sample_trades": required_sample_size(p0, p1, 0.05, power),
                "two_sample_trades_per_system": required_sample_size_two_sample(p0, p1, 0.05, power),
            })
    upper = max(r["wilson95_hi"] for r in sizes["rows"])
    return {
        "cases": cases,
        "highest_wilson_upper_bound_among_supplied_rows": upper,
        "supplied_rows_already_exclude_75pct": upper < TARGET_WIN_RATE,
        "assumptions": [
            "one-sample: is ONE system's true win rate the first value or the second? normal approximation",
            "two-sample: comparing TWO independent systems, equal numbers of trades each",
            "significance 5% two-sided; power 80% and 95% both shown",
            "INDEPENDENT trades; clustered or overlapping trades need more",
        ],
    }


# ============================================================================ assembly
def audit_supplied_benchmarks(as_of: str = "2026-12-18") -> dict[str, Any]:
    """Return the complete audit as a JSON-serialisable dict (deterministic for a given ``as_of``)."""
    arith = _arithmetic()
    sizes = _implied_sizes()
    comparison = _winrate_comparison()
    mt = _multiple_testing(sizes)
    delay = _delay_sensitivity()
    target = _target_mathematics(arith)
    feas = _feasibility(arith, as_of)
    samp = _sample_sizes(sizes)
    audit = {
        "title": "Audit of user-supplied benchmark numbers (V128 / V131 / V132)",
        "status": STATUS,
        "category": "supplied_unverified",
        "banner": PRELIMINARY_TEXT,
        "as_of": as_of,
        "disclaimer": ("Every benchmark figure was supplied by the user from a previous system that cannot be "
                       "accessed or re-run. Nothing below is a result produced or verified by MES One."),
        "supplied": {
            "rows": [dict(r) for r in SUPPLIED_ROWS],
            "round_trip_cost_usd": SUPPLIED_ROUND_TRIP_COST_USD,
            "sessions": SUPPLIED_SESSIONS, "model_versions": SUPPLIED_MODEL_VERSIONS,
            "payoff_ratio_sometimes": SUPPLIED_PAYOFF_RATIO,
            "target": {"win_rate": TARGET_WIN_RATE, "reward_to_risk": TARGET_PAYOFF, "start_usd": TARGET_START_USD,
                       "end_usd": TARGET_END_USD, "trades": TARGET_TRADES},
            "other_bot": {"win_rate": OTHER_BOT_WIN_RATE, "trades": OTHER_BOT_TRADES},
        },
        "a_arithmetic": arith,
        "b_implied_trade_sizes": sizes,
        "c_winrate_comparison": comparison,
        "d_multiple_testing": mt,
        "e_delay_sensitivity": delay,
        "f_target_mathematics": target,
        "g_feasibility_120k": feas,
        "h_sample_sizes": samp,
    }
    audit["conclusions"] = _conclusions(audit)
    return json.loads(json.dumps(audit, allow_nan=False))


def _conclusions(a: dict[str, Any]) -> list[str]:
    ar, sz, cmp_, mt = a["a_arithmetic"], a["b_implied_trade_sizes"], a["c_winrate_comparison"], a["d_multiple_testing"]
    dl, tg, fe, ss = a["e_delay_sensitivity"], a["f_target_mathematics"], a["g_feasibility_120k"], a["h_sample_sizes"]
    wr = [r["win_rate"] for r in ar["rows"]]
    ts = [r["naive_t_stat"] for r in sz["rows"]]
    n_rows = len(sz["rows"])
    s = mt["summary"]
    out = [
        f"Arithmetic: the supplied figures are internally consistent (wins never exceed trades; every net figure "
        f"plus ${SUPPLIED_ROUND_TRIP_COST_USD:.0f} per trade is a whole number of MES ticks at one contract). "
        f"Consistency is not verification: the numbers remain {STATUS}.",
        f"Win rates are {min(wr):.1%} to {max(wr):.1%}, nowhere near the 75% target; the highest 95% upper bound "
        f"among the nine rows is {ss['highest_wilson_upper_bound_among_supplied_rows']:.1%}.",
        f"The V128 vs V132 win-rate gap at delay 1 ({cmp_['headline']['p1']:.2%} vs {cmp_['headline']['p2']:.2%}) "
        f"has z = {cmp_['headline']['z']:.2f}, p = {cmp_['headline']['p_value']:.2f}: no detectable difference. "
        f"About {cmp_['trades_per_system_needed_to_detect_this_gap']:,} independent trades per version would be "
        f"needed to detect a gap that small.",
        f"Taken alone and under the stated approximation, each row's profit looks statistically positive "
        f"(naive t between {min(ts):.1f} and {max(ts):.1f}). After allowing for the search over many versions the "
        f"answer depends on assumptions that cannot be checked. Number of the {n_rows} rows that keep a "
        f"deflated-Sharpe probability of at least 95%: under the most favourable assumption about trade "
        f"variability, {s['132']['1']['rows_with_dsr_at_least_0.95']} if exactly 132 independent versions were "
        f"tried, {s['1000']['1']['rows_with_dsr_at_least_0.95']} if 1,000 and "
        f"{s['10000']['1']['rows_with_dsr_at_least_0.95']} if 10,000; if real per-trade variability is 1.5x the "
        f"theoretical minimum, {s['132']['1.5']['rows_with_dsr_at_least_0.95']}, "
        f"{s['1000']['1.5']['rows_with_dsr_at_least_0.95']} and {s['10000']['1.5']['rows_with_dsr_at_least_0.95']}. "
        f"In plain words: the supplied results are not obviously luck, and they are not established either. "
        f"The evidence that survives is suggestive at best and rests on favourable assumptions; it is a reason "
        f"to test on unseen data, not proof of an edge.",
        f"Delay: each minute of entry delay removed on average "
        f"{dl['mean_average_loss_per_minute_fraction']:.0%} of the delay-0 profit (rough half-life "
        f"{dl['half_life_range_minutes'][0]:.0f}-{dl['half_life_range_minutes'][1]:.0f} minutes, from three points "
        f"only). If the edge is real it is short-lived and sensitive to execution speed and slippage.",
        f"Targets: a 3:1 bracket breaks even at a 25% win rate, and with no edge it wins 25% of the time. A true "
        f"75% win rate at a realised 3:1 would be +{tg['target_expectancy_R_per_trade']:.0f}R per trade; the equity "
        f"goal ($10k to $500k in 120,000 trades) needs only "
        f"{tg['equity_goal']['required_geometric_return_per_trade_pct']:.5f}% per trade. The win-rate target "
        f"implies growth roughly {min(g['ratio_to_required_growth'] for g in tg['growth_if_target_hit_rate_were_real']):,.0f} "
        f"to {max(g['ratio_to_required_growth'] for g in tg['growth_if_target_hit_rate_were_real']):,.0f} times faster "
        f"than the money target needs (for 0.25% to 2% risk per trade): the two halves of the target do not "
        f"describe the same system.",
        f"A win rate alone (58%, 75% or any other) says nothing about profit. At 58% the breakeven payoff is "
        f"{tg['the_58_percent_bot']['breakeven_payoff']:.2f}; below that a 58% bot loses money, above it it makes "
        f"money. With 100,000 trades the 58% figure is measured to about +/-0.3 points, so more trades will not "
        f"move it: it is that system's hit rate, not a stage on the way to 75%.",
        f"120,000 genuine out-of-sample trades are not reachable at the supplied frequency: at 0.29 trades per "
        f"session it takes about {fe['at_supplied_frequency']['quoted_0.29']['sessions_needed']:,.0f} sessions "
        f"(~{fe['at_supplied_frequency']['quoted_0.29']['years_needed']:,.0f} years); MES has existed for about "
        f"{fe['years_since_launch']:.1f} years. Telling 58% from 75% needs only about "
        f"{ss['cases'][0]['one_sample_trades']} independent trades; telling 58% from 60% needs about "
        f"{ss['cases'][2]['one_sample_trades']:,}.",
    ]
    return out


# ============================================================================ markdown
def _usd(v: float) -> str:
    return f"${v:,.2f}"


def _table(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines)


def _assume(items: list[str]) -> str:
    return "Assumptions:\n\n" + "\n".join(f"- {x}" for x in items)


def render_markdown(a: dict[str, Any]) -> str:
    """Plain-language report generated ONLY from the audit dict (no hand-typed results)."""
    ar, sz, cp, mt = a["a_arithmetic"], a["b_implied_trade_sizes"], a["c_winrate_comparison"], a["d_multiple_testing"]
    dl, tg, fe, ss = a["e_delay_sensitivity"], a["f_target_mathematics"], a["g_feasibility_120k"], a["h_sample_sizes"]
    sup = a["supplied"]
    p: list[str] = []
    p.append(f"# {a['title']}\n")
    p.append(f"**Status of every benchmark number in this document: {a['status'].upper()}.**\n")
    p.append(f"**{a['banner']}**\n")
    p.append(a["disclaimer"] + " The audit asks one question only: *if these numbers are taken at face value, "
             "what do they and the stated targets mathematically imply?* It does not confirm that the previous "
             "system worked, and it does not show that it did not.\n")
    p.append(f"Supplied context: ${sup['round_trip_cost_usd']:.2f} round-trip cost per trade, about "
             f"{sup['sessions']} historical sessions re-used across about {sup['model_versions']} model versions, "
             f"a realised payoff ratio that was 'sometimes only about {sup['payoff_ratio_sometimes']}' despite a "
             f"planned 3:1, and a target of a {sup['target']['win_rate']:.0%} win rate at 3:1 growing "
             f"${sup['target']['start_usd']:,.0f} into ${sup['target']['end_usd']:,.0f} over "
             f"{sup['target']['trades']:,} trades. Audit date: {a['as_of']}.\n")

    p.append("## Summary in plain words\n")
    p.append("\n".join(f"{i}. {c}" for i, c in enumerate(a["conclusions"], 1)) + "\n")

    # (a)
    p.append("## (a) Do the numbers add up?\n")
    p.append(_table(
        ["Run", "Trades", "Wins", "Win rate", "Net", "Net / trade", "Trades / session", "Marked DD", "Costs as share of gross"],
        [[r["key"], str(r["trades"]), str(r["wins"]), f"{r['win_rate']:.2%}", _usd(r["net_usd"]),
          _usd(r["net_per_trade_usd"]), f"{r['trades_per_session']:.3f}", _usd(r["marked_dd_usd"]),
          f"{r['cost_share_of_gross']:.0%}"] for r in ar["rows"]]) + "\n")
    lo, hi = ar["trades_per_session_range"]
    p.append(f"- Wins never exceed trades: **{'yes' if ar['all_wins_not_above_trades'] else 'NO'}**.\n"
             f"- The win rates quoted alongside the numbers (57.58% and 57.98%) are the delay-1 rows of V128 and "
             f"V132 and recompute correctly: **{'yes' if all(ar['quoted_win_rates_match'].values()) else 'NO'}**.\n"
             f"- Net plus $7 per trade is a whole number of $1.25 ticks in every row: "
             f"**{'yes' if ar['all_gross_whole_ticks_at_one_contract'] else 'NO'}** (consistent with one MES "
             f"contract per trade; this is a plausibility check, not proof).\n"
             f"- Trades per session range from {lo:.2f} to {hi:.2f} (the quoted 0.29 matches V128).\n"
             f"- Costs take between {min(r['cost_share_of_gross'] for r in ar['rows']):.0%} and "
             f"{max(r['cost_share_of_gross'] for r in ar['rows']):.0%} of the gross profit.\n")
    obs = ar["observations"]
    if obs["delay1_has_more_wins_than_delay0_in_every_version"] and obs["delay1_has_less_net_than_delay0_in_every_version"]:
        p.append("Two things worth knowing about, neither of which is an arithmetic error:\n\n"
                 "- In all three versions the one-minute-delayed run has **more wins but less profit** than the "
                 "undelayed run. So within these numbers, win rate and profit move in opposite directions. "
                 "Why cannot be determined from the supplied figures.\n"
                 + (f"- Some marked drawdowns are identical across versions ("
                    + "; ".join(f"{x} = {y}" for x, y in obs["identical_marked_drawdowns"])
                    + "), which suggests the versions share many of the same trades.\n"
                    if obs["identical_marked_drawdowns"] else ""))
    p.append(f"By the project's official rule (wins divided by 120,000) the best row scores "
             f"{max(r['official_120k']['official_winrate'] for r in ar['rows']):.3%}; every row is "
             f"{PRELIMINARY_TEXT}.\n")
    p.append(_assume(ar["assumptions"]) + "\n")

    # (b)
    p.append("## (b) What the average win and loss would have to be\n")
    p.append(f"The supplied data give only totals. To say anything about reliability we need the size of a "
             f"typical win and loss. Using the supplied payoff ratio of {sz['payoff_assumed']} and pretending "
             f"every win is the same size and every loss is the same size (the 'two-point approximation'), the "
             f"net-per-trade figure pins both down:\n")
    p.append(_table(
        ["Run", "Win rate (95% range)", "Implied avg win", "Implied avg loss", "Implied SD / trade", "Naive t", "DD in avg losses"],
        [[r["key"], f"{r['win_rate']:.1%} ({r['wilson95_lo']:.1%}-{r['wilson95_hi']:.1%})",
          _usd(r["implied_avg_win_usd"]), _usd(r["implied_avg_loss_usd"]), _usd(r["implied_sd_per_trade_usd"]),
          f"{r['naive_t_stat']:.2f}", f"{r['marked_dd_in_avg_losses']:.1f}"] for r in sz["rows"]]) + "\n")
    p.append("How to read this: the 'naive t' measures how many standard errors the average profit sits above "
             "zero. Above about 2 is conventionally 'unlikely to be luck' **for a single test chosen in "
             "advance**. These values look comfortable, but (1) they are an upper bound, because real wins and "
             "losses vary in size, which raises the variability; (2) they treat trades as independent; and "
             "(3) they ignore that these versions were picked from many attempts, which section (d) addresses. "
             "The '95% range' is the Wilson interval for the win rate. The implied sizes differ a lot between "
             "rows of the same version because one payoff ratio (1.41) was applied to all of them; the real "
             "ratio almost certainly differed from run to run, which is one more reason to treat this table as "
             "an illustration of scale rather than a reconstruction.\n")
    p.append(_assume(sz["assumptions"]) + "\n")

    # (c)
    h = cp["headline"]
    p.append("## (c) Is V132's win rate better than V128's?\n")
    p.append(f"At delay 1 the win rates are {h['p1']:.2%} (V128, {h['n1']} trades) and {h['p2']:.2%} "
             f"(V132, {h['n2']} trades), a gap of {h['difference']:.2%}. With samples this small the sampling "
             f"error of that gap is about {h['se']:.1%} - roughly ten times the gap itself. The two-proportion "
             f"test gives z = {h['z']:.2f}, p = {h['p_value']:.2f}: a difference this small or larger would "
             f"appear {h['p_value']:.0%} of the time between two identical systems. Across all nine same-delay "
             f"pairs the smallest p-value is {cp['smallest_p_value']:.2f}; none is close to significant.\n")
    p.append(f"Detecting a true gap of that size would take about "
             f"**{cp['trades_per_system_needed_to_detect_this_gap']:,} independent trades per version**. "
             f"The versions also ran on the same sessions and share most trades, so they are not independent "
             f"samples at all; the honest reading is that their win rates cannot be told apart.\n")
    p.append(_assume(cp["assumptions"]) + "\n")

    # (d)
    p.append("## (d) Allowing for the 132+ versions that were tried\n")
    p.append("When many versions are tested on the same data, the best one looks good partly by luck. If none "
             "of the versions had any real edge, the best t-statistic would still be expected to reach:\n")
    p.append(_table(["Independent versions tried", "Best t-statistic expected from luck alone"],
                    [[f"{int(k):,}", f"{v:.2f}"] for k, v in mt["expected_max_t_under_null"].items()]) + "\n")
    p.append("The 'deflated Sharpe' probability below is the chance that the true edge is positive after "
             "subtracting that luck allowance. 95% is the conventional bar; 50% means a coin flip. The first "
             "three columns use the most favourable variability assumption; the last three assume real "
             "per-trade variability is 1.5 times larger.\n")
    hdr = ["Run", "Naive t"] + [f"{n:,} trials" for n in mt["trial_counts"]] + [f"{n:,} trials (1.5x SD)" for n in mt["trial_counts"]]
    body = []
    for r in mt["rows"]:
        body.append([r["key"], f"{r['naive_t_stat']:.2f}"]
                    + [f"{r['by_trials'][str(n)]['deflated_sharpe_by_sd_inflation']['1']:.0%}" for n in mt["trial_counts"]]
                    + [f"{r['by_trials'][str(n)]['deflated_sharpe_by_sd_inflation']['1.5']:.0%}" for n in mt["trial_counts"]])
    p.append(_table(hdr, body) + "\n")
    p.append("**How much evidence survives:** " + a["conclusions"][3] + "\n")
    p.append("Why a range of trial counts: 132 named versions is the minimum number of attempts. The versions "
             "are related to each other, which makes the effective number smaller; every threshold, filter and "
             "parameter that was adjusted along the way without being given a version number makes it larger. "
             "The true figure cannot be recovered from the supplied numbers. This adjustment also only deals "
             "with luck in selection; it cannot detect a backtest that used information it should not have had "
             "or assumed fills it could not have got.\n")
    p.append(_assume(mt["assumptions"]) + "\n")

    # (e)
    p.append("## (e) What the entry-delay results say\n")
    p.append(_table(
        ["Version", "Net at delay 0 / 1 / 2 min", "Lost in 1st minute", "Lost in 2nd minute", "Average per minute",
         "Rough half-life", "One extra tick of slippage"],
        [[r["version"], " / ".join(_usd(v) for v in r["net_usd_by_delay"]), f"{r['loss_first_minute_fraction']:.1%}",
          f"{r['loss_second_minute_fraction']:.1%}", f"{r['average_loss_per_minute_fraction']:.1%}",
          f"{r['exponential_half_life_minutes']:.1f} min",
          f"-{r['one_tick_extra_slippage_share_of_net_per_trade']:.0%} of net/trade"] for r in dl["rows"]]) + "\n")
    p.append(f"Each minute of delay cost on average about **{dl['mean_average_loss_per_minute_fraction']:.0%} "
             f"of the delay-0 profit**, and in every version the second minute cost more than the first. If "
             f"the decay continued at the same proportional rate, half the profit would be gone after roughly "
             f"{dl['half_life_range_minutes'][0]:.0f} to {dl['half_life_range_minutes'][1]:.0f} minutes. "
             f"That is an extrapolation from three points, not a measurement. What it implies, if the edge is "
             f"real: the signal is short-lived, results depend heavily on getting filled in the first minute "
             f"at the assumed price, and the average net profit per trade "
             f"(about {dl['rows'][0]['net_per_trade_in_ticks']:.0f} ticks) leaves limited room for extra "
             f"slippage.\n")
    p.append(_assume(dl["assumptions"]) + "\n")

    # (f)
    eg = tg["equity_goal"]
    p.append("## (f) The mathematics of the targets\n")
    p.append(f"**Breakeven.** With average win = R times average loss, a system breaks even when its win rate "
             f"is 1 / (1 + R). For R = 3 that is {tg['breakeven_win_rate_at_payoff_3']:.0%}; for R = 1.41 it is "
             f"{tg['breakeven_win_rate_at_payoff_1.41_net']:.1%}.\n")
    p.append(f"**No-edge baseline.** {tg['random_walk_note']}. A 3:1 bracket therefore starts "
             f"from 25%, not 50%. Every percentage point above 25% (at a genuinely realised 3:1, after costs) "
             f"is edge.\n")
    p.append(f"**What 75% at 3:1 would mean.** Expectancy = 0.75 x 3 - 0.25 x 1 = "
             f"+{tg['target_expectancy_R_per_trade']:.0f}R per trade: on average every trade would earn twice "
             f"the amount risked. Compare that with what the money goal needs:\n")
    p.append(f"- $10,000 to $500,000 is a {eg['multiple']:.0f}-fold increase. Over 120,000 trades that needs "
             f"(500000/10000)^(1/120000) - 1 = **{eg['required_geometric_return_per_trade_pct']:.5f}% per trade**.\n"
             + "\n".join(
                 f"- Risking {g['risk_fraction']:.2%} of the account per trade, a real 75% / 3:1 system would grow "
                 f"{g['geometric_return_per_trade']:.3%} per trade - about {g['ratio_to_required_growth']:,.0f} times "
                 f"the required rate - and reach the goal in about {g['trades_to_reach_target']:,.0f} trades, not 120,000."
                 for g in tg["growth_if_target_hit_rate_were_real"]) + "\n")
    g1 = next(g for g in tg["growth_if_target_hit_rate_were_real"] if g["risk_fraction"] == 0.01)
    p.append(f"Turned around: at 1% risk per trade the money goal over 120,000 trades needs a win rate of only "
             f"about **{g1['win_rate_sufficient_for_equity_goal_at_payoff_3']:.2%} at a true 3:1** (breakeven is "
             f"25%), or about {g1['win_rate_sufficient_for_equity_goal_at_payoff_1.41']:.2%} at a payoff of 1.41 "
             f"(breakeven {tg['breakeven_win_rate_at_payoff_1.41_net']:.2%}). The 75% win-rate target and the "
             f"$500,000 target are not the same goal: the first is far more demanding than the second. A "
             f"sustained 75% hit rate on true 3:1 brackets would be an extraordinary result; if a simulation "
             f"ever shows it, the first assumption should be an error in the simulation until unseen data "
             f"confirms it.\n")
    gr = tg["breakeven_at_payoff_1.41_if_ratio_is_before_costs"]
    p.append(f"**Breakeven at a payoff of 1.41 after costs.** If the 1.41 ratio was measured on net results "
             f"(after the $7), breakeven is {tg['breakeven_win_rate_at_payoff_1.41_net']:.1%}. If it was measured "
             f"before costs, the $7 shrinks each win and enlarges each loss; with the trade sizes implied by "
             f"the supplied rows, breakeven then lies between "
             f"{min(x['breakeven_win_rate_after_costs'] for x in gr):.1%} and "
             f"{max(x['breakeven_win_rate_after_costs'] for x in gr):.1%}. Which reading applies was not "
             f"supplied. Either way the supplied win rates (52-58%) are above breakeven, which is simply "
             f"another way of saying the supplied nets are positive.\n")
    grid = tg["win_rate_expectancy_grid"]
    p.append("**Win rate and payoff only mean something together.** Expected profit per trade, in units of "
             "the average loss, for each combination (negative = losing system):\n")
    p.append(_table(["Win rate"] + [f"Payoff {r:g}" for r in grid["payoffs"]],
                    [[f"{row['win_rate']:.1%}"] + [f"{row['expectancy_by_payoff'][f'{r:g}']:+.2f}" for r in grid["payoffs"]]
                     for row in grid["rows"]]) + "\n")
    need = tg["payoff_needed_grid"]
    p.append("The same relationship the other way round - the payoff ratio a system needs at each win rate to "
             "achieve a given expectancy (again in units of the average loss):\n")
    p.append(_table(["Win rate"] + [f"For {e:+g}" if e else "To break even" for e in need["expectancies"]],
                    [[f"{row['win_rate']:.0%}"] + [f"{row['payoff_needed_by_expectancy'][f'{e:g}']:.2f}" for e in need["expectancies"]]
                     for row in need["rows"]]) + "\n")
    b = tg["the_58_percent_bot"]
    p.append(f"**The bot that is 'stuck at 58% after 100k trades'** ({STATUS}). After {b['trades']:,} trades a "
             f"58% win rate is known to within about {b['wilson95'][0]:.1%}-{b['wilson95'][1]:.1%}. It is not "
             f"'stuck': that is the system's hit rate, and more trades will only confirm it. Whether 58% is "
             f"good or bad depends entirely on the payoff: it loses money below a payoff of "
             f"{b['breakeven_payoff']:.2f}, earns {b['expectancy_at_payoff_1.41']:+.2f} average losses per trade "
             f"at 1.41, and would earn {b['expectancy_at_payoff_3']:+.2f} at a true 3:1. The last figure would "
             f"itself be exceptional, so a 58% win rate reported together with 3:1 brackets deserves a check of "
             f"what the realised payoff actually was. Without the payoff, the costs and whether those trades "
             f"were on unseen data, the number cannot be judged.\n")
    p.append(_assume(tg["assumptions"]) + "\n")

    # (g)
    p.append("## (g) Can 120,000 genuine out-of-sample trades be collected?\n")
    q = fe["at_supplied_frequency"]
    p.append(_table(["Trade frequency", "Trades / session", "Sessions needed", "Years needed"],
                    [[k.replace("_", " "), f"{v['trades_per_session']:.3f}", f"{v['sessions_needed']:,.0f}",
                      f"{v['years_needed']:,.0f}"] for k, v in q.items()]) + "\n")
    p.append(f"MES futures have only existed since {fe['mes_launch_date']} (known fact to verify against CME): "
             f"about {fe['weekdays_since_launch']:,} weekdays, {fe['years_since_launch']:.1f} years, as of "
             f"{fe['as_of']}. At 0.29 trades per session the entire history of the contract would yield about "
             f"{fe['trades_possible_in_all_mes_history_at_0.29']:,.0f} trades, "
             f"{fe['share_of_target_possible_in_all_mes_history']:.2%} of 120,000.\n")
    p.append("Frequency needed to reach 120,000 trades within a given time:\n")
    p.append(_table(["Years", "Trades / session", "Average minutes between entries (09:30-16:00 only)", "(23-hour session)"],
                    [[h_["label"], f"{h_['trades_per_session_needed']:,.1f}", f"{h_['minutes_between_trades_rth_only']:.1f}",
                      f"{h_['minutes_between_trades_full_globex']:.1f}"] for h_ in fe["frequency_needed"]]) + "\n")
    p.append(f"A strategy trading that often is a different strategy from the one in the supplied numbers "
             f"(which trades about once every three sessions), and costs scale with it: 120,000 round trips at "
             f"$7 on one contract cost {_usd(fe['cost_of_120k_round_trips_one_contract_usd'])}, more than the "
             f"{_usd(fe['profit_target_usd'])} profit target itself. Simulated or bootstrapped paths can "
             f"produce 120,000 trade *events*, but they re-use the same historical trades and are not 120,000 "
             f"independent observations.\n")
    p.append(_assume(fe["assumptions"]) + "\n")

    # (h)
    p.append("## (h) How many trades does it take to tell win rates apart?\n")
    p.append(_table(["Question", "Power", "Trades needed (one system vs a fixed value)", "Trades per system (two systems compared)"],
                    [[f"{c['from']:.0%} vs {c['to']:.0%}", f"{c['power']:.0%}", f"{c['one_sample_trades']:,}",
                      f"{c['two_sample_trades_per_system']:,}"] for c in ss["cases"]]) + "\n")
    p.append(f"'Power' is the chance of detecting the difference if it is real; all rows use 5% significance. "
             f"A 75% system is so different from a 58% system that {ss['cases'][0]['one_sample_trades']} to "
             f"{ss['cases'][1]['two_sample_trades_per_system']} independent trades settle the "
             f"question; 120,000 are not needed for that. The supplied rows already do it: the highest upper "
             f"bound on any supplied win rate is {ss['highest_wilson_upper_bound_among_supplied_rows']:.1%}, "
             f"so none of these versions was a 75% system on this data. Small improvements are another matter - "
             f"separating 58% from 60% takes thousands of independent trades, more than the supplied frequency "
             f"could produce in the lifetime of the contract.\n")
    p.append(_assume(ss["assumptions"]) + "\n")

    p.append("## What this audit cannot tell you\n")
    p.append("- Whether the previous system's backtest was free of look-ahead, used realistic fills, or counted "
             "costs correctly. None of its code, trades or data were available.\n"
             "- Whether the supplied figures were in-sample (chosen on the same sessions they are reported on). "
             "With ~132 versions developed on ~800 sessions, at least part of each figure is selection.\n"
             "- Whether an edge exists. The numbers are consistent with a modest real edge and also with a "
             "well-searched absence of one. Only trades on data that played no part in building the system can "
             "separate those.\n")
    return "\n".join(p)


def write_reports(directory: str | os.PathLike[str] = "reports", as_of: str = "2026-12-18") -> dict[str, str]:
    """Compute the audit and write ``benchmark_audit.json`` / ``benchmark_audit.md`` into ``directory``."""
    audit = audit_supplied_benchmarks(as_of)
    os.makedirs(directory, exist_ok=True)
    jpath = os.path.join(directory, "benchmark_audit.json")
    mpath = os.path.join(directory, "benchmark_audit.md")
    with open(jpath, "w", encoding="utf-8") as fh:
        json.dump(audit, fh, indent=2, allow_nan=False)
        fh.write("\n")
    with open(mpath, "w", encoding="utf-8") as fh:
        fh.write(render_markdown(audit))
    return {"json": jpath, "markdown": mpath}


if __name__ == "__main__":      # pragma: no cover
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    print(write_reports(os.path.join(here, "reports")))
