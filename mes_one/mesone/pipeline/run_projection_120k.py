"""Standing projection: 120,000 trades from $1,000 (research/PREREGISTRATION_cycle_034.md).

    python -m mesone.pipeline.run_projection_120k            # A-C from paper/meta_training.csv; D if NQ 1-minute data is present

Resampled real trades: not new market evidence.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "projection_120k"
N_TRADES, N_PATHS, BLOCK, SEED, CHUNK = 120_000, 2_000, 5, 2026, 100
START, OUT_LINE, BUDGET, MARGIN, MAX_MARGIN_USE = 1_000.0, 100.0, 0.02, 2_500.0, 0.5
PCTS = (5, 25, 50, 75, 95)


def block_index(rng, n_pool: int, paths: int) -> np.ndarray:
    nb = -(-N_TRADES // BLOCK)
    starts = rng.integers(0, n_pool - BLOCK + 1, size=(paths, nb))
    return (starts[:, :, None] + np.arange(BLOCK)).reshape(paths, -1)[:, :N_TRADES]


def fixed_size(pnl: np.ndarray, rng, out_line: float | None) -> dict:
    """One contract a trade. out_line=None: no account limit (scenario C)."""
    ends, outs, out_at = [], 0, []
    for _ in range(N_PATHS // CHUNK):
        eq = START + np.cumsum(pnl[block_index(rng, len(pnl), CHUNK)].astype(np.float64), axis=1)
        if out_line is None:
            ends.append(eq[:, -1]); continue
        below = eq < out_line
        hit = below.any(axis=1); first = np.where(hit, below.argmax(axis=1), -1)
        ends.append(np.where(hit, eq[np.arange(CHUNK), np.maximum(first, 0)], eq[:, -1]))
        outs += int(hit.sum()); out_at += list(first[hit] + 1)
    e = np.concatenate(ends)
    return summary(e, outs, out_at)


def sized(r: np.ndarray, risk: np.ndarray, rng) -> dict:
    """Scenario A: whole contracts within a 2% risk budget and the margin cap; zero contracts -> skipped."""
    ends, taken = [], []
    for _ in range(N_PATHS // CHUNK):
        idx = block_index(rng, len(r), CHUNK)
        eq = np.full(CHUNK, START); k = np.zeros(CHUNK, int)
        for j in range(N_TRADES):
            i = idx[:, j]
            n = np.minimum(np.floor(BUDGET * eq / risk[i]), np.floor(MAX_MARGIN_USE * eq / MARGIN))
            n = np.maximum(n, 0); eq = eq + n * r[i] * risk[i]; k += n > 0
            if j == 999 and not k.any():                              # nothing can ever be taken: equity never moves
                break
        ends.append(eq); taken.append(k)
    e = np.concatenate(ends); t = np.concatenate(taken)
    d = summary(e, 0, [])
    d["median_trades_taken"] = int(np.median(t)); d["max_trades_taken"] = int(t.max())
    return d


def summary(e: np.ndarray, outs: int, out_at: list) -> dict:
    return {"paths": len(e), "pct_out": round(100 * outs / len(e), 1),
            "median_trades_until_out": int(np.median(out_at)) if out_at else None,
            "ending_balance_percentiles": {f"p{p}": round(float(np.percentile(e, p)), 0) for p in PCTS},
            "pct_end_above_1000": round(100 * float((e > START).mean()), 1),
            "avg_profit_per_trade": round(float((e.mean() - START) / N_TRADES), 2)}


def main_rule_pool() -> tuple[np.ndarray, np.ndarray, dict, float]:
    df = pd.read_csv(ROOT / "paper" / "meta_training.csv", dtype={"decided": str}).sort_values("decided").reset_index(drop=True)
    df["risk"] = df.net_usd / df.r
    risk_today = {m: float(g[g.decided >= "2024-12-19"].risk.median()) for m, g in df.groupby("market")}
    since = df[df.decided >= "2017-07-10"]
    per_year = len(since) / ((pd.Timestamp("2026-12-18") - pd.Timestamp("2017-07-10")).days / 365.25)
    return df.r.to_numpy(), df.market.map(risk_today).to_numpy(), risk_today, per_year


def intraday_pool() -> tuple[np.ndarray, float] | None:
    try:
        from mesone.autoresearch.series import intraday_nq
        from mesone.pipeline.run_hf_grid import simulate
        s = intraday_nq(1)
    except Exception:
        return None
    tr = simulate(s)
    days = pd.DatetimeIndex(s.t).normalize().nunique()
    return np.array([t["pts"] * 2.0 - 2.88 for t in tr]), len(tr) / days


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    r, risk, risk_today, per_year = main_rule_pool()
    usd = r * risk
    res = {"label": "RESAMPLED REAL TRADES - NOT NEW MARKET EVIDENCE",
           "main_rule": {"real_trades": len(r), "mean_r": round(float(r.mean()), 4), "mean_usd_today": round(float(usd.mean()), 2),
                         "risk_today_per_contract": {k: round(v, 2) for k, v in risk_today.items()},
                         "trades_per_year": round(per_year, 1), "years_for_120k": round(N_TRADES / per_year, 0)}}
    res["A_1000_with_2pct_limit"] = sized(r, risk, rng)
    res["B_1000_one_contract_no_limit"] = fixed_size(usd, rng, OUT_LINE)
    res["C_enough_capital_one_contract"] = fixed_size(usd, rng, None)
    res["C_with_costs_doubled"] = fixed_size(usd - 7.0, rng, None)
    hf = intraday_pool()
    if hf is not None:
        pnl, per_day = hf
        res["D_20_a_day_1000"] = {"real_trades": len(pnl), "trades_per_day": round(per_day, 1), "days_for_120k": round(N_TRADES / per_day, 0),
                                  "mean_usd_after_cost": round(float(pnl.mean()), 2), **fixed_size(pnl, rng, OUT_LINE)}
    (OUT / "results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
