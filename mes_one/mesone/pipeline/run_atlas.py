"""Cycle 016: the pattern atlas (research/PREREGISTRATION_cycle_016.md)."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

from mesone.autoresearch import engine as E, indicators as I, patterns as PT
from mesone.pipeline.run_autoresearch import builders

OUT = Path(__file__).resolve().parents[2] / "reports" / "cycle_016"
STOPS = ("range", "structure", "wide")
TOP, ALPHA = 20, 0.05


def min_trades(name: str) -> int:
    return 60 if name.startswith("NQ_") else (12 if name.endswith("_1w") else 25)


def pval(idx, side, oc) -> float:
    if len(idx) < 3:
        return 1.0
    r = oc.net[side][idx] / oc.risk[side][idx]
    return float(sps.ttest_1samp(r, 0.0, alternative="greater").pvalue)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows, keep = [], {}
    for name, build in builders():
        t0 = time.time()
        s = build()
        feats = I.compute(s)
        pats = {**PT.candles(s), **PT.chart_patterns(s)}
        conds = PT.conditions(s, feats)
        for stop in STOPS:
            oc = E.outcomes(s, stop=stop)
            keep[(name, stop)] = oc
            for pname, (pm, sides) in pats.items():
                for side in sides:
                    for cname, cm in conds.items():
                        idx = E.take(pm & cm, side, oc, 0)
                        st = E.stats(idx, side, oc)
                        rows.append({"chart": name, "pattern": pname, "side": "BUY" if side > 0 else "SELL", "condition": cname,
                                     "stop": stop, **{f"search_{k}": v for k, v in st.items()}})
        print(f"{name}: {len(s)} bars, {sum(int(m.sum()) for m, _ in pats.values())} pattern signals, {time.time() - t0:.0f}s", flush=True)
        keep[name] = (pats, conds)
    atlas = pd.DataFrame(rows)
    atlas["qualifies"] = (atlas.search_net_usd > 0) & (atlas.search_trades >= atlas.chart.map(min_trades)) & np.isfinite(atlas.search_t)
    atlas.to_csv(OUT / "atlas.csv", index=False)
    top = atlas[atlas.qualifies].sort_values("search_t", ascending=False).head(TOP).copy()
    checks = []
    for _, r in top.iterrows():
        pats, conds = keep[r.chart]
        side = 1 if r.side == "BUY" else -1
        oc = keep[(r.chart, r.stop)]
        mask = pats[r.pattern][0] & conds[r.condition]
        idx = E.take(mask, side, oc, 1)
        st = E.stats(idx, side, oc); p = pval(idx, side, oc)
        ok = st["trades"] >= min_trades(r.chart) / 3 and st["net_usd"] > 0 and p < ALPHA / TOP
        checks.append({**r.to_dict(), **{f"check_{k}": v for k, v in st.items()}, "check_p": round(p, 5), "survives": bool(ok),
                       "_mask": mask, "_side": side, "_oc": oc})
    surv = [c for c in checks if c["survives"]]
    for c in surv:
        idx = E.take(c["_mask"], c["_side"], c["_oc"], 2)
        st = E.stats(idx, c["_side"], c["_oc"]); p = pval(idx, c["_side"], c["_oc"])
        c.update({f"exam_{k}": v for k, v in st.items()}); c["exam_p"] = round(p, 5)
        c["passed"] = bool(st["net_usd"] > 0 and p < ALPHA / len(surv))
    clean = [{k: v for k, v in c.items() if not k.startswith("_")} for c in checks]
    summary = {"cells": len(atlas), "qualifying_on_search": int(atlas.qualifies.sum()),
               "qualifying_share": round(float(atlas.qualifies.mean()), 4), "checked": len(checks),
               "survived_check": len(surv), "passed_exam": sum(1 for c in surv if c.get("passed")),
               "by_stop": atlas.groupby("stop").agg(cells=("qualifies", "size"), qualifying=("qualifies", "sum"),
                                                    mean_search_r=("search_mean_r", "mean")).round(4).to_dict("index"),
               "by_chart": atlas.groupby("chart").agg(cells=("qualifies", "size"), qualifying=("qualifies", "sum")).to_dict("index"),
               "top": clean}
    (OUT / "results.json").write_text(json.dumps(summary, indent=1, default=str))
    print(json.dumps({k: v for k, v in summary.items() if k != "top"}, indent=1, default=str))
    for c in clean:
        print(f"{c['chart']:7s} {c['side']:4s} {c['pattern']:22s} {c['condition']:14s} {c['stop']:9s} | search n {c['search_trades']:4d} "
              f"win {c['search_win_pct']:5.1f} ${c['search_net_usd']:9,.0f} t {c['search_t']:.2f} | check n {c['check_trades']:4d} "
              f"win {c['check_win_pct']:5.1f} ${c['check_net_usd']:9,.0f} p {c['check_p']:.4f} {'SURVIVES' if c['survives'] else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
