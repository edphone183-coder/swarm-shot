"""Cycle 022: both paper rules on real ES/NQ futures since 2000 (research/PREREGISTRATION_cycle_022.md).

Runs the paper engines day by day with roll handling, one contract, $7 per round trip. The 17R circuit breaker is
switched off for the measurement only (the date it would have paused each ledger is reported).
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

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_022"
CACHE = ROOT / "data" / "raw" / "yahoo_futures_daily"            # git-ignored; third-party data stays local
MARKETS = {"MES": ("ES=F", 5.0, "2019-11-15"), "MNQ": ("NQ=F", 2.0, "2024-01-11")}
RULES = ("C_calm", "rsi2_pullback")
RECENT = "2025-07-18"
SECONDARY = "2001-01-01"
WARMUP_ROWS = 700
BREAKER_R = 17.0


def history(sym: str) -> pd.DataFrame:
    p = CACHE / f"{sym.replace('=', '_')}_since2000.csv"
    if not p.exists():
        from mesone.paper.fetch import fetch_daily
        CACHE.mkdir(parents=True, exist_ok=True)
        fetch_daily(sym, 0.25, rng="since2000", drop_bad=True).to_csv(p, index=False)
    return pd.read_csv(p, dtype={"date": str})


def run_rule(args: tuple) -> list[dict]:
    rule, market, start = args
    from mesone.paper import engine as E, pullback_engine as P
    E.BREAKER_R = float("inf")                       # measurement only; the paper ledgers keep their breaker
    sym, usd, _ = MARKETS[market]
    h = history(sym)
    first = max(0, int(np.searchsorted(h["date"].to_numpy(), start)) - WARMUP_ROWS)
    h = h.iloc[first:].reset_index(drop=True)
    if rule == "C_calm":
        st = E.new_state(market, sym, usd, 0.25, start); E.step(st, h, use_rolls=True)
    else:
        st = P.new_state(market, sym, usd, 0.25, start); P.step(st, h, use_rolls=True)
    return [{k: t[k] for k in ("decided", "entry_date", "exit_date", "entry", "exit", "reason", "net_usd", "risk_usd")} for t in st["trades"]]


def breaker_date(tr: list[dict]) -> str | None:
    eq = peak = 0.0
    for t in tr:
        eq += t["net_usd"] / t["risk_usd"]; peak = max(peak, eq)
        if peak - eq >= BREAKER_R:
            return t["exit_date"]
    return None


def describe(tr: list[dict]) -> dict:
    if not tr:
        return {"trades": 0}
    net = np.array([t["net_usd"] for t in tr]); r = net / np.array([t["risk_usd"] for t in tr])
    w, l = net[net > 0], net[net <= 0]
    eq = np.r_[0, net.cumsum()]
    by_year = pd.Series(net).groupby([t["exit_date"][:4] for t in tr]).sum().round(2).to_dict()
    p = float(stats.ttest_1samp(net, 0.0, alternative="greater").pvalue) if len(net) > 2 else None
    return {"first_decided": tr[0]["decided"], "last_exit": tr[-1]["exit_date"], "trades": len(net), "wins": int(len(w)),
            "win_pct": round(100 * len(w) / len(net), 1), "avg_win": round(float(w.mean()), 2) if len(w) else None,
            "avg_loss": round(float(l.mean()), 2) if len(l) else None,
            "profit_factor": round(float(w.sum() / -l.sum()), 2) if len(l) and l.sum() < 0 else None,
            "net_usd": round(float(net.sum()), 2), "net_per_trade": round(float(net.mean()), 2), "sum_r": round(float(r.sum()), 2),
            "max_drawdown_usd": round(float((np.maximum.accumulate(eq) - eq).max()), 2), "worst_trade": round(float(net.min()), 2),
            "exits": pd.Series([t["reason"] for t in tr]).value_counts().to_dict(), "net_by_year": by_year,
            "p_one_sided_mean_gt_0": round(p, 4) if p is not None else None, "breaker_would_pause_on": breaker_date(tr)}


def combined(a: list[dict], b: list[dict]) -> dict:
    tr = sorted(a + b, key=lambda t: t["exit_date"])
    net = np.array([t["net_usd"] for t in tr]); eq = np.r_[0, net.cumsum()]
    return {"trades": len(tr), "net_usd": round(float(net.sum()), 2), "max_drawdown_usd": round(float((np.maximum.accumulate(eq) - eq).max()), 2)}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    res: dict = {"data": {}}
    for m, (sym, _, _) in MARKETS.items():
        h = history(sym); p = CACHE / f"{sym.replace('=', '_')}_since2000.csv"
        res["data"][m] = {"source": f"Yahoo Finance {sym} daily since 2000 (third-party, unverified, not back-adjusted)",
                          "first": h.date.iat[0], "last": h.date.iat[-1], "rows": len(h), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
    jobs = [(r, m, MARKETS[m][2]) for r in RULES for m in MARKETS] + [(r, m, SECONDARY) for r in RULES for m in MARKETS]
    with ProcessPoolExecutor(max_workers=4) as ex:
        out = dict(zip(jobs, ex.map(run_rule, jobs)))
    prim, sec = {}, {}
    for r in RULES:
        for m in MARKETS:
            tr = out[(r, m, MARKETS[m][2])]
            prim.setdefault(r, {})[m] = {"all": describe(tr), "from_2025_07_18": describe([t for t in tr if t["decided"] >= RECENT]),
                                         "before_2025_07_18": describe([t for t in tr if t["decided"] < RECENT])}
            sec.setdefault(r, {})[m] = describe(out[(r, m, SECONDARY)])
        pooled = np.array([t["net_usd"] for m in MARKETS for t in out[(r, m, MARKETS[m][2])]])
        p = float(stats.ttest_1samp(pooled, 0.0, alternative="greater").pvalue)
        holds = all(prim[r][m]["all"].get("net_usd", 0) > 0 for m in MARKETS)
        if r == "rsi2_pullback":
            holds = holds and all(prim[r][m]["all"].get("win_pct", 0) >= 55 for m in MARKETS)
        prim[r]["pooled_p_one_sided"] = round(p, 4)
        prim[r]["verdict"] = ("EVIDENCE OF AN EDGE" if p < 0.05 else "HOLDS UP") if holds else "FAILS"
    res["primary_unseen"] = prim
    res["secondary_since_2001_mostly_seen"] = sec
    res["both_rules_together_primary"] = {m: combined(out[("C_calm", m, MARKETS[m][2])], out[("rsi2_pullback", m, MARKETS[m][2])]) for m in MARKETS}
    res["rsi2_median_risk_per_contract_last_2y"] = {m: round(float(np.median([t["risk_usd"] for t in out[("rsi2_pullback", m, MARKETS[m][2])]
                                                                             if t["decided"] >= "2024-12-19"] or [np.nan])), 2) for m in MARKETS}
    res["chatgpt_bot_supplied_v132_delay1"] = {"trades": 307, "win_pct": 57.98, "net_usd": 4767.25, "net_per_trade": 15.53,
                                               "status": "SUPPLIED, NOT REPRODUCED (in-sample, ~800 sessions reused across ~132 versions)"}
    res["seconds"] = round(time.time() - t0, 1)
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({r: {m: {k: prim[r][m]["all"].get(k) for k in ("trades", "win_pct", "net_usd", "net_per_trade", "max_drawdown_usd", "p_one_sided_mean_gt_0")}
                          for m in MARKETS} | {"verdict": prim[r]["verdict"], "p": prim[r]["pooled_p_one_sided"]} for r in RULES}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
