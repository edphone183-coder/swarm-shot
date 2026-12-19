"""Cycle 026: the RSI(2) rule on intraday NQ bars (research/PREREGISTRATION_cycle_026.md)."""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from mesone.daily.pullback import rsi

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_026"
USD, TICK, STOP_K = 2.0, 0.25, 1.5
COSTS = {"realistic_2.88": 2.88, "official_7": 7.0}


def simulate(o, h, l, c, last) -> list[dict]:
    cs = pd.Series(c)
    trend = cs.rolling(200, min_periods=100).mean().to_numpy()
    ex = cs.rolling(5, min_periods=5).mean().to_numpy()
    r2 = rsi(cs).to_numpy()
    ur = pd.Series(h - l).rolling(20, min_periods=20).median().to_numpy()
    n = len(c); out = []; pos = None; pend = None
    for i in range(n):
        if pend is not None:                                     # enter at this bar's open
            side, dist = pend; pend = None
            fill = o[i]; d = max(TICK, math.ceil(STOP_K * dist / TICK) * TICK)
            pos = {"side": side, "i": i, "fill": fill, "stop": fill - d if side > 0 else fill + d}
        if pos is not None:
            s = pos["side"]; x = None
            if (s > 0 and l[i] <= pos["stop"]) or (s < 0 and h[i] >= pos["stop"]):
                x = (pos["stop"], "stop")
            elif (s > 0 and c[i] > ex[i]) or (s < 0 and c[i] < ex[i]):
                x = (c[i], "exit_avg")
            elif last[i]:
                x = (c[i], "session_end")
            if x is not None:
                out.append({"i": pos["i"], "side": s, "pts": s * (x[0] - pos["fill"]), "risk_pts": abs(pos["fill"] - pos["stop"]), "reason": x[1]})
                pos = None
        if pos is None and not last[i] and np.isfinite(trend[i]) and np.isfinite(r2[i]) and np.isfinite(ur[i]):
            if c[i] > trend[i] and r2[i] < 10:
                pend = (1, ur[i])
            elif c[i] < trend[i] and r2[i] > 90:
                pend = (-1, ur[i])
    return out


def summarize(tr: list[dict], days: int) -> dict:
    if not tr:
        return {"trades": 0}
    pts = np.array([t["pts"] for t in tr])
    res = {"trades": len(tr), "trades_per_day": round(len(tr) / days, 2), "win_pct_gross": round(100 * float((pts > 0).mean()), 1),
           "avg_gross_pts": round(float(pts.mean()), 3), "avg_gross_usd": round(float(pts.mean() * USD), 2),
           "median_risk_usd": round(float(np.median([t["risk_pts"] for t in tr])) * USD, 2)}
    for k, cst in COSTS.items():
        net = pts * USD - cst
        res[k] = {"win_pct": round(100 * float((net > 0).mean()), 1), "net_per_trade": round(float(net.mean()), 2), "net": round(float(net.sum()), 2)}
    return res


def main() -> int:
    from mesone.autoresearch.series import intraday_nq
    OUT.mkdir(parents=True, exist_ok=True); t0 = time.time()
    res = {}
    for minutes in (1, 5, 15):
        s = intraday_nq(minutes)
        tr = simulate(s.o, s.h, s.l, s.c, s.last_of_day)
        yr = pd.DatetimeIndex(s.t).year.to_numpy()
        day = pd.DatetimeIndex(s.t).normalize()
        halves = {"2015_2019": yr <= 2019, "2020_2025": yr >= 2020}
        row = {"all": summarize(tr, int(day.nunique()))}
        for hname, mask in halves.items():
            row[hname] = summarize([t for t in tr if mask[t["i"]]], int(day[mask].nunique()))
        for side, nm in ((1, "longs"), (-1, "shorts")):
            row[nm] = summarize([t for t in tr if t["side"] == side], int(day.nunique()))
        ok7 = all(row[hn].get("official_7", {}).get("net", -1) > 0 for hn in halves)
        ok3 = all(row[hn].get("realistic_2.88", {}).get("net", -1) > 0 for hn in halves)
        row["verdict"] = "WORKS" if ok7 else ("WORKS ONLY AT LOW COST" if ok3 else "FAILS")
        res[f"{minutes}m"] = row
        a = row["all"]
        print(f"{minutes}m: {a['trades']} trades, {a['trades_per_day']}/day, gross win {a['win_pct_gross']}%, gross {a['avg_gross_pts']} pts (${a['avg_gross_usd']}), "
              f"net/trade $2.88: {a['realistic_2.88']['net_per_trade']}, $7: {a['official_7']['net_per_trade']}; "
              f"halves $7: {row['2015_2019'].get('official_7', {}).get('net')}, {row['2020_2025'].get('official_7', {}).get('net')}; "
              f"halves $2.88: {row['2015_2019'].get('realistic_2.88', {}).get('net')}, {row['2020_2025'].get('realistic_2.88', {}).get('net')} -> {row['verdict']}", flush=True)
    res["seconds"] = round(time.time() - t0, 1)
    (OUT / "results.json").write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
