"""Cycle 040: deep search for a better main rule (research/PREREGISTRATION_cycle_040.md).

    python -m mesone.pipeline.run_deep_search
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from mesone.pipeline import rule_lab as L
from mesone.pipeline.run_rsi2_markets_news import history

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_040"
IDXDIR = ROOT / "data" / "raw" / "yahoo_index_daily"
CASH = {"SPX": ("GSPC", "1962-01-01"), "NDX": ("NDX", None), "RUT": ("RUT", None), "DJI": ("DJI", None)}
FUT = {"MES": ("ES=F", 5.0, 0.25), "MNQ": ("NQ=F", 2.0, 0.25), "MYM": ("YM=F", 0.5, 1.0), "M2K": ("RTY=F", 5.0, 0.10)}
SEARCH, CHECK = ("1962-01-01", "1987-12-31"), ("1988-01-01", "1999-12-31")
MIN_TRADES = 30


def cash(name: str) -> tuple[pd.DataFrame, str]:
    f, first = CASH[name]
    p = IDXDIR / f"{f}_since1950.csv"
    h = pd.read_csv(p, dtype={"date": str})
    if first:
        h = h[h.date >= first].reset_index(drop=True)                # pre-1962 S&P bars have no real high/low
    return h, hashlib.sha256(p.read_bytes()).hexdigest()


def pooled(groups: dict[str, list[dict]]) -> dict:
    tr = sorted((t for g in groups.values() for t in g), key=lambda t: t["decided"])
    d = L.stats_r(tr)
    r = np.array([t["r"] for t in tr])
    d["p_one_sided"] = round(float(stats.ttest_1samp(r, 0.0, alternative="greater").pvalue), 4) if len(r) > 2 else None
    d["per_market"] = {m: L.stats_r(g) for m, g in groups.items()}
    return d


def run_cash(p, period, names=("SPX", "NDX", "RUT", "DJI"), H=None) -> dict:
    return pooled({m: L.simulate(H[m], p, "cash", start=period[0], end=period[1]) for m in names})


def run_fut(p, F) -> dict:
    return pooled({m: L.simulate(F[m], p, "futures", usd, tick, start="2000-01-01") for m, (_, usd, tick) in FUT.items()})


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True); t0 = time.time()
    H, sha = {}, {}
    for m in CASH:
        H[m], sha[m] = cash(m)
    F = {m: history(sym, tick)[0] for m, (sym, _, tick) in FUT.items()}
    res: dict = {"label": "Cash-index history 1962-1999 never used before; futures 2000-2026 as in earlier cycles",
                 "data": {m: {"first": H[m].date.iat[0], "last": H[m].date.iat[-1], "rows": len(H[m]), "sha256": sha[m]} for m in H}}
    # 1. search: S&P 500 1962-1987
    search = {"BASE": L.stats_r(L.simulate(H["SPX"], L.BASE, "cash", start=SEARCH[0], end=SEARCH[1]))}
    chosen, v2 = {}, L.BASE
    for g, opts in L.OPTIONS.items():
        best_name, best_t = "BASE", search["BASE"]["t"]
        for name, p in opts.items():
            s = L.stats_r(L.simulate(H["SPX"], p, "cash", start=SEARCH[0], end=SEARCH[1])); search[name] = s
            if s["trades"] >= MIN_TRADES and s["t"] is not None and s["t"] > best_t:
                best_name, best_t = name, s["t"]
        chosen[g] = best_name
        if best_name != "BASE":
            f = L.GROUP_FIELD[g]
            v2 = replace(v2, **{f: getattr(opts[best_name], f)})
    res["search_spx_1962_1987"] = search
    res["chosen"] = chosen; res["V2"] = asdict(v2); res["V2_differs"] = v2 != L.BASE
    # 2. checks
    res["check_cash_1988_1999"] = {"BASE": run_cash(L.BASE, CHECK, H=H), "V2": run_cash(v2, CHECK, H=H)}
    res["check_futures_2000_2026"] = {"BASE": run_fut(L.BASE, F), "V2": run_fut(v2, F)}
    res["base_on_search_p"] = round(float(stats.ttest_1samp([t["r"] for t in L.simulate(H["SPX"], L.BASE, "cash", start=SEARCH[0], end=SEARCH[1])], 0.0,
                                                            alternative="greater").pvalue), 4)
    # descriptive: every single option on both checks
    res["singles_descriptive"] = {name: {"cash_1988_1999": {k: v for k, v in run_cash(p, CHECK, H=H).items() if k != "per_market"},
                                         "futures_2000_2026": {k: v for k, v in run_fut(p, F).items() if k != "per_market"}}
                                  for opts in L.OPTIONS.values() for name, p in opts.items()}
    c1, c2 = res["check_cash_1988_1999"], res["check_futures_2000_2026"]
    up = (res["V2_differs"] and c1["V2"]["sum_r"] > c1["BASE"]["sum_r"] and c1["V2"]["t"] > c1["BASE"]["t"]
          and c2["V2"]["sum_r"] > c2["BASE"]["sum_r"] and c2["V2"]["t"] > c2["BASE"]["t"] and c1["V2"]["mean_r"] > 0)
    res["verdict"] = "UPGRADE CONFIRMED" if up else "NO UPGRADE"
    # 3. turn of month
    ts = {k: L.stats_r(L.tom(H["SPX"], k, "cash", start=SEARCH[0], end=SEARCH[1])) for k in (1.5, 3.0)}
    k_tom = max(ts, key=lambda k: ts[k]["t"] if ts[k]["t"] is not None else -9)
    tc = pooled({m: L.tom(H[m], k_tom, "cash", start=CHECK[0], end=CHECK[1]) for m in CASH})
    tf = pooled({m: L.tom(F[m], k_tom, "futures", usd, tick, start="2000-01-01") for m, (_, usd, tick) in FUT.items()})
    res["tom"] = {"search": {str(k): v for k, v in ts.items()}, "chosen_stop": k_tom, "check_cash_1988_1999": tc, "futures_2000_2026": tf,
                  "verdict": "TOM CONFIRMED" if (tc["mean_r"] is not None and tc["mean_r"] > 0 and tc["p_one_sided"] is not None
                                            and tc["p_one_sided"] < 0.05 and tf["mean_r"] is not None and tf["mean_r"] > 0) else "TOM NOT CONFIRMED"}
    res["seconds"] = round(time.time() - t0, 1)
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str))
    short = lambda d: {k: d.get(k) for k in ("trades", "win_pct", "mean_r", "sum_r", "t", "max_dd_r", "p_one_sided")}
    print("SEARCH", {k: (v["trades"], v["mean_r"], v["t"]) for k, v in search.items()})
    print("CHOSEN", chosen, "V2", asdict(v2))
    print("CHECK CASH base", short(c1["BASE"]), "\n           V2  ", short(c1["V2"]))
    print("CHECK FUT  base", short(c2["BASE"]), "\n           V2  ", short(c2["V2"]))
    print("BASE on search p", res["base_on_search_p"], "VERDICT", res["verdict"])
    print("TOM", {k: (v["trades"], v["mean_r"], v["t"]) for k, v in ts.items()}, "chosen", k_tom, "cash", short(tc), "fut", short(tf), res["tom"]["verdict"])
    print(f"{res['seconds']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
