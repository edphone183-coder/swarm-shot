"""Cycle 014 runner: chart patterns and chart look-alikes vs the C_calm 3:1 rule (research/PREREGISTRATION_cycle_014.md)."""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from mesone.daily import patterns as P
from mesone.daily import swing
from mesone.daily.data import load_qqq, load_spy
from mesone.evaluation.stats import wilson_interval

REAL = {"QQQ": 2.88, "SPY": 4.38}


def book(net: np.ndarray) -> dict:
    if not len(net):
        return {"trades": 0, "net_usd": 0.0, "max_dd": 0.0, "net_per_dd": None}
    w = net > 0
    eq = np.concatenate([[0.0], np.cumsum(net)])
    dd = float(np.max(np.maximum.accumulate(eq) - eq))
    lo, hi = wilson_interval(int(w.sum()), len(net))
    return {"trades": len(net), "win_pct": round(100 * w.mean(), 1), "win95": [round(100 * lo, 1), round(100 * hi, 1)],
            "net_usd": round(float(net.sum()), 2), "max_dd": round(dd, 2),
            "net_per_dd": round(float(net.sum()) / dd, 3) if dd > 0 else None}


def main() -> int:
    res = {}
    for b in (load_qqq(), load_spy()):
        base = np.array([t.net_usd for t in swing.simulate(b, "C_calm")])
        res[b.name] = {"C_calm_3to1": book(base)}
        for name, sig in (("chart_patterns", P.pattern_signals(b)), ("chart_lookalike", P.lookalike_signals(b))):
            tr = P.simulate(b, sig)
            net = np.array([t.net_usd for t in tr])
            r = book(net)
            r["net_real_cost"] = round(float(net.sum() + len(net) * (7.0 - REAL[b.name])), 2)
            r["longs"] = sum(t.side > 0 for t in tr); r["shorts"] = sum(t.side < 0 for t in tr)
            r["by_signal"] = pd.Series(net).groupby([t.why.split(" ")[0] for t in tr]).agg(["size", "sum"]).round(2).to_dict("index") if tr else {}
            r["by_side"] = {s: book(net[[t.side == k for t in tr]]) for s, k in (("long", 1), ("short", -1))} if tr else {}
            r["ended_at"] = pd.Series([t.reason for t in tr]).value_counts().to_dict()
            res[b.name][name] = r
    verdict = {}
    for name in ("chart_patterns", "chart_lookalike"):
        m1 = all(res[k][name]["net_usd"] > 0 for k in res)
        m2 = all((res[k][name]["net_per_dd"] or -1e9) >= res[k]["C_calm_3to1"]["net_per_dd"] for k in res)
        verdict[name] = "PASSED" if m1 and m2 else "FAILED (" + ", ".join(
            x for x, ok in (("net not above $0 on both", m1), ("net per drawdown below C_calm", m2)) if not ok) + ")"
    res["verdict"] = verdict
    text = json.dumps(res, indent=1, default=str)
    print(text)
    if len(sys.argv) > 1:
        open(sys.argv[1], "w").write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
