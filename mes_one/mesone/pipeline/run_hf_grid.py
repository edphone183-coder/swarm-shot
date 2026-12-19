"""Cycles 028-029: high-frequency RSI(2) grid, and one month with $1,000 (research/PREREGISTRATION_cycle_028/029.md)."""
from __future__ import annotations

import itertools
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from mesone.daily.pullback import rsi

ROOT = Path(__file__).resolve().parents[2]
USD, TICK = 2.0, 0.25
COSTS = {"realistic_2.88": 2.88, "official_7": 7.0}
GRID = list(itertools.product((10, 5), (5, 10, 20), (1.5, 3.0), (False, True)))   # rsi_low, exit_avg, stop_k, daily_trend


def simulate(s, rsi_low=10, exit_avg=5, stop_k=1.5, daily_trend=False) -> list[dict]:
    o, h, l, c, last = s.o, s.h, s.l, s.c, s.last_of_day
    cs = pd.Series(c)
    trend = cs.rolling(200, min_periods=100).mean().to_numpy()
    ex = cs.rolling(exit_avg, min_periods=exit_avg).mean().to_numpy()
    r2 = rsi(cs).to_numpy()
    ur = pd.Series(h - l).rolling(20, min_periods=20).median().to_numpy()
    dt = s.context["prev_day_dist_sma200"]
    n = len(c); out = []; pos = None; pend = None
    for i in range(n):
        if pend is not None:
            side, dist = pend; pend = None
            fill = o[i]; d = max(TICK, math.ceil(stop_k * dist / TICK) * TICK)
            pos = (side, i, fill, fill - d if side > 0 else fill + d)
        if pos is not None:
            side, i0, fill, stop = pos; x = None
            if (side > 0 and l[i] <= stop) or (side < 0 and h[i] >= stop):
                x = stop
            elif (side > 0 and c[i] > ex[i]) or (side < 0 and c[i] < ex[i]) or last[i]:
                x = c[i]
            if x is not None:
                out.append({"i": i0, "j": i, "side": side, "pts": side * (x - fill), "risk_pts": abs(fill - stop)})
                pos = None
        if pos is None and not last[i] and np.isfinite(trend[i]) and np.isfinite(r2[i]) and np.isfinite(ur[i]):
            up_ok = not daily_trend or (np.isfinite(dt[i]) and dt[i] > 0)
            dn_ok = not daily_trend or (np.isfinite(dt[i]) and dt[i] < 0)
            if up_ok and c[i] > trend[i] and r2[i] < rsi_low:
                pend = (1, ur[i])
            elif dn_ok and c[i] < trend[i] and r2[i] > 100 - rsi_low:
                pend = (-1, ur[i])
    return out


def stats_for(tr: list[dict], days: int) -> dict:
    if not tr:
        return {"trades": 0, "trades_per_day": 0.0}
    pts = np.array([t["pts"] for t in tr])
    d = {"trades": len(tr), "trades_per_day": round(len(tr) / days, 2), "win_pct_gross": round(100 * float((pts > 0).mean()), 1),
         "gross_per_trade_usd": round(float(pts.mean() * USD), 2)}
    for k, cst in COSTS.items():
        d[k] = round(float((pts * USD - cst).sum()), 2)
    return d


def cycle_028(s) -> dict:
    yr = pd.DatetimeIndex(s.t).year.to_numpy(); day = pd.DatetimeIndex(s.t).normalize()
    S, C = yr <= 2020, yr >= 2021
    dS, dC = int(day[S].nunique()), int(day[C].nunique())
    rows = []
    for rl, ea, sk, dtr in GRID:
        tr = simulate(s, rl, ea, sk, dtr)
        name = f"rsi{rl}_exit{ea}_stop{sk}x" + ("_daily_trend" if dtr else "")
        rows.append({"version": name, "params": [rl, ea, sk, dtr], "search": stats_for([t for t in tr if S[t["i"]]], dS),
                     "check": stats_for([t for t in tr if C[t["i"]]], dC)})
        print(name, rows[-1]["search"], flush=True)
    ok = [r for r in rows if r["search"]["trades_per_day"] >= 10 and r["search"].get("realistic_2.88", -1) > 0]
    chosen = max(ok, key=lambda r: r["search"]["realistic_2.88"]) if ok else None
    if chosen is None:
        verdict = "NO VERSION"
    else:
        ch = chosen["check"]
        verdict = "WORKS" if ch.get("official_7", -1) > 0 and ch.get("realistic_2.88", -1) > 0 else (
            "WORKS ONLY AT LOW COST" if ch.get("realistic_2.88", -1) > 0 else "FAILS")
    best_gross = max(rows, key=lambda r: r["search"].get("gross_per_trade_usd", -99))
    return {"versions": rows, "chosen": chosen["version"] if chosen else None, "verdict": verdict,
            "best_gross_per_trade_search": {"version": best_gross["version"], **best_gross["search"]}}


def cycle_029(s, params) -> dict:
    tr = simulate(s, *params)
    t = pd.DatetimeIndex(s.t)
    month = t.strftime("%Y-%m").to_numpy(); day = t.strftime("%Y-%m-%d").to_numpy()
    res = {"rule": params, "margin_assumed_per_contract": 100.0, "months": {}}
    for k, cst in COSTS.items():
        ends, blown, daily, n_tr, wins, n_days = [], 0, [], 0, 0, 0
        for mth in sorted(set(month[t.year >= 2021])):
            eq = 1000.0; dead = False; by_day = {}
            for x in (x for x in tr if month[x["i"]] == mth):
                if dead:
                    break
                pnl = x["pts"] * USD - cst
                eq += pnl; n_tr += 1; wins += pnl > 0
                by_day[day[x["i"]]] = by_day.get(day[x["i"]], 0.0) + pnl
                if eq < 100.0:
                    dead = True
            ends.append(eq); blown += dead; daily += list(by_day.values())
            n_days += int(len(set(day[month == mth])))
        e = np.array(ends)
        res["months"][k] = {"months": len(e), "trades_per_day": round(n_tr / n_days, 2), "win_pct": round(100 * wins / max(n_tr, 1), 1),
                            "median_end": round(float(np.median(e)), 2), "p10_end": round(float(np.percentile(e, 10)), 2),
                            "p90_end": round(float(np.percentile(e, 90)), 2), "best_end": round(float(e.max()), 2),
                            "worst_end": round(float(e.min()), 2), "pct_months_above_1000": round(100 * float((e > 1000).mean()), 1),
                            "pct_months_blown": round(100 * blown / len(e), 1), "avg_day": round(float(np.mean(daily)), 2),
                            "worst_day": round(float(np.min(daily)), 2), "best_day": round(float(np.max(daily)), 2)}
    return res


def main() -> int:
    from mesone.autoresearch.series import intraday_nq
    t0 = time.time()
    s = intraday_nq(1)
    out28 = ROOT / "reports" / "cycle_028"; out28.mkdir(parents=True, exist_ok=True)
    r28 = cycle_028(s); r28["seconds"] = round(time.time() - t0, 1)
    (out28 / "results.json").write_text(json.dumps(r28, indent=1))
    print("CHOSEN", r28["chosen"], r28["verdict"], "best gross", r28["best_gross_per_trade_search"], flush=True)
    params = next(r["params"] for r in r28["versions"] if r["version"] == r28["chosen"]) if r28["verdict"] == "WORKS" else [10, 5, 1.5, False]
    out29 = ROOT / "reports" / "cycle_029"; out29.mkdir(parents=True, exist_ok=True)
    r29 = cycle_029(s, params)
    r29["daily_main_rule_with_1000"] = ("cannot trade: one micro contract's overnight margin (placeholder $2,500 MES) exceeds $1,000, "
                                        "and the median risk per contract ($493-$1,513 at 2.0x, cycle 025) is half or more of the account")
    (out29 / "results.json").write_text(json.dumps(r29, indent=1))
    print(json.dumps(r29["months"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
