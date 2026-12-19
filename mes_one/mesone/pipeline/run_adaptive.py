"""Cycle 003 runner — executes research/PREREGISTRATION_cycle_003.md.

    python -m mesone.pipeline.run_adaptive            # both streams
    python -m mesone.pipeline.run_adaptive --stream es

Simulation only. Writes reports/cycle_003/results.json; nothing in it is typed in by hand.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import time
from pathlib import Path

import numpy as np

from mesone.audit import audit_backtest
from mesone.core.simulator import simulate_trade
from mesone.core.types import Trade
from mesone.evaluation import stationary_bootstrap_ci
from mesone.evaluation.stats import stationary_bootstrap_indices, wilson_interval
from mesone.learning import GEOMETRIES, AdaptiveLearner, CandidateTable, LearnerConfig, build_candidate_table
from mesone.learning.geometry import config_for, shaped
from mesone.pipeline.context import build_context, standard_profile
from mesone.pipeline.run_cycle import dilate_flat
from mesone.strategies.common import common_for

ROOT = Path(__file__).resolve().parents[2]
NQ_YEARS = list(range(2015, 2022))          # 2022-2025 is sealed and is not loaded
RUNS: dict[str, LearnerConfig] = {
    "V1_profit_first": LearnerConfig(policy="profit_first", scold_factor=2.0),
    "V2_profit_first_no_scolding": LearnerConfig(policy="profit_first", scold_factor=1.0),
    "V3_win_rate_first": LearnerConfig(policy="win_rate_first", scold_factor=2.0),
    "V4_profit_first_shape_only": LearnerConfig(policy="profit_first", scold_factor=2.0, use_features=False),
    "V5_win_rate_first_no_benching": LearnerConfig(policy="win_rate_first", scold_factor=2.0, bench_below=-1e9),
}


def _ci(daily: np.ndarray, seed: int = 0) -> dict:
    if len(daily) < 10:
        return {"mean": float(np.mean(daily)) if len(daily) else None, "lo": None, "hi": None}
    ci = stationary_bootstrap_ci(daily, np.mean, n_boot=4000, mean_block=3.0, seed=seed)
    return {"mean": float(np.mean(daily)), "lo": float(ci["lo"]), "hi": float(ci["hi"])}


def evaluate(t: CandidateTable, rows: np.ndarray, geoms: np.ndarray, eval_days: np.ndarray, tick_usd: float,
             mean_pre_by_geom: np.ndarray) -> dict:
    n = len(rows)
    out: dict = {"trades": int(n), "evaluated_days": int(len(eval_days))}
    if n == 0:
        out.update({"wins": 0, "win_rate": None, "net_usd": 0.0, "note": "the learner took no trades"})
        return out
    y = t.y[rows, geoms]; r = t.r[rows, geoms]; net = t.net_cents[rows, geoms] / 100.0
    pre = t.pre_ticks[rows, geoms]; d = t.day[rows]
    wins = int(y.sum())
    lo, hi = wilson_interval(wins, n)
    gross_win = float(net[net > 0].sum()); gross_loss = float(-net[net <= 0].sum())
    eq = np.cumsum(net)
    dd = float(np.max(np.maximum.accumulate(np.concatenate([[0.0], eq])) - np.concatenate([[0.0], eq])))
    pos = {int(day): i for i, day in enumerate(eval_days)}
    daily_net = np.zeros(len(eval_days)); daily_pre = np.zeros(len(eval_days)); daily_sel = np.zeros(len(eval_days))
    for k in range(n):
        i = pos[int(d[k])]
        daily_net[i] += net[k]; daily_pre[i] += pre[k]; daily_sel[i] += pre[k] - mean_pre_by_geom[geoms[k]]
    by_year: dict[str, dict] = {}
    for yr in sorted({int(x) // 10000 for x in d}):
        m = (d // 10000) == yr
        by_year[str(yr)] = {"trades": int(m.sum()), "win_rate": round(float(y[m].mean()), 4), "net_usd": round(float(net[m].sum()), 2)}
    out.update({
        "wins": wins, "win_rate": wins / n, "win_rate_wilson95": [lo, hi],
        "net_usd": round(float(net.sum()), 2), "expectancy_usd": round(float(net.mean()), 4),
        "mean_r": round(float(r.mean()), 4),
        "profit_before_costs_usd": round(float(pre.sum()) * tick_usd, 2),
        "pre_cost_ticks_per_trade": round(float(pre.mean()), 4),
        "avg_win_usd": round(float(net[net > 0].mean()), 2) if (net > 0).any() else None,
        "avg_loss_usd": round(float(net[net <= 0].mean()), 2) if (net <= 0).any() else None,
        "payoff": (round(float(net[net > 0].mean() / -net[net <= 0].mean()), 4)
                   if (net > 0).any() and (net <= 0).any() and net[net <= 0].mean() < 0 else None),
        "profit_factor": round(gross_win / gross_loss, 4) if gross_loss > 0 else None,
        "max_drawdown_usd": round(dd, 2),
        "trades_per_day": round(n / len(eval_days), 3), "days_with_trades": int((np.bincount([pos[int(x)] for x in d], minlength=len(eval_days)) > 0).sum()),
        "daily_net_usd": _ci(daily_net, 1), "daily_pre_cost_ticks": _ci(daily_pre, 2),
        "selection_effect_pre_cost_ticks_per_day": _ci(daily_sel, 3),
        "shape_mix": {t.geometries[g]: int((geoms == g).sum()) for g in range(len(t.geometries)) if (geoms == g).any()},
        "strategy_mix": {t.strategies[s]: int((t.strategy[rows] == s).sum()) for s in range(len(t.strategies))
                         if (t.strategy[rows] == s).any()},
        "by_year": by_year,
    })
    return out


def _per_day(t: CandidateTable, rows, geoms, eval_days, field: str) -> tuple[np.ndarray, np.ndarray]:
    """Per evaluated day: (sum of `field` over the chosen trades, number of chosen trades)."""
    tot = np.zeros(len(eval_days)); cnt = np.zeros(len(eval_days))
    if len(rows):
        idx = np.searchsorted(eval_days, t.day[rows])
        np.add.at(tot, idx, getattr(t, field)[rows, geoms]); np.add.at(cnt, idx, 1.0)
    return tot, cnt


def paired_intervals(t: CandidateTable, a, b, eval_days, n_boot: int = 4000, mean_block: float = 3.0,
                     seed: int = 11) -> dict:
    """Run A minus run B with the SAME resampled days for both (day-block stationary bootstrap):
    pre-cost ticks per trade, and net USD per day. `a`, `b` are (rows, geoms)."""
    pa, na = _per_day(t, a[0], a[1], eval_days, "pre_ticks"); pb, nb = _per_day(t, b[0], b[1], eval_days, "pre_ticks")
    ca, _ = _per_day(t, a[0], a[1], eval_days, "net_cents"); cb, _ = _per_day(t, b[0], b[1], eval_days, "net_cents")
    if na.sum() == 0 or nb.sum() == 0:
        return {"note": "one of the runs took no trades"}
    ix = stationary_bootstrap_indices(len(eval_days), n_boot, mean_block, np.random.default_rng(seed))
    with np.errstate(invalid="ignore", divide="ignore"):
        per_trade = pa[ix].sum(1) / na[ix].sum(1) - pb[ix].sum(1) / nb[ix].sum(1)
    per_trade = per_trade[np.isfinite(per_trade)]
    daily = ((ca - cb) / 100.0)[ix].mean(1)
    return {"pre_cost_ticks_per_trade_difference": {"estimate": float(pa.sum() / na.sum() - pb.sum() / nb.sum()),
                                                    "lo": float(np.percentile(per_trade, 2.5)),
                                                    "hi": float(np.percentile(per_trade, 97.5))},
            "net_usd_per_day_difference": {"estimate": float((ca - cb).mean() / 100.0),
                                           "lo": float(np.percentile(daily, 2.5)), "hi": float(np.percentile(daily, 97.5))},
            "method": f"day-block stationary bootstrap, {n_boot} resamples, mean block {mean_block} days, same days for both runs"}


def always_take(t: CandidateTable, g: int, first_row: int) -> tuple[np.ndarray, np.ndarray]:
    rows, busy = [], -1
    for i in range(first_row, len(t)):
        if not t.valid[i, g] or t.decision_idx[i] <= busy:
            continue
        rows.append(i); busy = int(t.exit_idx[i, g])
    return np.array(rows, dtype=np.int64), np.full(len(rows), g, dtype=np.int64)


def audit_taken(ctx, t: CandidateTable, rows: np.ndarray, geoms: np.ndarray, base_cfg, ce, ff, geometries=None) -> dict:
    """Re-simulate the chosen trades and have the independent auditor re-derive each from raw bars.

    ``geometries``: the shapes the table was built with (default: the cycle-003 set)."""
    total = {"checked": 0, "failed": 0, "warnings": 0, "mismatch_with_table": 0}
    for g, geom in enumerate(GEOMETRIES if geometries is None else geometries):
        sel = rows[geoms == g]
        if len(sel) == 0:
            continue
        cfg = config_for(base_cfg, geom)
        trades = []
        for i in sel:
            s = t.signals[i]
            tr = simulate_trade(ctx.bars, shaped(s, int(ctx.bars.c[s.decision_idx]), geom), cfg, ctx.inst,
                                can_enter=ce, force_flat=ff)
            if not isinstance(tr, Trade) or tr.net_pnl_cents != int(t.net_cents[i, g]):
                total["mismatch_with_table"] += 1
                continue
            trades.append(tr)
        a = audit_backtest(trades, ctx.bars, cfg, ctx.inst, force_flat=ff, can_enter=ce)
        total["checked"] += int(a["checked"]); total["failed"] += int(a["failed"]); total["warnings"] += len(a["warnings"])
    return total


def load_stream(name: str):
    if name == "nq":
        from mesone.data.hf_nq import load_hf_nq
        bars = load_hf_nq(years=NQ_YEARS)
        ctx = build_context(bars)
        label = "NQ one-minute 2015–2021 with MNQ economics (third-party, unverified). NQ 2022–2025 sealed, not loaded."
    else:
        from mesone.data.hf_es import load_hf_es
        hf = load_hf_es()
        ctx = build_context(hf.bars, known_excluded=hf.excluded)
        label = ("ES one-minute 2020-11 to 2024-02 with MES economics as a PROXY (third-party, unverified). "
                 f"{len(hf.sealed_days)} later days sealed, not loaded.")
    return ctx, label


def run_stream(name: str) -> dict:
    t0 = time.time()
    ctx, label = load_stream(name)
    return run_context(name, ctx, label, t0)


def run_context(name: str, ctx, label: str, t0: float | None = None) -> dict:
    t0 = time.time() if t0 is None else t0
    bars = ctx.bars
    cp = common_for(bars.symbol)
    base = standard_profile(700, 1, min_risk_ticks=cp.min_risk_ticks, max_risk_ticks=cp.max_risk_ticks)
    ff = dilate_flat(ctx.force_flat, bars.ts, base.exit_delay_bars)
    ce = ctx.enter_mask_for(ctx.tradable_days)
    sigs = [s for s in ctx.signals_for(ctx.tradable_days) if s.strategy != "trend_retest"]
    table = build_candidate_table(bars, ctx.feats, sigs, ctx.day, base, ctx.inst, ce, ff)
    print(f"[{name}] bars={len(bars)} days={len(ctx.tradable_days)} candidates={len(table)} "
          f"features={len(table.feature_names)} ({time.time() - t0:.0f}s)", flush=True)

    tick_usd = ctx.inst.tick_value_cents / 100.0
    days = np.unique(table.day)
    burn = LearnerConfig().burn_in_days
    eval_days = days[burn:]
    first_row = int(np.searchsorted(table.day, eval_days[0]))
    post = np.arange(len(table)) >= first_row
    G = len(GEOMETRIES)
    mean_pre = np.array([float(np.nanmean(table.pre_ticks[post & table.valid[:, g], g])) if (post & table.valid[:, g]).any()
                         else 0.0 for g in range(G)])

    frontier = []
    for g, geom in enumerate(GEOMETRIES):
        m = post & table.valid[:, g]
        n = int(m.sum())
        frontier.append({
            "shape": geom.name, "candidates": n,
            "win_rate": round(float(table.y[m, g].mean()), 4) if n else None,
            "no_skill_win_chance": round(float(table.p_noskill[m, g].mean()), 4) if n else None,
            "pre_cost_ticks_per_trade": round(float(table.pre_ticks[m, g].mean()), 4) if n else None,
            "net_usd_per_trade": round(float(table.net_cents[m, g].mean()) / 100.0, 4) if n else None,
            "mean_r": round(float(table.r[m, g].mean()), 4) if n else None,
            "planned_net_rr": round(float(table.planned_rr[m, g].mean()), 4) if n else None,
            "note": "every candidate simulated on its own (overlapping); a description of the shapes, not a tradable book"})

    benchmarks = {}
    for g, geom in enumerate(GEOMETRIES):
        r_, g_ = always_take(table, g, first_row)
        benchmarks[f"always_{geom.name}"] = evaluate(table, r_, g_, eval_days, tick_usd, mean_pre)

    runs, audits, extras, taken = {}, {}, {}, {}
    for run_name, cfg in RUNS.items():
        t1 = time.time()
        res = AdaptiveLearner(table, cfg).run()
        taken[run_name] = (res.taken_row, res.taken_geom)
        ev = evaluate(table, res.taken_row, res.taken_geom, eval_days, tick_usd, mean_pre)
        ev["mean_predicted_win_chance"] = round(float(res.taken_p.mean()), 4) if len(res.taken_p) else None
        ev["praise"] = {"count": res.praise_count, "total_r": round(res.praise_total_r, 2)}
        ev["scolding"] = {"count": res.scold_count, "total_r": round(res.scold_total_r, 2)}
        ev["bench_events"] = {"benched": sum(e["event"] == "benched" for e in res.bench_events),
                              "reinstated": sum(e["event"] == "reinstated" for e in res.bench_events),
                              "first_ten": res.bench_events[:10]}
        ev["arms_benched_at_end"] = sorted(k for k, v in res.arms.items() if v["benched"])
        ev["config"] = dataclasses.asdict(cfg)
        runs[run_name] = ev
        extras[run_name] = {"arms": res.arms, "top_weights": res.top_weights}
        if run_name in ("V1_profit_first", "V3_win_rate_first"):
            audits[run_name] = audit_taken(ctx, table, res.taken_row, res.taken_geom, base, ce, ff)
        print(f"[{name}] {run_name}: trades={ev['trades']} win_rate={ev.get('win_rate')} net=${ev.get('net_usd')} "
              f"({time.time() - t1:.0f}s)", flush=True)

    v1, v4 = runs["V1_profit_first"], runs["V4_profit_first_shape_only"]
    best_wr = max((runs[k] for k in ("V3_win_rate_first", "V5_win_rate_first_no_benching")),
                  key=lambda e: (e["trades"] >= 1000, e.get("win_rate") or 0))
    verdicts = {
        "L1_win_rate_70pct_on_1000_trades": bool(best_wr["trades"] >= 1000 and (best_wr.get("win_rate") or 0) >= 0.70),
        "L2_V1_daily_net_interval_above_zero": bool(v1["trades"] > 0 and (v1["daily_net_usd"]["lo"] or -1) > 0),
        "L3_V1_pre_cost_selection_interval_above_zero": bool(
            v1["trades"] > 0 and (v1["selection_effect_pre_cost_ticks_per_day"]["lo"] or -1) > 0),
        "L4_pre_cost_ticks_per_trade": {"V1_with_features": v1.get("pre_cost_ticks_per_trade"),
                                        "V4_shape_only": v4.get("pre_cost_ticks_per_trade"),
                                        "V1_minus_V4": paired_intervals(table, taken["V1_profit_first"],
                                                                        taken["V4_profit_first_shape_only"], eval_days)},
        "L5_scolding_V1_minus_V2": paired_intervals(table, taken["V1_profit_first"],
                                                    taken["V2_profit_first_no_scolding"], eval_days),
        "L5_scolding": {k: {m: runs[k].get(m) for m in ("trades", "net_usd", "max_drawdown_usd", "win_rate")}
                        for k in ("V1_profit_first", "V2_profit_first_no_scolding")},
    }
    return {"stream": name, "label": label, "symbol": bars.symbol, "tick_usd": tick_usd, "bars": len(bars),
            "tradable_days": len(ctx.tradable_days), "first_day": int(days[0]), "last_day": int(days[-1]),
            "burn_in_days": burn, "evaluated_days": int(len(eval_days)), "candidates": len(table),
            "features": len(table.feature_names), "dataset_hash": ctx.dataset_hash,
            "frontier": frontier, "benchmarks": benchmarks, "runs": runs, "verdicts": verdicts, "audit": audits,
            "learner_internals": extras, "runtime_s": round(time.time() - t0, 1)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stream", choices=("nq", "es", "both"), default="both")
    args = ap.parse_args(argv)
    out_dir = ROOT / "reports" / "cycle_003"
    out_dir.mkdir(parents=True, exist_ok=True)
    streams = ["nq", "es"] if args.stream == "both" else [args.stream]
    results = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cycle": "003",
               "banner": "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE",
               "category": "historical walk-forward simulation (test-then-train); not live, not paper",
               "streams": {s: run_stream(s) for s in streams}}
    if len(streams) == 2:
        a, b = results["streams"]["nq"]["verdicts"], results["streams"]["es"]["verdicts"]
        results["success"] = bool(all(a[k] and b[k] for k in ("L2_V1_daily_net_interval_above_zero",
                                                              "L3_V1_pre_cost_selection_interval_above_zero")))
    path = out_dir / ("results.json" if len(streams) == 2 else f"results_{streams[0]}.json")
    path.write_text(json.dumps(results, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
