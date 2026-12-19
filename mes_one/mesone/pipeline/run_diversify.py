"""Cycle 036: RSI(2) main rule on bonds and currencies (research/PREREGISTRATION_cycle_036.md).

    python -m mesone.pipeline.run_diversify
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from mesone.pipeline.run_futures_check import describe
from mesone.pipeline.run_rsi2_markets_news import CACHE, history

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_036"
STOP_K = 1.5
NEW = {"ZN": ("ZN=F", 1_000.0, 1 / 64), "ZB": ("ZB=F", 1_000.0, 1 / 32), "M6E": ("6E=F", 12_500.0, 0.00001),
       "MJY": ("6J=F", 1_250_000.0, 0.0000005), "M6B": ("6B=F", 6_250.0, 0.00001), "M6A": ("6A=F", 10_000.0, 0.00001)}


def run(args: tuple) -> list[dict]:
    market, (sym, usd, tick) = args
    from mesone.paper import engine as E, pullback_engine as P
    E.BREAKER_R = float("inf")
    h, _ = history(sym, tick)
    st = P.new_state(market, sym, usd, tick, "2000-01-01", stop_ranges=STOP_K)   # 1.5x stop, as on paper
    P.step(st, h, use_rolls=True)
    return [{k: t[k] for k in ("decided", "entry_date", "exit_date", "entry", "exit", "reason", "net_usd", "risk_usd")} for t in st["trades"]]


def holm(p: dict) -> dict:
    items = sorted(p.items(), key=lambda kv: kv[1]); n = len(items); out, run_max = {}, 0.0
    for i, (k, v) in enumerate(items):
        run_max = max(run_max, min(1.0, (n - i) * v)); out[k] = round(run_max, 4)
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True); t0 = time.time()
    from mesone.paper.run import RSI2_VERSIONS
    assert RSI2_VERSIONS["rsi2_pullback"] == STOP_K, "the paper main rule uses a 1.5x stop"
    res: dict = {"label": "Unseen markets for the frozen main rule", "data": {}}
    for m, (sym, usd, tick) in NEW.items():
        h, dropped = history(sym, tick)
        p = CACHE / f"{sym.replace('=', '_')}_since2000.csv"
        res["data"][m] = {"source": f"Yahoo Finance {sym} daily (third-party, unverified, not back-adjusted)", "first": h.date.iat[0],
                          "last": h.date.iat[-1], "rows": len(h), "dropped_inconsistent_bars_at_fetch": dropped,
                          "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
    with ProcessPoolExecutor(max_workers=3) as ex:
        trades = dict(zip(NEW, ex.map(run, list(NEW.items()))))
    per, pvals, pooled = {}, {}, []
    for m, tr in trades.items():
        r = np.array([t["net_usd"] / t["risk_usd"] for t in tr])
        d = describe(tr)
        pv = float(stats.ttest_1samp(r, 0.0, alternative="greater").pvalue) if len(r) > 2 else 1.0
        per[m] = {**{k: d.get(k) for k in ("trades", "win_pct", "net_usd", "net_per_trade", "max_drawdown_usd", "exits")},
                  "mean_r": round(float(r.mean()), 4) if len(r) else None, "sum_r": round(float(r.sum()), 2),
                  "median_risk_usd": round(float(np.median([t["risk_usd"] for t in tr])), 2) if tr else None, "p_mean_r_gt_0": round(pv, 4)}
        pvals[m] = pv; pooled += list(r)
    pooled = np.array(pooled)
    pp = float(stats.ttest_1samp(pooled, 0.0, alternative="greater").pvalue)
    n_pos = sum(1 for m in per if (per[m]["mean_r"] or 0) > 0)
    verdict = ("ADD" if pp < 0.05 else "PROMISING") if pooled.mean() > 0 and n_pos >= 4 else "DOES NOT WORK HERE"
    res.update({"per_market": per, "pooled": {"trades": len(pooled), "mean_r": round(float(pooled.mean()), 4), "win_pct": round(100 * float((pooled > 0).mean()), 1),
                                               "p_one_sided": round(pp, 4), "markets_positive": n_pos}, "holm": holm(pvals), "verdict": verdict})
    # descriptive: yearly R and dollars, current four vs new group
    cur = pd.read_csv(ROOT / "paper" / "meta_training.csv", dtype={"decided": str, "exit_date": str})
    cur["yr"] = cur.exit_date.str[:4]
    new = pd.DataFrame([{"market": m, "yr": t["exit_date"][:4], "r": t["net_usd"] / t["risk_usd"], "net_usd": t["net_usd"]}
                        for m, tr in trades.items() for t in tr])
    yrs = [str(y) for y in range(2004, 2026)]
    cy = cur.groupby("yr").r.sum().reindex(yrs, fill_value=0.0); ny = new.groupby("yr").r.sum().reindex(yrs, fill_value=0.0)
    cu = cur.groupby("yr").net_usd.sum().reindex(yrs, fill_value=0.0); nu = new.groupby("yr").net_usd.sum().reindex(yrs, fill_value=0.0)
    good = [m for m in per if (per[m]["mean_r"] or 0) > 0]
    gy = new[new.market.isin(good)].groupby("yr").r.sum().reindex(yrs, fill_value=0.0)
    res["years"] = {"span": f"{yrs[0]}-{yrs[-1]} (full years both groups have)", "corr_yearly_r_current_vs_new": round(float(np.corrcoef(cy, ny)[0, 1]), 3),
                    "losing_years_R": {"current_four": int((cy < 0).sum()), "current_plus_all_six": int((cy + ny < 0).sum()),
                                       "current_plus_positive_markets": int((cy + gy < 0).sum()), "of": len(yrs)},
                    "losing_years_usd_one_contract": {"current_four_at_historical_prices": int((cu < 0).sum()), "current_plus_all_six": int((cu + nu < 0).sum()), "of": len(yrs)},
                    "yearly_r": {"current_four": cy.round(2).to_dict(), "new_six": ny.round(2).to_dict()},
                    "positive_markets": good,
                    "note": "positive_markets is chosen after seeing results: descriptive only"}
    res["seconds"] = round(time.time() - t0, 1)
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str))
    for m in per:
        print(m, res["data"][m]["first"], per[m])
    print("POOLED", res["pooled"], "HOLM", res["holm"], "VERDICT", verdict)
    print("YEARS", {k: v for k, v in res["years"].items() if k != "yearly_r"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
