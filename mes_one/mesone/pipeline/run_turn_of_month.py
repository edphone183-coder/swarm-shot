"""Cycle 039: turn-of-the-month second engine (research/PREREGISTRATION_cycle_039.md).

    python -m mesone.pipeline.run_turn_of_month
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from mesone.pipeline.run_rsi2_markets_news import history

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_039"
IDX = {"MES": ("ES=F", 5.0, 0.25), "MNQ": ("NQ=F", 2.0, 0.25), "MYM": ("YM=F", 0.5, 1.0), "M2K": ("RTY=F", 5.0, 0.10)}
STOP_K, COST, RANGE_N, DECIDE_FROM_END, EXIT_DAY = 1.5, 7.0, 20, 3, 3


def calendar(h: pd.DataFrame) -> pd.DataFrame:
    h = h.reset_index(drop=True).copy()
    h["month"] = h.date.str[:7]
    complete = h.month != h.month.iat[-1]                                # the data's last month may still be running
    h["k_first"] = h.groupby("month").cumcount() + 1
    h["k_last"] = h.groupby("month").date.transform("count") - h.k_first + 1
    h.loc[~complete, "k_last"] = np.nan
    h["usual_range"] = (h.h - h.l).rolling(RANGE_N, min_periods=RANGE_N).median()
    return h


def simulate(h: pd.DataFrame, usd: float, tick: float) -> list[dict]:
    h = calendar(h)
    o, hi, lo, c = (h[k].to_numpy(float) for k in "ohlc")
    out = []
    for i in np.flatnonzero(h.k_last.to_numpy() == DECIDE_FROM_END):
        if not np.isfinite(h.usual_range.iat[i]) or i + 1 >= len(h):
            continue
        e = i + 1
        nxt = np.flatnonzero((h.month.to_numpy() > h.month.iat[i]) & (h.k_first.to_numpy() == EXIT_DAY))
        if not len(nxt):
            continue                                                     # the exit day is not in the data yet
        x_end = int(nxt[0])
        fill = o[e]
        stop = round(math.floor((fill - STOP_K * h.usual_range.iat[i]) / tick) * tick, 10)
        px = why = None
        for j in range(e, x_end + 1):
            if j > e and o[j] <= stop:
                px, why = o[j], "stop_gap"; break
            if lo[j] <= stop:
                px, why = stop, "stop"; break
        if px is None:
            j, px, why = x_end, c[x_end], "month_exit"
        risk = (fill - stop) * usd + COST
        net = (px - fill) * usd - COST
        out.append({"decided": h.date.iat[i], "entry_date": h.date.iat[e], "exit_date": h.date.iat[j], "entry": fill,
                    "stop": stop, "exit": float(px), "reason": why, "net_usd": round(net, 2), "risk_usd": round(risk, 2), "r": net / risk})
    return out


def p_greater(r) -> float:
    r = np.asarray(r, float)
    return float(stats.ttest_1samp(r, 0.0, alternative="greater").pvalue) if len(r) > 2 else 1.0


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    trades = {}
    for m, (sym, usd, tick) in IDX.items():
        h, _ = history(sym, tick)
        trades[m] = simulate(h, usd, tick)
    per = {}
    for m, tr in trades.items():
        r = np.array([t["r"] for t in tr]); n = np.array([t["net_usd"] for t in tr])
        per[m] = {"trades": len(tr), "win_pct": round(100 * float((n > 0).mean()), 1), "mean_r": round(float(r.mean()), 4),
                  "sum_r": round(float(r.sum()), 2), "net_usd": round(float(n.sum()), 2), "p": round(p_greater(r), 4),
                  "exits": pd.Series([t["reason"] for t in tr]).value_counts().to_dict(), "first": tr[0]["decided"], "last": tr[-1]["exit_date"]}
    allt = pd.DataFrame([{**t, "market": m} for m, tr in trades.items() for t in tr])
    first = allt[allt.decided < "2013-01-01"].r; second = allt[allt.decided >= "2013-01-01"].r
    pp = p_greater(allt.r)
    c1, c2 = pp < 0.05, sum(per[m]["mean_r"] > 0 for m in per) >= 3
    c3 = first.mean() > 0 and second.mean() > 0
    verdict = "SECOND ENGINE PASSES" if c1 and c2 and c3 else ("WEAK" if c2 and c3 else "FAILS")
    rs = pd.read_csv(ROOT / "paper" / "meta_training.csv", dtype={"exit_date": str})
    yrs = [str(y) for y in range(2004, 2026)]
    ry = rs.groupby(rs.exit_date.str[:4]).r.sum().reindex(yrs, fill_value=0.0)
    ty = allt.groupby(allt.exit_date.str[:4]).r.sum().reindex(yrs, fill_value=0.0)
    res = {"per_market": per,
           "pooled": {"trades": len(allt), "win_pct": round(100 * float((allt.net_usd > 0).mean()), 1), "mean_r": round(float(allt.r.mean()), 4),
                      "sum_r": round(float(allt.r.sum()), 2), "net_usd": round(float(allt.net_usd.sum()), 2), "p_one_sided": round(pp, 4),
                      "mean_r_2000_2012": round(float(first.mean()), 4), "n_2000_2012": len(first),
                      "mean_r_2013_2026": round(float(second.mean()), 4), "n_2013_2026": len(second)},
           "marks": {"p_lt_0_05": c1, "three_of_four_positive": c2, "both_halves_positive": c3}, "verdict": verdict,
           "combined_2004_2025": {"corr_yearly_r": round(float(np.corrcoef(ry, ty)[0, 1]), 3),
                                  "losing_years_rsi2": int((ry < 0).sum()), "losing_years_tom": int((ty < 0).sum()),
                                  "losing_years_both": int((ry + ty < 0).sum()), "of": len(yrs),
                                  "sum_r_rsi2": round(float(ry.sum()), 2), "sum_r_tom": round(float(ty.sum()), 2),
                                  "yearly_r_rsi2": ry.round(2).to_dict(), "yearly_r_tom": ty.round(2).to_dict()}}
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str))
    allt[["market", "decided", "entry_date", "exit_date", "reason", "net_usd", "risk_usd", "r"]].to_csv(OUT / "trades.csv", index=False)  # no raw prices
    for m in per:
        print(m, per[m])
    print("POOLED", res["pooled"]); print("MARKS", res["marks"], "VERDICT", verdict)
    print("COMBINED", {k: v for k, v in res["combined_2004_2025"].items() if not k.startswith("yearly")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
