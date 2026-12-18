"""Cycle 003b runner — the adaptive learner restricted to the 3:1-after-costs bracket.

    python -m mesone.pipeline.run_adaptive_3to1

Executes the addendum in research/PREREGISTRATION_cycle_003.md. Simulation only.
"""
from __future__ import annotations

import dataclasses
import json
import time
from pathlib import Path

import numpy as np

from mesone.learning import GEOMETRIES, AdaptiveLearner, LearnerConfig, build_candidate_table
from mesone.pipeline.context import standard_profile
from mesone.pipeline.run_adaptive import always_take, audit_taken, evaluate, load_stream
from mesone.pipeline.run_cycle import dilate_flat
from mesone.strategies.common import common_for

ROOT = Path(__file__).resolve().parents[2]
SHAPE = GEOMETRIES[0]
assert SHAPE.name == "net3.0"
RUNS: dict[str, LearnerConfig] = {
    "T1_profit_first": LearnerConfig(policy="profit_first", scold_factor=2.0),
    "T2_win_chance_30": LearnerConfig(policy="win_rate_first", scold_factor=2.0, win_rate_floor=0.30),
    "T3_win_chance_35": LearnerConfig(policy="win_rate_first", scold_factor=2.0, win_rate_floor=0.35),
    "T4_win_chance_40": LearnerConfig(policy="win_rate_first", scold_factor=2.0, win_rate_floor=0.40),
    "T5_win_chance_50": LearnerConfig(policy="win_rate_first", scold_factor=2.0, win_rate_floor=0.50),
}


def run_stream(name: str) -> dict:
    t0 = time.time()
    ctx, label = load_stream(name)
    bars = ctx.bars
    cp = common_for(bars.symbol)
    base = standard_profile(700, 1, min_risk_ticks=cp.min_risk_ticks, max_risk_ticks=cp.max_risk_ticks)
    ff = dilate_flat(ctx.force_flat, bars.ts, base.exit_delay_bars)
    ce = ctx.enter_mask_for(ctx.tradable_days)
    sigs = [s for s in ctx.signals_for(ctx.tradable_days) if s.strategy != "trend_retest"]
    table = build_candidate_table(bars, ctx.feats, sigs, ctx.day, base, ctx.inst, ce, ff, geometries=(SHAPE,))
    tick_usd = ctx.inst.tick_value_cents / 100.0
    days = np.unique(table.day)
    burn = LearnerConfig().burn_in_days
    eval_days = days[burn:]
    first_row = int(np.searchsorted(table.day, eval_days[0]))
    post = (np.arange(len(table)) >= first_row) & table.valid[:, 0]
    mean_pre = np.array([float(table.pre_ticks[post, 0].mean())])
    r_, g_ = always_take(table, 0, first_row)
    out = {"stream": name, "label": label, "symbol": bars.symbol, "shape": SHAPE.name,
           "evaluated_days": int(len(eval_days)), "candidates": len(table),
           "planned_net_rr": round(float(table.planned_rr[post, 0].mean()), 4),
           "no_skill_win_chance": round(float(table.p_noskill[post, 0].mean()), 4),
           "benchmark_take_everything": evaluate(table, r_, g_, eval_days, tick_usd, mean_pre), "runs": {}, "audit": {}}
    for run_name, cfg in RUNS.items():
        res = AdaptiveLearner(table, cfg).run()
        ev = evaluate(table, res.taken_row, res.taken_geom, eval_days, tick_usd, mean_pre)
        ev["mean_predicted_win_chance"] = round(float(res.taken_p.mean()), 4) if len(res.taken_p) else None
        ev["praise"] = {"count": res.praise_count, "total_r": round(res.praise_total_r, 2)}
        ev["scolding"] = {"count": res.scold_count, "total_r": round(res.scold_total_r, 2)}
        ev["benched"] = sum(e["event"] == "benched" for e in res.bench_events)
        ev["config"] = dataclasses.asdict(cfg)
        out["runs"][run_name] = ev
        if run_name == "T1_profit_first":
            out["audit"][run_name] = audit_taken(ctx, table, res.taken_row, res.taken_geom, base, ce, ff)
        print(f"[{name}] {run_name}: trades={ev['trades']} win_rate={ev.get('win_rate')} net=${ev.get('net_usd')}", flush=True)
    t1 = out["runs"]["T1_profit_first"]
    out["verdicts"] = {
        "M1_T1_daily_net_interval_above_zero": bool(t1["trades"] > 0 and (t1["daily_net_usd"]["lo"] or -1) > 0),
        "M2_some_run_wilson_lower_bound_above_25pct_on_300_trades": bool(any(
            e["trades"] >= 300 and e["win_rate_wilson95"][0] > 0.25 for e in out["runs"].values())),
        "M3_win_rate_by_floor": {k: (e["trades"], e.get("win_rate")) for k, e in out["runs"].items() if k != "T1_profit_first"},
    }
    out["runtime_s"] = round(time.time() - t0, 1)
    return out


def main() -> int:
    out_dir = ROOT / "reports" / "cycle_003"
    results = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cycle": "003b",
               "banner": "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE",
               "category": "historical walk-forward simulation (test-then-train); not live, not paper",
               "streams": {s: run_stream(s) for s in ("nq", "es")}}
    a, b = results["streams"]["nq"]["verdicts"], results["streams"]["es"]["verdicts"]
    results["success"] = bool(a["M1_T1_daily_net_interval_above_zero"] and b["M1_T1_daily_net_interval_above_zero"])
    results["M2_both_streams"] = bool(a["M2_some_run_wilson_lower_bound_above_25pct_on_300_trades"]
                                      and b["M2_some_run_wilson_lower_bound_above_25pct_on_300_trades"])
    path = out_dir / "results_3to1.json"
    path.write_text(json.dumps(results, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
