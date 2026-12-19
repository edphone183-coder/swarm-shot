"""Cycle 008 runner — the swing entries with win-often brackets (research/PREREGISTRATION_cycle_008.md).

    python -m mesone.pipeline.run_winrate

Simulation only. Same entries as cycle 006's swing_long; only the stop and target change.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from mesone.learning import GEOMETRIES, build_candidate_table
from mesone.learning.geometry import Geometry
from mesone.pipeline.context import build_context
from mesone.pipeline.run_adaptive import always_take, audit_taken, evaluate, load_stream
from mesone.pipeline.run_cycle import dilate_flat
from mesone.pipeline.run_swing import BURN_DAYS, COST_USD, account_paths, profile
from mesone.sessions import MODEL_COLUMNS, session_frame
from mesone.sessions.swing import daily_table, swing_masks, swing_signals

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_008"
SHAPES = (Geometry("win_often_1to3", stop_mult=1.0, target_mult=1.0 / 3.0),   # primary
          Geometry("wide3_t1.0", stop_mult=3.0, target_mult=1.0),             # secondary
          GEOMETRIES[0])                                                     # cycle 006 shape, 3:1, comparison
KEEP = ("trades", "wins", "win_rate", "win_rate_wilson95", "net_usd", "expectancy_usd", "profit_before_costs_usd",
        "avg_win_usd", "avg_loss_usd", "payoff", "profit_factor", "max_drawdown_usd", "daily_net_usd", "by_year")


def run_context(name: str, ctx, label: str, eval_days=None) -> dict:
    bars, inst = ctx.bars, ctx.inst
    frame = session_frame(bars)
    day = frame["day"].to_numpy(); et = frame["et_minute"].to_numpy()
    tick = inst.tick_value_cents / 100.0
    tradable = np.asarray(ctx.tradable_days, dtype=np.int64)
    eval_days = tradable[BURN_DAYS:] if eval_days is None else np.asarray(eval_days, dtype=np.int64)
    dt = daily_table(bars, day)
    cfg = profile()
    ce, ff = swing_masks(bars, day, et, "swing_long", dt)
    ce = ce & np.isin(day, tradable)
    ffd = dilate_flat(ff, bars.ts, cfg.exit_delay_bars)
    sigs = swing_signals(bars, frame, "swing_long", list(MODEL_COLUMNS), dt)
    t = build_candidate_table(bars, frame, sigs, day, cfg, inst, ce, ffd, geometries=SHAPES)
    first = int(np.searchsorted(t.day, eval_days[0])) if len(t) else 0
    out = {"stream": name, "label": label, "symbol": bars.symbol, "first_day": int(eval_days[0]), "last_day": int(eval_days[-1]),
           "evaluated_days": int(len(eval_days)), "books": {}, "audit": {}}
    ns = SimpleNamespace(bars=bars, inst=inst)
    for g, shape in enumerate(SHAPES):
        rows, geoms = always_take(t, g, first)
        keep = np.isin(t.day[rows], eval_days)
        rows, geoms = rows[keep], geoms[keep]
        e = evaluate(t, rows, geoms, eval_days, tick, np.zeros(len(SHAPES)))
        b = {k: e.get(k) for k in KEEP}
        if len(rows):
            r = t.r[rows, g]; plan = t.planned_rr[rows, g]; net = t.net_cents[rows, g] / 100.0
            struct = np.array([abs(int(bars.c[t.signals[i].decision_idx]) - t.signals[i].stop_ticks) for i in rows])
            risk = struct * (shape.stop_mult or 1.0) * tick + COST_USD
            b["planned_net_reward_to_risk_median"] = round(float(np.median(plan)), 3)
            b["ended_at"] = {"target_share": round(float((r >= 0.9 * plan).mean()), 4), "stop_share": round(float((r <= -0.9).mean()), 4)}
            b["ended_at"]["other_exit_share"] = round(1 - b["ended_at"]["target_share"] - b["ended_at"]["stop_share"], 4)
            b["mean_planned_risk_usd"] = round(float(risk.mean()), 2)
            b["cost_sensitivity_same_trades_usd"] = {f"${c:.2f}": round(float(net.sum() + len(net) * (COST_USD - c)), 2)
                                                     for c in (2.5, 4.5, 7.0, 12.0)}
            per_day = pd.Series(net).groupby(t.day[rows]).sum()
            b["worst_trade_usd"] = round(float(net.min()), 2)
            b["net_without_best_5_days_usd"] = round(float(per_day.sum() - per_day.nlargest(5).sum()), 2)
            trades = [{"day": int(t.day[i]), "decided_utc": int(bars.ts[t.decision_idx[i]]), "risk_usd": float(rk), "net_usd": float(n)}
                      for i, rk, n in zip(rows, risk, net)]
            b["account_10k"] = account_paths(trades)
        out["books"][shape.name] = b
        out["audit"][shape.name] = audit_taken(ns, t, rows, geoms, cfg, ce, ffd, geometries=SHAPES)
        print(f"[{name}] {shape.name}: trades={b['trades']} win={b.get('win_rate')} net=${b.get('net_usd')}", flush=True)
    return out


def main() -> int:
    from mesone.data.hf_es import load_hf_es
    from mesone.data.hf_nq import load_hf_nq
    from mesone.data.lynx_2026 import load_lynx
    res = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cycle": "008",
           "banner": "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE", "streams": {}}
    ctx = build_context(load_hf_nq(years=list(range(2015, 2026))))
    res["streams"]["nq_seen"] = run_context("nq_seen", ctx, "NQ 2015-2025, MNQ economics (seen)")
    ctx, label = load_stream("es")
    res["streams"]["es_seen"] = run_context("es_seen", ctx, label)
    hf = load_hf_es(include_sealed=True)
    ctx = build_context(hf.bars, known_excluded=hf.excluded)
    days = np.asarray(ctx.tradable_days, dtype=np.int64)
    res["streams"]["es_sealed"] = run_context("es_sealed", ctx, "ES sealed period 2024-02-13 to 2024-07-19, MES economics (never loaded before)",
                                              days[np.isin(days, np.asarray(hf.sealed_days, dtype=np.int64))])
    for m in ("NQ", "ES", "RTY"):
        bars, _ = load_lynx(m)
        ctx = build_context(bars, known_excluded={})
        d = np.asarray(ctx.tradable_days, dtype=np.int64)
        res["streams"][f"{m.lower()}_2026"] = run_context(f"{m.lower()}_2026", ctx, f"{m} 2026 contracts (entries seen in cycle 006)", d[d >= 20251222])
    p = res["streams"]["es_sealed"]["books"][SHAPES[0].name]
    wr = p.get("win_rate") or 0.0
    res["verdict_sealed"] = ("BOTH TARGETS MET" if p["trades"] and wr >= 0.75 and p["net_usd"] > 0 else
                             "PROFIT ONLY" if p["trades"] and p["net_usd"] > 0 else
                             "WIN RATE ONLY" if p["trades"] and wr >= 0.75 else "NEITHER")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    print("verdict on the sealed period:", res["verdict_sealed"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
