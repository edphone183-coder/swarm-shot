"""Cycle 007 runner — day trading at 3:1 (research/PREREGISTRATION_cycle_007.md).

    python -m mesone.pipeline.run_daytrade develop       # run 1: three rules on seen data, choose one by a fixed rule
    python -m mesone.pipeline.run_daytrade exam          # run 2: the sealed ES period (2024-02 to 2024-07), once
    python -m mesone.pipeline.run_daytrade check2026     # run 2, secondary: 2026 contracts (seen by the swing rule only)

Simulation only.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from mesone.learning import GEOMETRIES, build_candidate_table
from mesone.pipeline.context import build_context, standard_profile
from mesone.pipeline.run_adaptive import always_take, audit_taken, load_stream
from mesone.pipeline.run_cycle import dilate_flat
from mesone.pipeline.run_night import book
from mesone.sessions import MODEL_COLUMNS, session_frame
from mesone.sessions.daytrade import ARMS, masks, signals
from mesone.sessions.swing import TREND_MIN, daily_table

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_007"
SHAPE = GEOMETRIES[0]
BURN_DAYS = TREND_MIN + 20


def profile():
    return standard_profile(700, 1, min_risk_ticks=8, max_risk_ticks=10**7, max_hold_bars=10**6)


def run_context(name: str, ctx, label: str, eval_days: np.ndarray | None = None, arms=ARMS) -> dict:
    t0 = time.time()
    bars, inst = ctx.bars, ctx.inst
    frame = session_frame(bars)
    day = frame["day"].to_numpy(); et = frame["et_minute"].to_numpy()
    tick = inst.tick_value_cents / 100.0
    tradable = np.asarray(ctx.tradable_days, dtype=np.int64)
    if eval_days is None:
        eval_days = tradable[BURN_DAYS:]
    eval_days = np.asarray(eval_days, dtype=np.int64)
    dt = daily_table(bars, day)
    cfg = profile()
    ns = SimpleNamespace(bars=bars, inst=inst)
    out = {"stream": name, "label": label, "symbol": bars.symbol, "first_day": int(eval_days[0]), "last_day": int(eval_days[-1]),
           "evaluated_days": int(len(eval_days)), "books": {}, "audit": {}}
    for arm in arms:
        ce, ff = masks(bars.ts, et, arm, bars.bar_seconds)
        ce = ce & np.isin(day, tradable)
        ffd = dilate_flat(ff, bars.ts, cfg.exit_delay_bars)
        sigs = signals(bars, frame, arm, list(MODEL_COLUMNS), dt)
        if not sigs:
            out["books"][arm] = {"trades": 0, "net_usd": 0.0}
            out["audit"][arm] = {"checked": 0, "failed": 0, "warnings": 0, "mismatch_with_table": 0}
            print(f"[{name}] {arm}: no signals", flush=True)
            continue
        t = build_candidate_table(bars, frame, sigs, day, cfg, inst, ce, ffd, geometries=(SHAPE,))
        first = int(np.searchsorted(t.day, eval_days[0])) if len(t) else 0
        rows, _ = always_take(t, 0, first)
        rows = rows[np.isin(t.day[rows], eval_days)]
        b = book(t, rows, eval_days, tick, bars)
        if len(rows):
            xi = t.exit_idx[rows, 0]
            b["held_past_1555"] = int(((day[xi] != t.day[rows]) | (et[xi] > 960)).sum())
            mins = (bars.ts[xi] - bars.ts[t.decision_idx[rows]]) / 60.0
            b["minutes_held"] = {"mean": round(float(mins.mean()), 1), "median": round(float(np.median(mins)), 1)}
            sides = np.array([t.signals[i].side for i in rows])
            for sname, sv in (("long", 1), ("short", -1)):
                m = sides == sv
                b[f"{sname}_side"] = {"trades": int(m.sum()), "net_usd": round(float(t.net_cents[rows[m], 0].sum() / 100), 2),
                                      "before_costs_usd": round(float(t.net_cents[rows[m], 0].sum() / 100 + 7.0 * m.sum()), 2)}
        out["books"][arm] = b
        out["audit"][arm] = audit_taken(ns, t, rows, np.zeros(len(rows), dtype=np.int64), cfg, ce, ffd)
        print(f"[{name}] {arm}: trades={b['trades']} win={b.get('win_rate')} net=${b.get('net_usd')} "
              f"before=${b.get('profit_before_costs_usd')}", flush=True)
    out["runtime_s"] = round(time.time() - t0, 1)
    return out


def _save(results: dict, fname: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / fname).write_text(json.dumps(results, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    print(f"wrote {OUT / fname}")


def _head(run) -> dict:
    return {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cycle": "007", "run": run,
            "banner": "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE", "streams": {}}


def develop() -> int:
    from mesone.data.hf_nq import load_hf_nq
    r = _head(1)
    r["category"] = "development on data seen before; not evidence of an edge"
    ctx = build_context(load_hf_nq(years=list(range(2015, 2026))))
    r["streams"]["nq"] = run_context("nq", ctx, "NQ one-minute 2015-2025 with MNQ economics (third-party, unverified; seen)")
    ctx, label = load_stream("es")
    r["streams"]["es"] = run_context("es", ctx, label)
    nq, es = r["streams"]["nq"]["books"], r["streams"]["es"]["books"]
    ok = [a for a in ARMS if nq[a]["trades"] and es[a]["trades"] and nq[a]["net_usd"] > 0 and es[a]["net_usd"] > 0]
    r["selection_rule"] = "highest NQ net profit among rules with net profit above zero on both NQ and unsealed ES; else none"
    r["chosen"] = max(ok, key=lambda a: nq[a]["net_usd"]) if ok else None
    print("chosen:", r["chosen"])
    _save(r, "results_run1_develop.json")
    return 0


def exam() -> int:
    from mesone.data.hf_es import load_hf_es
    chosen = json.loads((OUT / "results_run1_develop.json").read_text())["chosen"]
    if chosen is None:
        print("no rule qualified in run 1; the sealed period stays sealed"); return 1
    r = _head(2); r["chosen"] = chosen
    r["category"] = "one-time examination on the sealed ES period; not live, not paper"
    hf = load_hf_es(include_sealed=True)
    ctx = build_context(hf.bars, known_excluded=hf.excluded)
    days = np.asarray(ctx.tradable_days, dtype=np.int64)
    eval_days = days[np.isin(days, np.asarray(hf.sealed_days, dtype=np.int64))]
    r["streams"]["es_sealed"] = run_context("es_sealed", ctx, "ES sealed period with MES economics (third-party, unverified)", eval_days)
    b = r["streams"]["es_sealed"]["books"][chosen]
    lo = (b.get("daily_net_usd") or {}).get("lo")
    r["verdict"] = ("PASSED, INTERVAL ABOVE ZERO" if b["trades"] and lo is not None and lo > 0
                    else "PASSED (net above zero; interval includes zero)" if b["trades"] and b["net_usd"] > 0 else "FAILED")
    print("verdict:", r["verdict"])
    _save(r, "results_run2_exam.json")
    return 0


def check2026() -> int:
    from mesone.data.lynx_2026 import load_lynx
    r = _head("2-secondary")
    r["category"] = "2026 contracts: used before by the swing rule, never by a day-trading rule"
    for m in ("NQ", "ES", "RTY"):
        bars, _ = load_lynx(m)
        ctx = build_context(bars, known_excluded={})
        days = np.asarray(ctx.tradable_days, dtype=np.int64)
        r["streams"][m.lower()] = run_context(m.lower(), ctx, f"{m} 2026 contracts, {bars.symbol} economics", days[days >= 20251222])
    r["pooled"] = {a: {"trades": sum(s["books"][a]["trades"] for s in r["streams"].values()),
                       "wins": sum(s["books"][a].get("wins") or 0 for s in r["streams"].values()),
                       "net_usd": round(sum(s["books"][a]["net_usd"] for s in r["streams"].values()), 2)} for a in ARMS}
    print(r["pooled"])
    _save(r, "results_run2_check2026.json")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "develop"
    raise SystemExit({"develop": develop, "exam": exam, "check2026": check2026}[cmd]())
