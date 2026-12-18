"""Cycle 006 runner — overnight premium with a stop and a 3:1 target.

    python -m mesone.pipeline.run_night            # run 1: NQ 2015-2025 and ES (research/PREREGISTRATION_cycle_006.md)

Simulation only.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from mesone.ingestion.econ_news import DEFAULT_PATH as NEWS_PATH, FEATURES as NEWS_FEATURES, event_features, load_us_events
from mesone.learning import GEOMETRIES, AdaptiveLearner, LearnerConfig, build_candidate_table
from mesone.pipeline.context import build_context, standard_profile
from mesone.pipeline.run_adaptive import audit_taken, evaluate, load_stream
from mesone.pipeline.run_cycle import dilate_flat
from mesone.pipeline.run_sessions import by_arm
from mesone.sessions import MODEL_COLUMNS, session_frame
from mesone.sessions.night import hold_masks, hold_signals

ROOT = Path(__file__).resolve().parents[2]
SHAPE = GEOMETRIES[0]
BURN_DAYS = 60
SCHEDULE_FEATURES = ["ev_fomc_day", "ev_day_before_fomc", "ev_cpi_day", "ev_nfp_day", "ev_n_high_today"]
KEEP = ("trades", "wins", "win_rate", "win_rate_wilson95", "net_usd", "expectancy_usd", "profit_before_costs_usd",
        "avg_win_usd", "avg_loss_usd", "payoff", "profit_factor", "max_drawdown_usd", "trades_per_day",
        "daily_net_usd", "by_year")


def profile():
    return standard_profile(700, 1, min_risk_ticks=8, max_risk_ticks=10**6, max_hold_bars=5000)


def book(t, rows: np.ndarray, eval_days: np.ndarray, tick_usd: float, bars) -> dict:
    """Metrics of a set of taken trades (shape 0), plus how they ended and what they risked."""
    g = np.zeros(len(rows), dtype=np.int64)
    e = evaluate(t, rows, g, eval_days, tick_usd, np.array([0.0]))
    out = {k: e.get(k) for k in KEEP}
    if len(rows):
        r = t.r[rows, 0]; net = t.net_cents[rows, 0] / 100.0
        risk = np.array([abs(int(bars.c[t.signals[i].decision_idx]) - t.signals[i].stop_ticks) for i in rows]) * tick_usd
        out["ended_at"] = {"target_share": round(float((r >= 2.9).mean()), 4), "stop_share": round(float((r <= -0.9).mean()), 4),
                           "time_exit_share": round(float(((r > -0.9) & (r < 2.9)).mean()), 4)}
        out["mean_planned_risk_usd"] = round(float(risk.mean()), 2)
        out["median_planned_risk_usd"] = round(float(np.median(risk)), 2)
        out["mean_r"] = round(float(r.mean()), 4)
        out["cost_sensitivity_same_trades_usd"] = {f"${c:.2f}": round(float(net.sum() + len(net) * (7.0 - c)), 2)
                                                   for c in (2.5, 4.5, 7.0, 9.5, 12.0)}
        per_day = pd.Series(net).groupby(t.day[rows]).sum()
        out["concentration"] = {"best_day_usd": round(float(per_day.max()), 2), "worst_day_usd": round(float(per_day.min()), 2),
                                "net_without_best_5_days_usd": round(float(per_day.sum() - per_day.nlargest(5).sum()), 2)}
    return out


def run_context(name: str, ctx, label: str, events, first_eval_day: int | None = None) -> dict:
    t0 = time.time()
    bars, inst = ctx.bars, ctx.inst
    frame = session_frame(bars)
    cols = list(MODEL_COLUMNS)
    if events is not None:
        ev = event_features(frame["day"].to_numpy(), frame["et_minute"].to_numpy(), events)[SCHEDULE_FEATURES]
        frame = pd.concat([frame, ev], axis=1)
        cols += SCHEDULE_FEATURES
    day = frame["day"].to_numpy(); et_min = frame["et_minute"].to_numpy()
    tick_usd = inst.tick_value_cents / 100.0
    tradable = np.asarray(ctx.tradable_days, dtype=np.int64)
    eval_days = tradable[BURN_DAYS:]
    if first_eval_day is not None:
        eval_days = tradable[tradable >= first_eval_day]
    cfg = profile()
    ns = SimpleNamespace(bars=bars, inst=inst)
    out = {"stream": name, "label": label, "symbol": bars.symbol, "tick_usd": tick_usd,
           "first_day": int(eval_days[0]), "last_day": int(eval_days[-1]), "evaluated_days": int(len(eval_days)),
           "books": {}, "audit": {}}
    for kind in ("night", "day"):
        ce, ff = hold_masks(bars.ts, et_min, kind, bars.bar_seconds)
        ce = ce & np.isin(day, tradable)
        ffd = dilate_flat(ff, bars.ts, cfg.exit_delay_bars)
        sigs = hold_signals(bars, frame, kind, (1, -1), cols)
        table = build_candidate_table(bars, frame, sigs, day, cfg, inst, ce, ffd, geometries=(SHAPE,))
        in_eval = np.isin(table.day, eval_days) & table.valid[:, 0]
        for side in ("long", "short"):
            arm = f"{kind}_{side}"
            rows = np.flatnonzero(in_eval & (table.strategy == table.strategies.index(arm))) if arm in table.strategies else np.zeros(0, dtype=np.int64)
            out["books"][arm] = book(table, rows, eval_days, tick_usd, bars)
            b = out["books"][arm]
            print(f"[{name}] {arm}: trades={b['trades']} win={b.get('win_rate')} net=${b.get('net_usd')}", flush=True)
            if arm == "night_long" and len(rows):
                out["audit"][arm] = audit_taken(ns, table, rows, np.zeros(len(rows), dtype=np.int64), cfg, ce, ffd)
        if kind == "night":
            res = AdaptiveLearner(table, LearnerConfig(policy="profit_first", scold_factor=2.0)).run()
            m = np.isin(table.day[res.taken_row], eval_days)
            lr = res.taken_row[m]
            lb = book(table, lr, eval_days, tick_usd, bars)
            lb["by_arm"] = by_arm(table, lr, np.zeros(len(lr), dtype=np.int64), tick_usd)
            lb["praise"] = {"count": res.praise_count, "total_r": round(res.praise_total_r, 2)}
            lb["scolding"] = {"count": res.scold_count, "total_r": round(res.scold_total_r, 2)}
            lb["arms_benched_at_end"] = sorted(k for k, v in res.arms.items() if v["benched"])
            lb["top_weights"] = res.top_weights
            out["books"]["night_learner"] = lb
            out["audit"]["night_learner"] = audit_taken(ns, table, lr, np.zeros(len(lr), dtype=np.int64), cfg, ce, ffd)
            print(f"[{name}] night_learner: trades={lb['trades']} win={lb.get('win_rate')} net=${lb.get('net_usd')}", flush=True)
    nl, nsr, dl = out["books"]["night_long"], out["books"]["night_short"], out["books"]["day_long"]
    lo = (nl.get("daily_net_usd") or {}).get("lo")
    o1 = bool(nl["trades"] and lo is not None and lo > 0)
    o2 = bool(nsr["trades"] and nsr["net_usd"] < 0)
    out["hypotheses"] = {"O1_night_long_interval_above_zero": o1, "O2_night_short_loses": o2,
                         "O3_night_long_beats_day_long": bool(nl["trades"] and dl["trades"] and nl["net_usd"] > dl["net_usd"])}
    out["verdict"] = ("CONFIRMED" if o1 and o2 else "ENCOURAGING, NOT PROVEN" if nl["trades"] and nl["net_usd"] > 0 else "FAILED")
    out["runtime_s"] = round(time.time() - t0, 1)
    return out


def main(argv=None) -> int:
    from mesone.data.hf_nq import load_hf_nq
    out_dir = ROOT / "reports" / "cycle_006"
    out_dir.mkdir(parents=True, exist_ok=True)
    events = load_us_events(NEWS_PATH) if NEWS_PATH.exists() else None
    results = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cycle": "006", "run": 1,
               "banner": "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE",
               "category": "historical simulation of a pre-registered rule; not live, not paper", "streams": {}}
    ctx = build_context(load_hf_nq(years=list(range(2015, 2026))))
    results["streams"]["nq"] = run_context("nq", ctx, "NQ one-minute 2015-2025 with MNQ economics (third-party, unverified)", events)
    ctx, label = load_stream("es")
    results["streams"]["es"] = run_context("es", ctx, label, events)
    results["verdict"] = results["streams"]["nq"]["verdict"]
    results["O4_es_same_sign"] = bool((results["streams"]["es"]["books"]["night_long"].get("net_usd") or 0) *
                                      (results["streams"]["nq"]["books"]["night_long"].get("net_usd") or 0) > 0)
    path = out_dir / "results_run1.json"
    path.write_text(json.dumps(results, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    print(f"wrote {path}; verdict={results['verdict']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
