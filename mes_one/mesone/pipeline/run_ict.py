"""Cycle 011 runner — ICT-style patterns at 3:1 (research/PREREGISTRATION_cycle_011.md).

    python -m mesone.pipeline.run_ict

Simulation only.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from mesone.learning import GEOMETRIES, build_candidate_table
from mesone.pipeline.context import build_context, standard_profile
from mesone.pipeline.run_adaptive import always_take, audit_taken, load_stream
from mesone.pipeline.run_cycle import dilate_flat
from mesone.pipeline.run_night import book
from mesone.sessions import session_frame
from mesone.sessions.ict import ARMS, masks, signals
from mesone.strategies.common import common_for

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_011"
BURN_DAYS = 20


def run_context(name: str, ctx, label: str, eval_days=None) -> dict:
    bars, inst = ctx.bars, ctx.inst
    frame = session_frame(bars)
    day = frame["day"].to_numpy(); et = frame["et_minute"].to_numpy()
    tick = inst.tick_value_cents / 100.0
    tradable = np.asarray(ctx.tradable_days, dtype=np.int64)
    eval_days = tradable[BURN_DAYS:] if eval_days is None else np.asarray(eval_days, dtype=np.int64)
    cp = common_for(bars.symbol)
    cfg = standard_profile(700, 1, min_risk_ticks=cp.min_risk_ticks, max_risk_ticks=cp.max_risk_ticks, max_hold_bars=10**6)
    ce, ff = masks(bars.ts, et, bars.bar_seconds)
    ce = ce & np.isin(day, tradable)
    ffd = dilate_flat(ff, bars.ts, cfg.exit_delay_bars)
    out = {"stream": name, "label": label, "symbol": bars.symbol, "first_day": int(eval_days[0]), "last_day": int(eval_days[-1]),
           "evaluated_days": int(len(eval_days)), "books": {}, "audit": {}}
    for arm in ARMS:
        sigs = signals(bars, frame, arm)
        if not sigs:
            out["books"][arm] = {"trades": 0, "net_usd": 0.0}; continue
        t = build_candidate_table(bars, frame, sigs, day, cfg, inst, ce, ffd, geometries=(GEOMETRIES[0],))
        first = int(np.searchsorted(t.day, eval_days[0])) if len(t) else 0
        rows, _ = always_take(t, 0, first)
        rows = rows[np.isin(t.day[rows], eval_days)]
        b = book(t, rows, eval_days, tick, bars)
        b["signals"] = len(sigs); b["refused_by_risk_limits"] = int(len(sigs) - int(t.valid[:, 0].sum()))
        if len(rows):
            sides = np.array([t.signals[i].side for i in rows])
            for s_name, sv in (("long", 1), ("short", -1)):
                m = sides == sv
                b[f"{s_name}_side"] = {"trades": int(m.sum()), "wins": int((t.net_cents[rows[m], 0] > 0).sum()),
                                       "net_usd": round(float(t.net_cents[rows[m], 0].sum() / 100), 2)}
        out["books"][arm] = b
        out["audit"][arm] = audit_taken(SimpleNamespace(bars=bars, inst=inst), t, rows, np.zeros(len(rows), dtype=np.int64), cfg, ce, ffd)
        print(f"[{name}] {arm}: trades={b['trades']} win={b.get('win_rate')} net=${b.get('net_usd')} before=${b.get('profit_before_costs_usd')}", flush=True)
    return out


def main() -> int:
    from mesone.data.hf_nq import load_hf_nq
    from mesone.data.lynx_2026 import load_lynx
    res = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cycle": "011",
           "banner": "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE", "streams": {}}
    res["streams"]["nq"] = run_context("nq", build_context(load_hf_nq(years=list(range(2015, 2026)))), "NQ 2015-2025, MNQ economics")
    ctx, label = load_stream("es")
    res["streams"]["es"] = run_context("es", ctx, label)
    for m in ("NQ", "ES", "RTY"):
        bars, _ = load_lynx(m)
        ctx = build_context(bars, known_excluded={})
        d = np.asarray(ctx.tradable_days, dtype=np.int64)
        res["streams"][f"{m.lower()}_2026"] = run_context(f"{m.lower()}_2026", ctx, f"{m} 2026 contracts", d[d >= 20251222])
    verdict = {}
    for arm in ARMS:
        nq = res["streams"]["nq"]["books"][arm]
        lo = (nq.get("daily_net_usd") or {}).get("lo")
        others = [res["streams"][s]["books"][arm]["net_usd"] for s in ("es",)] + \
                 [sum(res["streams"][f"{m}_2026"]["books"][arm]["net_usd"] for m in ("nq", "es", "rty"))]
        verdict[arm] = ("PASSED" if nq["trades"] and lo is not None and lo > 0 and all(x > 0 for x in others) else
                        "MIXED" if nq["trades"] and nq["net_usd"] > 0 else "FAILED")
    res["verdict"] = verdict
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    print("verdict:", verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
