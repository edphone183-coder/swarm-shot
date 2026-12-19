"""Cycle 035: survival sizing for zero wipe-out (research/PREREGISTRATION_cycle_035.md).

    python -m mesone.pipeline.run_survival

Resampled real trades: not new market evidence. The trading rule is unchanged; sizing can only take fewer contracts.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

from mesone.pipeline.run_projection_120k import BLOCK, N_PATHS, N_TRADES, SEED, main_rule_pool

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_035"
STARTS = (1_000.0, 2_500.0, 5_000.0, 10_000.0, 25_000.0, 50_000.0)
FRACS = (None, 0.02, 0.05, 0.10)          # None = guard only
GAP_MULT, FLOOR_SHARE, OUT_LINE, MARGIN, MAX_MARGIN_USE, SEG = 2.0, 0.5, 100.0, 2_500.0, 0.5, 4_000
FREEZE = 1e12          # deviation (after the first run overflowed): a path above $1 trillion stops trading; it cannot reach the start again
HORIZONS = {"1_year": 38, "5_years": 188, "10_years": 377}   # added after the first run (descriptive only; ~37.7 signals a year)


def segments(rng, n_pool: int):
    """Yield (paths x SEG) trade indices, block bootstrap; the same sequence is replayed for every rule."""
    done = 0
    while done < N_TRADES:
        n = min(SEG, N_TRADES - done)
        nb = -(-n // BLOCK)
        starts = rng.integers(0, n_pool - BLOCK + 1, size=(N_PATHS, nb)).astype(np.int32)
        yield (starts[:, :, None] + np.arange(BLOCK, dtype=np.int32)).reshape(N_PATHS, -1)[:, :n]
        done += n


def simulate(r, risk, seed_seq, start, frac, margin_cap=False) -> dict:
    rng = np.random.default_rng(seed_seq)
    eq = np.full(N_PATHS, start); floor = FLOOR_SHARE * start
    taken = np.zeros(N_PATHS, np.int64); out = np.zeros(N_PATHS, bool); min_eq = eq.copy(); snap = {}; step = 0
    for idx in segments(rng, len(r)):
        for j in range(idx.shape[1]):
            i = idx[:, j]; rk = risk[i]
            n = np.floor(np.maximum(eq - floor, 0) / (GAP_MULT * rk))
            if frac is not None:
                n = np.minimum(n, np.floor(frac * eq / rk))
            if margin_cap:
                n = np.minimum(n, np.floor(MAX_MARGIN_USE * eq / MARGIN))
            n[out | (eq > FREEZE)] = 0
            eq = eq + n * r[i] * rk
            taken += n > 0
            np.minimum(min_eq, eq, out=min_eq)
            out |= eq < OUT_LINE
            step += 1
            for h, k in HORIZONS.items():
                if step == k:
                    snap[h] = {"pct_below_start": round(100 * float((eq < start).mean()), 1), "p5": round(float(np.percentile(eq, 5)), 0),
                               "p50": round(float(np.percentile(eq, 50)), 0), "p95": round(float(np.percentile(eq, 95)), 0),
                               "median_profit_per_year": round(float((np.median(eq) - start) / (k / 37.7)), 0)}
    return {"start": start, "rule": "guard" if frac is None else f"guard_{int(frac * 100)}pct", "margin_cap": margin_cap,
            "pct_wiped_out": round(100 * float(out.mean()), 2), "pct_end_below_start": round(100 * float((eq < start).mean()), 1),
            "pct_ever_traded": round(100 * float((taken > 0).mean()), 1), "median_trades_taken": int(np.median(taken)),
            "lowest_balance_any_path": round(float(min_eq.min()), 0),
            "end_p5": round(float(np.percentile(eq, 5)), 0), "end_p50": round(float(np.percentile(eq, 50)), 0),
            "end_p95": round(float(np.percentile(eq, 95)), 0),
            "pct_frozen_above_1e12": round(100 * float((eq > FREEZE).mean()), 1), "horizons": snap}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    r, risk, risk_today, per_year = main_rule_pool()
    usd = r * risk
    seed_seq = SEED + 35
    rows = []
    t0 = time.time()
    for start in STARTS:
        for frac in FRACS:
            rows.append(simulate(r, risk, seed_seq, start, frac)); print(json.dumps(rows[-1]), f"{time.time() - t0:.0f}s", flush=True)
    margin_rows = [simulate(r, risk, seed_seq, s, None, margin_cap=True) for s in STARTS]
    for m in margin_rows:
        print("margin", json.dumps(m), flush=True)
    passing = [x for x in rows if x["pct_wiped_out"] == 0.0 and x["end_p5"] > x["start"]]
    safe = min(passing, key=lambda x: (x["start"], -x["end_p50"])) if passing else None
    res = {"label": "RESAMPLED REAL TRADES - NOT NEW MARKET EVIDENCE", "pool_trades": len(r), "pool_worst_r": round(float(r.min()), 3),
           "mean_usd_today": round(float(usd.mean()), 2), "risk_today_per_contract": {k: round(v, 2) for k, v in risk_today.items()},
           "trades_per_year": round(per_year, 1), "rows": rows, "margin_cap_rows": margin_rows, "safe_minimum": safe,
           "one_thousand_guard": next(x for x in rows if x["start"] == 1_000.0 and x["rule"] == "guard")}
    (OUT / "results.json").write_text(json.dumps(res, indent=1))
    print("SAFE MINIMUM", json.dumps(safe))
    return 0


if __name__ == "__main__":
    sys.exit(main())
