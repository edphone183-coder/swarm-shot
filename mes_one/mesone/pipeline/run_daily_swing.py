"""Cycle 009 runner — the 3:1 swing rule on long daily histories (research/PREREGISTRATION_cycle_009.md).

    python -m mesone.pipeline.run_daily_swing

Simulation only.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from mesone.daily.data import load_qqq, load_spy
from mesone.daily.swing import VARIANTS, simulate, summary

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_009"
SPLIT = np.datetime64("2015-01-01")


def main() -> int:
    res = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cycle": "009",
           "banner": "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE", "sets": {}}
    data = {"QQQ": load_qqq(), "SPY": load_spy()}
    for name, b in data.items():
        k = int(np.searchsorted(b.date, SPLIT))
        sets = {"unseen_before_2015": (0, k - 1)}
        if name == "QQQ":
            sets["dev_2015_on"] = (k, len(b.c) - 1)
        for v in VARIANTS:
            tr = simulate(b, v)
            for sname, (a, z) in sets.items():
                s = summary(b, tr, a, z)
                s["period"] = [str(b.date[a]), str(b.date[z])]
                res["sets"].setdefault(f"{name}_{sname}", {})[v] = s
                print(f"{name} {sname} {v}: trades={s['trades']} win={s.get('win_rate')} net=${s['net_usd']} dd=${s.get('max_drawdown_usd')}", flush=True)
    dev = res["sets"]["QQQ_dev_2015_on"]; A = dev["A_baseline"]
    ok = [v for v in VARIANTS[1:] if dev[v]["trades"] and dev[v]["net_usd"] > 0 and dev[v]["win_rate"] > A["win_rate"]
          and dev[v]["max_drawdown_usd"] <= A["max_drawdown_usd"]]
    chosen = max(ok, key=lambda v: dev[v]["win_rate"]) if ok else "A_baseline"
    res["chosen"] = chosen
    res["selection_rule"] = ("on QQQ 2015-2024 only: highest win rate among B, C, D with net above zero, win rate above A "
                             "and drawdown no larger than A; else A")
    uq, us = res["sets"]["QQQ_unseen_before_2015"], res["sets"]["SPY_unseen_before_2015"]
    res["baseline_holds_unseen"] = bool(uq["A_baseline"]["net_usd"] > 0 and us["A_baseline"]["net_usd"] > 0)
    if chosen == "A_baseline":
        res["verdict"] = "NO VARIANT QUALIFIED ON DEVELOPMENT DATA"
    else:
        better = all(u[chosen]["trades"] and u[chosen]["net_usd"] > 0 and u[chosen]["win_rate"] > u["A_baseline"]["win_rate"]
                     and u[chosen]["max_drawdown_usd"] < u["A_baseline"]["max_drawdown_usd"] for u in (uq, us))
        res["verdict"] = "IMPROVED ON UNSEEN YEARS" if better else "NOT IMPROVED ON UNSEEN YEARS"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(res, indent=1))
    print("chosen:", chosen, "| verdict:", res["verdict"], "| baseline holds unseen:", res["baseline_holds_unseen"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
