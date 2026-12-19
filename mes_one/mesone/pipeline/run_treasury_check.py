"""Cycle 037: the Treasury lead on unseen 5-year and 2-year notes (research/PREREGISTRATION_cycle_037.md)."""
from __future__ import annotations

import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import stats

from mesone.pipeline.run_diversify import STOP_K, run
from mesone.pipeline.run_futures_check import describe
from mesone.pipeline.run_rsi2_markets_news import CACHE, history

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_037"
NEW = {"ZF": ("ZF=F", 1_000.0, 1 / 128), "ZT": ("ZT=F", 2_000.0, 1 / 256)}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    from mesone.paper.run import RSI2_VERSIONS
    assert RSI2_VERSIONS["rsi2_pullback"] == STOP_K
    res: dict = {"data": {}}
    for m, (sym, usd, tick) in NEW.items():
        h, dropped = history(sym, tick)
        p = CACHE / f"{sym.replace('=', '_')}_since2000.csv"
        res["data"][m] = {"source": f"Yahoo Finance {sym} daily (third-party, unverified, not back-adjusted)", "first": h.date.iat[0],
                          "last": h.date.iat[-1], "rows": len(h), "dropped_inconsistent_bars_at_fetch": dropped,
                          "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
    with ProcessPoolExecutor(max_workers=2) as ex:
        trades = dict(zip(NEW, ex.map(run, list(NEW.items()))))
    per, pooled = {}, []
    for m, tr in trades.items():
        r = np.array([t["net_usd"] / t["risk_usd"] for t in tr]); d = describe(tr)
        per[m] = {**{k: d.get(k) for k in ("trades", "win_pct", "net_usd", "net_per_trade", "max_drawdown_usd", "exits", "net_by_year")},
                  "mean_r": round(float(r.mean()), 4), "sum_r": round(float(r.sum()), 2),
                  "median_risk_usd": round(float(np.median([t["risk_usd"] for t in tr])), 2),
                  "p_mean_r_gt_0": round(float(stats.ttest_1samp(r, 0.0, alternative="greater").pvalue), 4)}
        pooled += list(r)
    pooled = np.array(pooled); pp = float(stats.ttest_1samp(pooled, 0.0, alternative="greater").pvalue)
    both = all(per[m]["mean_r"] > 0 for m in per)
    verdict = ("CONFIRMED" if pp < 0.05 else "HOLDS (not significant)") if both else "NOT CONFIRMED"
    res.update({"per_market": per, "pooled": {"trades": len(pooled), "mean_r": round(float(pooled.mean()), 4),
                                               "win_pct": round(100 * float((pooled > 0).mean()), 1), "p_one_sided": round(pp, 4)}, "verdict": verdict})
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str))
    for m in per:
        print(m, res["data"][m]["first"], {k: v for k, v in per[m].items() if k != "net_by_year"})
    print("POOLED", res["pooled"], "VERDICT", verdict)
    return 0


if __name__ == "__main__":
    sys.exit(main())
