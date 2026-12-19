"""Cycle 024: RSI(2) on never-used markets, and a news-dip filter (research/PREREGISTRATION_cycle_024.md)."""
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

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_024"
CACHE = ROOT / "data" / "raw" / "yahoo_futures_daily"            # git-ignored
NEW = {"MYM": ("YM=F", 0.50, 1.0, True), "M2K": ("RTY=F", 5.00, 0.10, True),
       "MGC": ("GC=F", 10.00, 0.10, False), "MCL": ("CL=F", 100.00, 0.01, False)}
OLD = {"MES": ("ES=F", 5.00, 0.25, True), "MNQ": ("NQ=F", 2.00, 0.25, True)}
NEWS = {"CPI m/m", "Core CPI m/m", "Non-Farm Employment Change"}
NEWS_FROM, NEWS_TO = "2007-01-01", "2025-04-04"


def history(sym: str, tick: float) -> tuple[pd.DataFrame, int]:
    p = CACHE / f"{sym.replace('=', '_')}_since2000.csv"
    dropped = 0
    if not p.exists():
        from mesone.paper.fetch import fetch_daily
        d = fetch_daily(sym, tick, rng="since2000", drop_bad=True)
        dropped = d.attrs.get("dropped_bars", 0)
        d.to_csv(p, index=False)
    return pd.read_csv(p, dtype={"date": str}), dropped


def run(args: tuple) -> list[dict]:
    market, (sym, usd, tick, rolls) = args
    from mesone.paper import engine as E, pullback_engine as P
    E.BREAKER_R = float("inf")
    h, _ = history(sym, tick)
    st = P.new_state(market, sym, usd, tick, "2000-01-01")
    P.step(st, h, use_rolls=rolls)
    return [{k: t[k] for k in ("decided", "entry_date", "exit_date", "entry", "exit", "reason", "net_usd", "risk_usd")} for t in st["trades"]]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True); t0 = time.time()
    res: dict = {"data": {}}
    for m, (sym, usd, tick, rolls) in NEW.items():
        h, dropped = history(sym, tick)
        p = CACHE / f"{sym.replace('=', '_')}_since2000.csv"
        res["data"][m] = {"source": f"Yahoo Finance {sym} daily (third-party, unverified, not back-adjusted)", "first": h.date.iat[0],
                          "last": h.date.iat[-1], "rows": len(h), "dropped_inconsistent_bars_at_fetch": dropped,
                          "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "rolls_modelled": rolls}
    jobs = list(NEW.items()) + list(OLD.items())
    with ProcessPoolExecutor(max_workers=4) as ex:
        trades = dict(zip([j[0] for j in jobs], ex.map(run, jobs)))
    # A
    res["A_new_markets"] = {m: describe(trades[m]) for m in NEW}
    a = ("MYM", "M2K")
    pooled = np.array([t["net_usd"] for m in a for t in trades[m]])
    pa = float(stats.ttest_1samp(pooled, 0.0, alternative="greater").pvalue)
    ok = all(res["A_new_markets"][m].get("net_usd", 0) > 0 and res["A_new_markets"][m].get("win_pct", 0) >= 55 for m in a)
    res["A_pooled_p"] = round(pa, 4)
    res["A_verdict"] = ("EVIDENCE OF AN EDGE" if pa < 0.05 else "GENERALISES") if ok else "DOES NOT GENERALISE"
    # B
    from mesone.ingestion.econ_news import load_us_events, scheduled_fomc_days
    ev = load_us_events()
    news_days = set(int(d) for d in ev.loc[ev["event"].isin(NEWS), "day"]) | set(int(d) for d in scheduled_fomc_days(ev))
    b, worse_all, nd_pool, ot_pool = {}, True, [], []
    for m in OLD:
        tr = [t for t in trades[m] if NEWS_FROM <= t["decided"] <= NEWS_TO]
        nd = [t for t in tr if int(t["decided"].replace("-", "")) in news_days]
        ot = [t for t in tr if int(t["decided"].replace("-", "")) not in news_days]
        dn, do = describe(nd), describe(ot)
        b[m] = {"news_dips": dn, "other_dips": do, "all": describe(tr),
                "with_filter_net": do.get("net_usd"), "without_filter_net": describe(tr).get("net_usd")}
        worse_all &= bool(nd) and dn["net_per_trade"] < do["net_per_trade"] and dn["net_usd"] < 0
        nd_pool += [t["net_usd"] / t["risk_usd"] for t in nd]; ot_pool += [t["net_usd"] / t["risk_usd"] for t in ot]
    pb = float(stats.ttest_ind(nd_pool, ot_pool, equal_var=False, alternative="less").pvalue)
    res["B_news_filter"] = b
    res["B_pooled_p_news_dips_worse_in_R"] = round(pb, 4)
    res["B_verdict"] = "HELPS" if worse_all and pb < 0.05 else "NO HELP"
    res["B_news_days_in_calendar"] = len(news_days)
    res["seconds"] = round(time.time() - t0, 1)
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str))
    for m in NEW:
        d = res["A_new_markets"][m]
        print(m, res["data"][m]["first"], {k: d.get(k) for k in ("trades", "win_pct", "avg_win", "avg_loss", "profit_factor", "net_usd", "net_per_trade", "max_drawdown_usd", "p_one_sided_mean_gt_0")})
    print("A:", res["A_verdict"], res["A_pooled_p"])
    for m in OLD:
        print(m, "news", {k: b[m]["news_dips"].get(k) for k in ("trades", "win_pct", "net_usd", "net_per_trade")},
              "other", {k: b[m]["other_dips"].get(k) for k in ("trades", "win_pct", "net_usd", "net_per_trade")})
    print("B:", res["B_verdict"], res["B_pooled_p_news_dips_worse_in_R"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
