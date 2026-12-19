"""Cycle 032: joint day-by-day run of the four markets with a cap on open positions (research/PREREGISTRATION_cycle_032.md)."""
from __future__ import annotations

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from mesone.pipeline.run_portfolio import IDX
from mesone.pipeline.run_rsi2_markets_news import history

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_032"
ORDER = ("MES", "MNQ", "MYM", "M2K")
START = "2000-01-01"


def run_joint(cap: int | None) -> list[dict]:
    from mesone.paper import engine as E, pullback_engine as P
    E.BREAKER_R = float("inf")
    H = {m: history(IDX[m][0], IDX[m][2])[0] for m in ORDER}
    S = {m: P.new_state(m, IDX[m][0], IDX[m][1], IDX[m][2], START, stop_ranges=1.5) for m in ORDER}
    busy = lambda: sum((S[m]["position"] is not None) + (S[m]["pending_entry"] is not None) for m in ORDER)
    flt = None if cap is None else (lambda m, u, d: (busy() < cap, {"why": f"(cap {cap} reached)"}))
    dates = sorted(set().union(*(set(H[m].date) for m in ORDER)))
    idx = {m: dict(zip(H[m].date, H[m].index)) for m in ORDER}
    for d in dates:
        for m in ORDER:
            if d in idx[m]:
                P.step(S[m], H[m].loc[:idx[m][d]], use_rolls=True, entry_filter=flt)
    return [{"market": m, **{k: t[k] for k in ("decided", "entry_date", "exit_date", "net_usd", "risk_usd")}} for m in ORDER for t in S[m]["trades"]]


def measures(tr: list[dict], since: str | None = None) -> dict:
    df = pd.DataFrame(tr)
    if since:
        df = df[df.decided >= since]
    df = df.sort_values(["exit_date", "decided"]); df["r"] = df.net_usd / df.risk_usd; df["month"] = df.exit_date.str[:7]
    months = pd.period_range(df.month.min(), df.month.max(), freq="M").astype(str)
    mon = df.groupby("month").r.sum().reindex(months, fill_value=0.0)
    eq = np.r_[0, df.r.cumsum()]
    return {"trades": len(df), "win_pct": round(100 * float((df.r > 0).mean()), 1), "sum_r": round(float(df.r.sum()), 2),
            "sharpe_monthly": round(float(mon.mean() / mon.std(ddof=1)), 4), "sharpe_annual": round(float(mon.mean() / mon.std(ddof=1) * math.sqrt(12)), 3),
            "max_dd_r": round(float((np.maximum.accumulate(eq) - eq).max()), 2), "worst_month_r": round(float(mon.min()), 2),
            "worst_year_r": round(float(df.groupby(df.exit_date.str[:4]).r.sum().min()), 2), "net_usd": round(float(df.net_usd.sum()), 2)}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    caps = (None, 2, 1)
    with ProcessPoolExecutor(max_workers=3) as ex:
        runs = dict(zip(caps, ex.map(run_joint, caps)))
    ref = pd.read_csv(ROOT / "paper" / "meta_training.csv", dtype={"decided": str})
    same = sorted(zip(ref.market, ref.decided)) == sorted((t["market"], t["decided"]) for t in runs[None])
    res = {"no_cap_reproduces_independent_runs": same}
    for c in caps:
        k = "no_cap" if c is None else f"cap_{c}"
        res[k] = {"2003_2026": measures(runs[c]), "from_2017_07": measures(runs[c], "2017-07-10")}
    a, b = res["no_cap"]["2003_2026"], res["cap_2"]["2003_2026"]
    res["verdict"] = "IMPROVES" if b["max_dd_r"] < a["max_dd_r"] and b["sharpe_monthly"] >= a["sharpe_monthly"] else "NO IMPROVEMENT"
    (OUT / "results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
