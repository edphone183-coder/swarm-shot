"""Cycle 020 runner (research/PREREGISTRATION_cycle_020.md)."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

from mesone.autoresearch import generalize as G, series as S
from mesone.daily import swing
from mesone.daily.data import load_qqq, load_spy

OUT = Path(__file__).resolve().parents[2] / "reports" / "cycle_020"


def book(m: G.Market, trades: list[tuple[int, int]]) -> dict:
    if not trades:
        return {"trades": 0, "net_usd": 0.0, "p": 1.0}
    net = np.array([m.oc.net[s][i] for i, s in trades]); r = np.array([m.oc.net[s][i] / m.oc.risk[s][i] for i, s in trades])
    e = np.r_[0, r.cumsum()]; ed = np.r_[0, net.cumsum()]
    p = float(sps.ttest_1samp(r, 0, alternative="greater").pvalue) if len(r) > 2 else 1.0
    return {"trades": len(r), "longs": sum(1 for _, s in trades if s > 0), "win_pct": round(100 * float((net > 0).mean()), 1),
            "net_usd": round(float(net.sum()), 2), "sum_r": round(float(r.sum()), 2), "dd_r": round(float((np.maximum.accumulate(e) - e).max()), 2),
            "dd_usd": round(float((np.maximum.accumulate(ed) - ed).max()), 2), "p": round(p, 5),
            "r_per_dd": round(float(r.sum() / max((np.maximum.accumulate(e) - e).max(), 1e-9)), 3)}


def main_rule(b, first_day) -> dict:
    tr = [t for t in swing.simulate(b, "C_calm") if pd.Timestamp(b.date[t.decided]) >= first_day]
    r = np.array([t.r for t in tr]); e = np.r_[0, r.cumsum()]
    dd = float((np.maximum.accumulate(e) - e).max())
    return {"trades": len(tr), "net_usd": round(float(sum(t.net_usd for t in tr)), 2), "sum_r": round(float(r.sum()), 2),
            "dd_r": round(dd, 2), "r_per_dd": round(float(r.sum() / max(dd, 1e-9)), 3)}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    mk = [G.Market(S.daily("QQQ")), G.Market(S.daily("SPY"))]
    raw = {"QQQ_1d": load_qqq(), "SPY_1d": load_spy()}
    print(f"built in {time.time() - t0:.0f}s", flush=True)
    rules = G.robust_rules(mk)
    print(f"robust rules: {len(rules)} ({time.time() - t0:.0f}s)", flush=True)
    res = {"robust_rules": [{"side": "BUY" if s > 0 else "SELL", "conditions": [f"{k} in quintiles {b[0] + 1}-{b[1] + 1}" for k, b in c]} for s, c in rules]}
    probs = G.walkforward(mk)
    print(f"walk-forward done ({time.time() - t0:.0f}s)", flush=True)
    verdict = {}
    for m in mk:
        nm = m.s.name
        masks = G.ensemble_mask(m, rules)
        ens = book(m, G.trade_two_sided(m, masks, m.a, m.n))
        p = probs[nm]
        best = np.where(np.nan_to_num(p[1], nan=-1) >= np.nan_to_num(p[-1], nan=-1), 1, -1)
        pb = np.where(best > 0, p[1], p[-1])
        wmask = {1: (best > 0) & (np.nan_to_num(pb, nan=0) >= G.P_MIN), -1: (best < 0) & (np.nan_to_num(pb, nan=0) >= G.P_MIN)}
        lo = int(np.searchsorted(pd.DatetimeIndex(m.s.t), pd.Timestamp(f"{G.FIRST_YEAR}-01-01")))
        wf = book(m, G.trade_two_sided(m, wmask, lo, m.n))
        res[nm] = {"ensemble": {"from": str(m.s.t[m.a]), **ens, "main_rule_same_years": main_rule(raw[nm], pd.Timestamp(m.s.t[m.a]))},
                   "walkforward_gbm": {"from": str(m.s.t[lo]), **wf, "main_rule_same_years": main_rule(raw[nm], pd.Timestamp(m.s.t[lo]))}}
    for meth in ("ensemble", "walkforward_gbm"):
        rows = [res[m.s.name][meth] for m in mk]
        passed = all(r["net_usd"] > 0 and r["p"] < 0.025 for r in rows)
        beats = passed and all(r["r_per_dd"] > r["main_rule_same_years"]["r_per_dd"] for r in rows)
        verdict[meth] = "PASSED and BEATS THE MAIN RULE" if beats else ("PASSED" if passed else "FAILED")
    res["verdict"] = verdict
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if k != "robust_rules"}, indent=1, default=str))
    print("robust rules:", json.dumps(res["robust_rules"][:30], indent=0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
