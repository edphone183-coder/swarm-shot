"""Cycle 031: trust audit of the main rule (research/PREREGISTRATION_cycle_031.md)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_031"
EULER = 0.5772156649
P_REG = {"c020_walkforward_QQQ": 0.23, "c020_walkforward_SPY": 0.18, "c022_rsi2": 0.19, "c022_c_calm": 0.37,
         "c024_A_new_markets": 0.0228, "c024_B_news": 0.158, "c027_logistic": 0.9826}


def deflated_sharpe(x: np.ndarray, n_trials: int) -> dict:
    T = len(x); sr = x.mean() / x.std(ddof=1); g3 = stats.skew(x); g4 = stats.kurtosis(x, fisher=False)
    v = 1.0 / (T - 1)
    sr0 = 0.0 if n_trials <= 1 else math.sqrt(v) * ((1 - EULER) * stats.norm.ppf(1 - 1 / n_trials) + EULER * stats.norm.ppf(1 - 1 / (n_trials * math.e)))
    z = (sr - sr0) * math.sqrt(T - 1) / math.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2)
    return {"n_trials": n_trials, "sr_monthly": round(sr, 4), "sr_annual": round(sr * math.sqrt(12), 3), "sr0_monthly": round(sr0, 4),
            "dsr_probability": round(float(stats.norm.cdf(z)), 4), "trusted": bool(stats.norm.cdf(z) >= 0.95)}


def holm(p: dict) -> dict:
    items = sorted(p.items(), key=lambda kv: kv[1]); m = len(items); out = {}; run = 0.0
    for k, (name, pv) in enumerate(items):
        run = max(run, min(1.0, (m - k) * pv)); out[name] = {"p": pv, "holm_adjusted": round(run, 4)}
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(ROOT / "paper" / "meta_training.csv", dtype={"decided": str, "exit_date": str})
    df["month"] = df.exit_date.str[:7]
    months = pd.period_range(df.month.min(), df.month.max(), freq="M").astype(str)
    m = df.groupby("month").r.sum().reindex(months, fill_value=0.0).to_numpy()
    res = {"trades": len(df), "months": len(m), "first": df.decided.min(), "last": df.exit_date.max(),
           "mean_monthly_r": round(float(m.mean()), 4), "skew": round(float(stats.skew(m)), 3), "kurtosis": round(float(stats.kurtosis(m, fisher=False)), 3),
           "deflated_sharpe": [deflated_sharpe(m, n) for n in (1, 10, 100, 1_000, 13_000)]}
    rng = np.random.default_rng(2026)
    boots = m[rng.integers(0, len(m), size=(10_000, len(m)))].mean(axis=1)
    res["bootstrap_p_mean_le_0"] = round(float((boots <= 0).mean()), 4)
    res["holm"] = holm(P_REG)
    yr = df.groupby(df.exit_date.str[:4]).r.sum()
    res["years"] = {"sum_r_by_year": yr.round(2).to_dict(), "positive_years_pct": round(100 * float((yr > 0).mean()), 1),
                    "sum_r": round(float(yr.sum()), 2), "sum_r_without_best_year": round(float(yr.sum() - yr.max()), 2),
                    "best_year": yr.idxmax()}
    res["by_market"] = {k: {"trades": int(len(g)), "sum_r": round(float(g.r.sum()), 2), "win_pct": round(100 * float((g.r > 0).mean()), 1)}
                        for k, g in df.groupby("market")}
    (OUT / "results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
