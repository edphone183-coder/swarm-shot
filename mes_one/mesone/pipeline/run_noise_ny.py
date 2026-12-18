"""Cycle 005 runner — noise-band momentum in New York hours, 3:1 only.

    python -m mesone.pipeline.run_noise_ny develop      # Part A: four versions on seen data
    python -m mesone.pipeline.run_noise_ny exam         # Part B: the chosen version on sealed NQ 2022-2025

Simulation only. See research/PREREGISTRATION_cycle_005.md.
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
from mesone.pipeline.run_adaptive import always_take, audit_taken, evaluate, load_stream
from mesone.pipeline.run_cycle import dilate_flat
from mesone.pipeline.run_sessions import by_arm
from mesone.sessions import MODEL_COLUMNS, session_frame, session_masks, session_signals
from mesone.strategies.common import common_for

ROOT = Path(__file__).resolve().parents[2]
SHAPE = GEOMETRIES[0]
ARM = "noise@NY"
NO_LIMIT = 100_000
VERSIONS = {"A": ("further", 240), "B": ("further", NO_LIMIT), "C": ("nearer", 240), "D": ("nearer", NO_LIMIT)}
BURN_DAYS = 60
SEAL_FIRST_DAY = 20220101


def _setup(ctx):
    bars = ctx.bars
    frame = session_frame(bars)
    ce, ff = session_masks(bars.ts, bars.bar_seconds)
    day = frame["day"].to_numpy()
    ce = ce & np.isin(day, np.asarray(ctx.tradable_days, dtype=np.int64))
    cp = common_for(bars.symbol)
    return bars, frame, ce, ff, day, cp


def _book(ctx, bars, frame, ce, ff, day, cp, stop_mode: str, hold: int, eval_days: np.ndarray, cols: list[str],
          arm_only: bool = True):
    base = standard_profile(700, 1, min_risk_ticks=cp.min_risk_ticks, max_risk_ticks=cp.max_risk_ticks, max_hold_bars=hold)
    ffd = dilate_flat(ff, bars.ts, base.exit_delay_bars)
    sigs = session_signals(bars, frame, cols, noise_stop=stop_mode)
    if arm_only:
        sigs = [s for s in sigs if s.strategy == ARM]
    table = build_candidate_table(bars, frame, sigs, day, base, ctx.inst, ce, ffd, geometries=(SHAPE,))
    first_row = int(np.searchsorted(table.day, eval_days[0]))
    return table, first_row, base, ffd


def _trim(e: dict) -> dict:
    keep = ("trades", "wins", "win_rate", "win_rate_wilson95", "net_usd", "expectancy_usd", "profit_before_costs_usd",
            "avg_win_usd", "avg_loss_usd", "payoff", "profit_factor", "max_drawdown_usd", "trades_per_day",
            "daily_net_usd", "by_year")
    return {k: e.get(k) for k in keep}


def develop() -> dict:
    out = {"part": "A", "note": "tuning on data already seen; not evidence of an edge", "streams": {}}
    for name in ("nq", "es"):
        ctx, label = load_stream(name)
        bars, frame, ce, ff, day, cp = _setup(ctx)
        eval_days = np.asarray(ctx.tradable_days, dtype=np.int64)[BURN_DAYS:]
        tick = ctx.inst.tick_value_cents / 100.0
        res = {}
        for v, (stop_mode, hold) in VERSIONS.items():
            table, first_row, _, _ = _book(ctx, bars, frame, ce, ff, day, cp, stop_mode, hold, eval_days, MODEL_COLUMNS)
            r, g = always_take(table, 0, first_row)
            keep = np.isin(table.day[r], eval_days)
            e = evaluate(table, r[keep], g[keep], eval_days, tick, np.array([0.0]))
            res[v] = _trim(e)
            print(f"[{name}] {v} stop={stop_mode} hold={'none' if hold == NO_LIMIT else hold}: trades={e['trades']} "
                  f"win={e['win_rate']:.4f} net=${e['net_usd']} payoff={e['payoff']}", flush=True)
        out["streams"][name] = {"label": label, "evaluated_days": int(len(eval_days)), "versions": res}
    nq, es = out["streams"]["nq"]["versions"], out["streams"]["es"]["versions"]
    ok = [v for v in "BCD" if es[v]["net_usd"] > es["A"]["net_usd"] and nq[v]["net_usd"] > nq["A"]["net_usd"]]
    out["chosen"] = max(ok, key=lambda v: nq[v]["net_usd"]) if ok else "A"
    out["selection_rule"] = "highest NQ net profit among versions whose ES net profit also beats baseline A; else A"
    return out


def exam(version: str) -> dict:
    """Sealed NQ 2022 onward. The rule book uses 2021 only to warm its 14-session band; the learner
    has been learning since 2015 and simply keeps going (test-then-train) into the sealed years."""
    from mesone.data.hf_nq import load_hf_nq
    stop_mode, hold = VERSIONS[version]
    bars = load_hf_nq(years=list(range(2015, 2026)))
    ctx = build_context(bars)
    bars, frame, ce, ff, day, cp = _setup(ctx)
    tick = ctx.inst.tick_value_cents / 100.0
    all_days = np.asarray(ctx.tradable_days, dtype=np.int64)
    eval_days = all_days[all_days >= SEAL_FIRST_DAY]
    out = {"part": "B", "version": version, "stop": stop_mode, "max_hold_bars": None if hold == NO_LIMIT else hold,
           "symbol": bars.symbol, "first_day": int(eval_days[0]), "last_day": int(eval_days[-1]),
           "evaluated_days": int(len(eval_days)), "audit": {}}

    # ---- primary: the frozen rule, every signal ----------------------------------------------------
    table, first_row, base, ffd = _book(ctx, bars, frame, ce, ff, day, cp, stop_mode, hold, eval_days, MODEL_COLUMNS)
    r, g = always_take(table, 0, first_row)
    keep = np.isin(table.day[r], eval_days)
    r, g = r[keep], g[keep]
    e = evaluate(table, r, g, eval_days, tick, np.array([0.0]))
    out["primary_rule"] = _trim(e)
    out["primary_rule"]["daily_pre_cost_ticks"] = e.get("daily_pre_cost_ticks")
    net = table.net_cents[r, g] / 100.0
    d = table.day[r]
    per_day = pd.Series(net).groupby(d).sum()
    out["primary_rule"]["concentration"] = {
        "best_day_usd": round(float(per_day.max()), 2), "worst_day_usd": round(float(per_day.min()), 2),
        "net_without_best_3_days_usd": round(float(per_day.sum() - per_day.nlargest(3).sum()), 2),
        "profitable_days": int((per_day > 0).sum()), "losing_days": int((per_day < 0).sum())}
    out["primary_rule"]["cost_sensitivity_same_trades_usd"] = {
        f"${c:.2f}": round(float(net.sum() + len(net) * (7.0 - c)), 2) for c in (4.5, 7.0, 9.5, 12.0)}
    out["audit"]["primary_rule"] = audit_taken(SimpleNamespace(bars=bars, inst=ctx.inst), table, r, g, base, ce, ffd)
    print(f"[exam] rule {version}: trades={e['trades']} win={e.get('win_rate')} net=${e.get('net_usd')}", flush=True)

    # ---- secondary: the praised-and-scolded learner, all sessions, learning since 2015 --------------
    events = load_us_events(NEWS_PATH) if NEWS_PATH.exists() else None
    cols = list(MODEL_COLUMNS)
    fr2 = frame
    if events is not None:
        fr2 = pd.concat([frame, event_features(day, frame["et_minute"].to_numpy(), events)], axis=1)
        cols += NEWS_FEATURES
    t2, _, base2, ffd2 = _book(ctx, bars, fr2, ce, ff, day, cp, "further", 240, eval_days, cols, arm_only=False)
    res = AdaptiveLearner(t2, LearnerConfig(policy="profit_first", scold_factor=2.0)).run()
    m = np.isin(t2.day[res.taken_row], eval_days)
    lr, lg = res.taken_row[m], res.taken_geom[m]
    le = evaluate(t2, lr, lg, eval_days, tick, np.array([0.0]))
    out["secondary_learner"] = _trim(le)
    out["secondary_learner"]["by_arm"] = by_arm(t2, lr, lg, tick)
    out["secondary_learner"]["arms_benched_at_end"] = sorted(k for k, v in res.arms.items() if v["benched"])
    out["audit"]["secondary_learner"] = audit_taken(SimpleNamespace(bars=bars, inst=ctx.inst), t2, lr, lg, base2, ce, ffd2)
    print(f"[exam] learner: trades={le['trades']} win={le.get('win_rate')} net=${le.get('net_usd')}", flush=True)

    p = out["primary_rule"]
    lo = (p["daily_net_usd"] or {}).get("lo")
    out["verdict"] = ("CONFIRMED" if p["trades"] and lo is not None and lo > 0 else
                      "ENCOURAGING, NOT PROVEN" if p["trades"] and p["net_usd"] > 0 else "FAILED")
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    out_dir = ROOT / "reports" / "cycle_005"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cycle": "005",
             "banner": "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE"}
    if argv and argv[0] == "develop":
        res, path = develop(), out_dir / "results_develop.json"
    elif argv and argv[0] == "exam":
        chosen = json.loads((out_dir / "results_develop.json").read_text())["chosen"]
        res, path = exam(chosen), out_dir / "results_exam.json"
    else:
        print(__doc__); return 2
    path.write_text(json.dumps({**stamp, **res}, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    print(f"wrote {path}; " + (f"chosen={res['chosen']}" if "chosen" in res else f"verdict={res['verdict']}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
