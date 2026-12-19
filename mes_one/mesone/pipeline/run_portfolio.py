"""Cycle 025: 1.5x-stop test on fresh markets, and the four-index RSI(2) portfolio (research/PREREGISTRATION_cycle_025.md)."""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from mesone.pipeline.run_futures_check import describe
from mesone.pipeline.run_rsi2_markets_news import history

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_025"
IDX = {"MES": ("ES=F", 5.00, 0.25), "MNQ": ("NQ=F", 2.00, 0.25), "MYM": ("YM=F", 0.50, 1.0), "M2K": ("RTY=F", 5.00, 0.10)}
PORT_FROM, LAST_2Y = "2017-07-10", "2024-12-19"


def run(args: tuple) -> list[dict]:
    market, k = args
    from mesone.paper import engine as E, pullback_engine as P
    E.BREAKER_R = float("inf")
    sym, usd, tick = IDX[market]
    h, _ = history(sym, tick)
    st = P.new_state(market, sym, usd, tick, "2000-01-01", stop_ranges=k)
    P.step(st, h, use_rolls=True)
    return [{x: t[x] for x in ("decided", "entry_date", "exit_date", "reason", "net_usd", "risk_usd")} for t in st["trades"]]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True); t0 = time.time()
    jobs = [("MYM", 1.5), ("M2K", 1.5)] + [(m, 2.0) for m in IDX]
    with ProcessPoolExecutor(max_workers=4) as ex:
        tr = dict(zip(jobs, ex.map(run, jobs)))
    res: dict = {"A": {}}
    better = True
    for m in ("MYM", "M2K"):
        a, b = describe(tr[(m, 1.5)]), describe(tr[(m, 2.0)])
        res["A"][m] = {"stop_1.5x": a, "stop_2.0x": b}
        better &= a["sum_r"] > b["sum_r"] and a["net_usd"] > b["net_usd"]
    res["A_verdict"] = "BETTER" if better else "NOT BETTER"
    # B
    rows = [{"m": m, **t, "r": t["net_usd"] / t["risk_usd"]} for m in IDX for t in tr[(m, 2.0)] if t["decided"] >= PORT_FROM]
    df = pd.DataFrame(rows); df["month"] = df.exit_date.str[:7]
    years = (pd.Timestamp("2026-12-18") - pd.Timestamp(PORT_FROM)).days / 365.25
    per = {m: describe([t for t in tr[(m, 2.0)] if t["decided"] >= PORT_FROM]) for m in IDX}
    mon_usd = df.groupby("month").net_usd.sum(); mon_r = df.groupby("month").r.sum()
    allm = pd.period_range(PORT_FROM[:7], "2026-12", freq="M").astype(str)
    mon_usd = mon_usd.reindex(allm, fill_value=0.0); mon_r = mon_r.reindex(allm, fill_value=0.0)
    corr = df.pivot_table(index="month", columns="m", values="r", aggfunc="sum").reindex(allm).fillna(0).corr().round(2)
    df = df.sort_values("exit_date"); eq = np.r_[0, df.net_usd.cumsum()]; eqr = np.r_[0, df.r.cumsum()]
    risk = {m: round(float(np.median([t["risk_usd"] for t in tr[(m, 2.0)] if t["decided"] >= LAST_2Y])), 2) for m in IDX}
    res["B"] = {"from": PORT_FROM, "years": round(years, 2), "trades": len(df), "trades_per_year": round(len(df) / years, 1),
                "win_pct": round(100 * float((df.net_usd > 0).mean()), 1), "net_usd": round(float(df.net_usd.sum()), 2),
                "net_per_year_usd": round(float(df.net_usd.sum()) / years, 0), "sum_r": round(float(df.r.sum()), 2),
                "r_per_trade": round(float(df.r.mean()), 3), "max_drawdown_usd": round(float((np.maximum.accumulate(eq) - eq).max()), 2),
                "max_drawdown_r": round(float((np.maximum.accumulate(eqr) - eqr).max()), 2),
                "worst_month_usd": round(float(mon_usd.min()), 2), "best_month_usd": round(float(mon_usd.max()), 2),
                "profitable_months_pct": round(100 * float((mon_usd > 0).mean()), 1),
                "months_with_trades_pct": round(100 * float((mon_usd != 0).mean()), 1),
                "net_without_best_month": round(float(mon_usd.sum() - mon_usd.max()), 2),
                "net_without_best_3_months": round(float(mon_usd.sum() - mon_usd.nlargest(3).sum()), 2),
                "net_by_year": df.groupby(df.exit_date.str[:4]).net_usd.sum().round(0).to_dict(),
                "sum_r_by_year": df.groupby(df.exit_date.str[:4]).r.sum().round(2).to_dict(),
                "per_market": {m: {k: per[m].get(k) for k in ("trades", "win_pct", "net_usd", "sum_r", "max_drawdown_usd")} for m in IDX},
                "monthly_r_correlation": corr.to_dict(),
                "median_risk_last_2y": risk, "sum_risk_one_each": round(sum(risk.values()), 2),
                "account_for_2pct_each": {m: round(v / 0.02, -2) for m, v in risk.items()},
                "account_for_1pct_each": {m: round(v / 0.01, -2) for m, v in risk.items()}}
    res["seconds"] = round(time.time() - t0, 1)
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str))
    for m in ("MYM", "M2K"):
        for k in ("stop_1.5x", "stop_2.0x"):
            d = res["A"][m][k]; print("A", m, k, {x: d.get(x) for x in ("trades", "win_pct", "net_usd", "sum_r", "max_drawdown_usd")})
    print("A verdict:", res["A_verdict"])
    print(json.dumps(res["B"], indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
