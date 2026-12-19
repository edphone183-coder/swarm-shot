"""Cycle 041: eight foreign stock indexes as an unseen test (research/PREREGISTRATION_cycle_041.md).

    python -m mesone.pipeline.run_international
"""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from mesone.pipeline import rule_lab as L

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_041"
CACHE = ROOT / "data" / "raw" / "yahoo_index_daily"
MARKETS = {"FTSE": "^FTSE", "DAX": "^GDAXI", "CAC": "^FCHI", "STOXX50": "^STOXX50E", "NIKKEI": "^N225",
           "HANGSENG": "^HSI", "ASX200": "^AXJO", "TSX": "^GSPTSE"}
START, END = "2000-01-01", "2026-12-18"
X1 = replace(L.BASE, exit="rsi>70")
E3 = replace(L.BASE, entry="cum<35")
E3X1 = replace(L.BASE, entry="cum<35", exit="rsi>70")
VERSIONS = {"BASE": L.BASE, "X1": X1, "E3": E3, "E3+X1": E3X1}


def load(name: str) -> tuple[pd.DataFrame, dict]:
    sym = MARKETS[name]
    p = CACHE / f"{sym[1:]}_since1950.csv"
    if not p.exists():
        from mesone.paper.fetch import fetch_daily
        fetch_daily(sym, 0.01, rng="since1950", drop_bad=True).to_csv(p, index=False)
    raw = pd.read_csv(p, dtype={"date": str})
    q = raw.assign(y=raw.date.str[:4], ok=raw.h > raw.l).groupby("y").ok.mean()
    good = q[q >= 0.98].index
    first = None
    for y in sorted(q.index):                                    # first year from which every later year is good too
        if all(z in good for z in q.index if z >= y):
            first = y; break
    h = raw[raw.date >= f"{first}-01-01"].reset_index(drop=True) if first else raw.iloc[0:0]
    return h, {"symbol": sym, "rows_raw": len(raw), "first_raw": raw.date.iat[0], "first_used": h.date.iat[0] if len(h) else None,
               "last": raw.date.iat[-1], "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


def pooled(groups: dict) -> dict:
    tr = sorted((t for g in groups.values() for t in g), key=lambda t: t["decided"])
    d = L.stats_r(tr)
    r = np.array([t["r"] for t in tr])
    d["p_one_sided"] = round(float(stats.ttest_1samp(r, 0.0, alternative="greater").pvalue), 4) if len(r) > 2 else None
    d["per_market"] = {m: L.stats_r(g) for m, g in groups.items()}
    d["markets_positive"] = sum(1 for v in d["per_market"].values() if (v["mean_r"] or 0) > 0)
    return d


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    H, info = {}, {}
    for m in MARKETS:
        H[m], info[m] = load(m)
    res: dict = {"data": info, "period": [START, END]}
    for v, p in VERSIONS.items():
        res[v] = pooled({m: L.simulate(H[m], p, "cash", start=START, end=END) for m in MARKETS})
    res["TOM"] = pooled({m: L.tom(H[m], 3.0, "cash", start=START, end=END) for m in MARKETS})
    b = res["BASE"]
    res["main_rule_verdict"] = ("MAIN RULE GENERALISES ABROAD" if b["mean_r"] > 0 and b["p_one_sided"] < 0.05 and b["markets_positive"] >= 5
                                else "MAIN RULE DOES NOT GENERALISE ABROAD")
    confirmed = []
    for v in ("X1", "E3", "E3+X1"):
        d = res[v]
        better = sum(1 for m in MARKETS if d["per_market"][m]["sum_r"] > b["per_market"][m]["sum_r"])
        d["markets_beating_base"] = better
        d["verdict"] = "CONFIRMED" if d["sum_r"] > b["sum_r"] and d["t"] > b["t"] and better >= 5 else "NOT CONFIRMED"
        if d["verdict"] == "CONFIRMED":
            confirmed.append(v)
    res["chosen_lead"] = max(confirmed, key=lambda v: res[v]["t"]) if confirmed else None
    t = res["TOM"]
    res["tom_verdict"] = "TOM GENERALISES" if t["mean_r"] > 0 and t["p_one_sided"] < 0.05 and t["markets_positive"] >= 5 else "TOM DOES NOT GENERALISE"
    # descriptive: years before 2000 where the data allow
    res["pre_2000_descriptive"] = {v: {k: x for k, x in pooled({m: L.simulate(H[m], p, "cash", end="1999-12-31") for m in MARKETS}).items() if k != "per_market"}
                                   for v, p in (("BASE", L.BASE),)}
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str))
    short = lambda d: {k: d.get(k) for k in ("trades", "win_pct", "mean_r", "sum_r", "t", "max_dd_r", "p_one_sided", "markets_positive", "markets_beating_base", "verdict")}
    for m in MARKETS:
        print(m, info[m]["first_used"], {v: (res[v]["per_market"][m]["trades"], res[v]["per_market"][m]["mean_r"], res[v]["per_market"][m]["sum_r"]) for v in list(VERSIONS) + ["TOM"]})
    for v in list(VERSIONS) + ["TOM"]:
        print(v, short(res[v]))
    print(res["main_rule_verdict"], "| lead:", res["chosen_lead"], "|", res["tom_verdict"])
    print("pre-2000 BASE", res["pre_2000_descriptive"]["BASE"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
