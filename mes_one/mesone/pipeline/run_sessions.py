"""Cycle 004 runner — session-aware, news-aware learner at 3:1 (research/PREREGISTRATION_cycle_004.md).

    python -m mesone.pipeline.run_sessions

Round-the-clock simulation in three sessions (Tokyo, London, New York), one position at a time,
3:1 after costs only. Simulation only; writes reports/cycle_004/results.json.
"""
from __future__ import annotations

import dataclasses
import json
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from mesone.evaluation.stats import wilson_interval
from mesone.ingestion.econ_news import DEFAULT_PATH as NEWS_PATH, FEATURES as NEWS_FEATURES, event_features, load_us_events
from mesone.learning import GEOMETRIES, AdaptiveLearner, CandidateTable, LearnerConfig, build_candidate_table
from mesone.pipeline.context import standard_profile
from mesone.pipeline.run_adaptive import always_take, audit_taken, evaluate, load_stream, paired_intervals
from mesone.pipeline.run_cycle import dilate_flat
from mesone.sessions import MODEL_COLUMNS, NAMES, session_frame, session_masks, session_signals
from mesone.strategies.common import common_for

ROOT = Path(__file__).resolve().parents[2]
SHAPE = GEOMETRIES[0]
assert SHAPE.name == "net3.0"
RUNS: dict[str, LearnerConfig] = {
    "S1_learner": LearnerConfig(policy="profit_first", scold_factor=2.0),
    "S2_no_extra_scolding": LearnerConfig(policy="profit_first", scold_factor=1.0),
    "S3_no_news": LearnerConfig(policy="profit_first", scold_factor=2.0),          # news columns removed from its inputs
}


def by_arm(t: CandidateTable, rows: np.ndarray, geoms: np.ndarray, tick_usd: float) -> dict:
    """Result per rule-and-session, e.g. 'noise@NY' — how each session behaves."""
    out = {}
    for s, name in enumerate(t.strategies):
        m = t.strategy[rows] == s
        if not m.any():
            continue
        r, g = rows[m], geoms[m]
        y = t.y[r, g]; net = t.net_cents[r, g] / 100.0; pre = t.pre_ticks[r, g]
        lo, hi = wilson_interval(int(y.sum()), len(r))
        out[name] = {"trades": int(len(r)), "win_rate": round(float(y.mean()), 4), "win_rate_wilson95": [round(lo, 4), round(hi, 4)],
                     "net_usd": round(float(net.sum()), 2), "net_usd_per_trade": round(float(net.mean()), 2),
                     "profit_before_costs_usd": round(float(pre.sum()) * tick_usd, 2),
                     "pre_cost_ticks_per_trade": round(float(pre.mean()), 3)}
    return out


def session_table(frame: pd.DataFrame, bars) -> dict:
    """Measured character of each session: how far and how busily it moves."""
    rng = (bars.h - bars.l).astype(float)
    out = {}
    for k in (0, 1, 2):
        m = frame["sess_code"].to_numpy() == k
        per = pd.DataFrame({"sid": frame["sid"].to_numpy()[m], "h": bars.h[m], "l": bars.l[m]}).groupby("sid").agg(h=("h", "max"), l=("l", "min"))
        out[NAMES[k]] = {"mean_one_minute_range_ticks": round(float(rng[m].mean()), 2),
                         "mean_volume_per_minute": round(float(bars.v[m].mean()), 1),
                         "median_session_range_ticks": round(float((per["h"] - per["l"]).median()), 1)}
    return out


def run_context(name: str, ctx, label: str, events: pd.DataFrame | None) -> dict:
    t0 = time.time()
    bars, inst = ctx.bars, ctx.inst
    frame = session_frame(bars)
    news_ok = events is not None
    if news_ok:
        ev = event_features(frame["day"].to_numpy(), frame["et_minute"].to_numpy(), events)
        frame = pd.concat([frame, ev], axis=1)
    cols = MODEL_COLUMNS + (NEWS_FEATURES if news_ok else [])
    sigs = session_signals(bars, frame, cols)
    cp = common_for(bars.symbol)
    base = standard_profile(700, 1, min_risk_ticks=cp.min_risk_ticks, max_risk_ticks=cp.max_risk_ticks)
    ce, ff = session_masks(bars.ts, bars.bar_seconds)
    day = frame["day"].to_numpy()
    ce = ce & np.isin(day, np.asarray(ctx.tradable_days, dtype=np.int64))     # no entries on roll / broken-data days
    ff = dilate_flat(ff, bars.ts, base.exit_delay_bars)
    table = build_candidate_table(bars, frame, sigs, day, base, inst, ce, ff, geometries=(SHAPE,))
    tick_usd = inst.tick_value_cents / 100.0
    days = np.unique(table.day)
    burn = LearnerConfig().burn_in_days
    eval_days = days[burn:]
    first_row = int(np.searchsorted(table.day, eval_days[0]))
    post = (np.arange(len(table)) >= first_row) & table.valid[:, 0]
    mean_pre = np.array([float(table.pre_ticks[post, 0].mean())])
    print(f"[{name}] bars={len(bars)} signals={len(sigs)} candidates={len(table)} valid={int(table.valid[:, 0].sum())} "
          f"days={len(days)} ({time.time() - t0:.0f}s)", flush=True)

    r_, g_ = always_take(table, 0, first_row)
    bench = evaluate(table, r_, g_, eval_days, tick_usd, mean_pre)
    bench["by_arm"] = by_arm(table, r_, g_, tick_usd)
    every = {}
    for s, sname in enumerate(table.strategies):                                # every valid candidate on its own (overlapping)
        m = post & (table.strategy == s)
        if m.any():
            every[sname] = {"candidates": int(m.sum()), "win_rate": round(float(table.y[m, 0].mean()), 4),
                            "pre_cost_ticks_per_trade": round(float(table.pre_ticks[m, 0].mean()), 3),
                            "net_usd_per_trade": round(float(table.net_cents[m, 0].mean()) / 100.0, 2)}
    out = {"stream": name, "label": label, "symbol": bars.symbol, "tick_usd": tick_usd, "bars": len(bars),
           "first_day": int(days[0]), "last_day": int(days[-1]), "evaluated_days": int(len(eval_days)),
           "signals": len(sigs), "candidates": len(table), "news_features": news_ok,
           "planned_net_rr": round(float(table.planned_rr[post, 0].mean()), 4),
           "no_skill_win_chance": round(float(table.p_noskill[post, 0].mean()), 4),
           "session_character": session_table(frame, bars),
           "every_candidate_by_arm": every, "benchmark_take_everything": bench, "runs": {}, "audit": {}}
    taken = {}
    news_idx = [i for i, c in enumerate(table.feature_names) if c in NEWS_FEATURES]
    for run_name, cfg in RUNS.items():
        t = table
        if run_name == "S3_no_news":
            if not news_idx:
                continue
            keep = [i for i in range(len(table.feature_names)) if i not in news_idx]
            t = dataclasses.replace(table, X=table.X[:, keep], feature_names=[table.feature_names[i] for i in keep])
        res = AdaptiveLearner(t, cfg).run()
        taken[run_name] = (res.taken_row, res.taken_geom)
        e = evaluate(table, res.taken_row, res.taken_geom, eval_days, tick_usd, mean_pre)
        e["by_arm"] = by_arm(table, res.taken_row, res.taken_geom, tick_usd)
        e["mean_predicted_win_chance"] = round(float(res.taken_p.mean()), 4) if len(res.taken_p) else None
        e["praise"] = {"count": res.praise_count, "total_r": round(res.praise_total_r, 2)}
        e["scolding"] = {"count": res.scold_count, "total_r": round(res.scold_total_r, 2)}
        e["bench_events"] = {"benched": sum(x["event"] == "benched" for x in res.bench_events),
                             "reinstated": sum(x["event"] == "reinstated" for x in res.bench_events)}
        e["arms_benched_at_end"] = sorted(k for k, v in res.arms.items() if v["benched"])
        e["top_weights"] = res.top_weights
        out["runs"][run_name] = e
        if run_name == "S1_learner":
            out["audit"][run_name] = audit_taken(SimpleNamespace(bars=bars, inst=inst), table, res.taken_row,
                                                 res.taken_geom, base, ce, ff)
        print(f"[{name}] {run_name}: trades={e['trades']} win_rate={e.get('win_rate')} net=${e.get('net_usd')}", flush=True)
    out["audit"]["benchmark"] = audit_taken(SimpleNamespace(bars=bars, inst=inst), table, r_, g_, base, ce, ff)
    s1 = out["runs"]["S1_learner"]
    out["verdicts"] = {
        "N1_S1_daily_net_interval_above_zero": bool(s1["trades"] > 0 and (s1["daily_net_usd"]["lo"] or -1) > 0),
        "N2_new_entries_pre_cost_interval_above_zero": bool((bench["daily_pre_cost_ticks"]["lo"] or -1) > 0),
        "N3_S1_selection_interval_above_zero": bool(
            s1["trades"] > 0 and (s1["selection_effect_pre_cost_ticks_per_day"]["lo"] or -1) > 0),
        "N4_news_S1_minus_S3": (paired_intervals(table, taken["S1_learner"], taken["S3_no_news"], eval_days)
                                if "S3_no_news" in taken else {"note": "no news features available"}),
        "N5_scolding_S1_minus_S2": paired_intervals(table, taken["S1_learner"], taken["S2_no_extra_scolding"], eval_days),
    }
    out["runtime_s"] = round(time.time() - t0, 1)
    return out


def main() -> int:
    out_dir = ROOT / "reports" / "cycle_004"
    out_dir.mkdir(parents=True, exist_ok=True)
    events = load_us_events(NEWS_PATH) if NEWS_PATH.exists() else None
    results = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cycle": "004",
               "banner": "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE",
               "category": "historical walk-forward simulation (test-then-train); not live, not paper",
               "streams": {}}
    for s in ("nq", "es"):
        ctx, label = load_stream(s)
        results["streams"][s] = run_context(s, ctx, label, events)
    a, b = results["streams"]["nq"]["verdicts"], results["streams"]["es"]["verdicts"]
    results["success"] = bool(a["N1_S1_daily_net_interval_above_zero"] and b["N1_S1_daily_net_interval_above_zero"])
    path = out_dir / "results.json"
    path.write_text(json.dumps(results, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
