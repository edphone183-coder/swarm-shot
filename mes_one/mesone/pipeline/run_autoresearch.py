"""Cycle 015: run the automatic research loop on every chart (research/PREREGISTRATION_cycle_015.md)."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

from mesone.autoresearch import engine as E, indicators as I, search as R, series as S

OUT = Path(__file__).resolve().parents[2] / "reports" / "cycle_015"
N_CHECKS = 50          # 10 rules x 5 series (Bonferroni)


def builders():
    return [("NQ_15m", lambda: S.intraday_nq(15)), ("NQ_60m", lambda: S.intraday_nq(60)),
            ("QQQ_1d", lambda: S.daily("QQQ")), ("SPY_1d", lambda: S.daily("SPY")), ("QQQ_1w", lambda: S.weekly("QQQ"))]


def main(shape: str = "3to1", out: Path = OUT, min_win: float | None = None) -> int:
    OUT = out
    OUT.mkdir(parents=True, exist_ok=True)
    logf = open(OUT / "run.log", "w")

    def log(msg):
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        print(line, flush=True); logf.write(line + "\n"); logf.flush()

    results = {}
    for name, build in builders():
        t0 = time.time()
        s = build()
        oc = E.outcomes(s, shape=shape)
        lab = R.Lab(name, I.compute(s), oc, min_win=min_win)
        log(f"{name}: {len(s)} bars {s.t[0]} .. {s.t[-1]}, {len(lab.indicators)} indicators")
        res = R.run(lab, log=log)
        top = []
        for rule in res["top"]:
            row = {"rule": R.describe(rule), "search": lab.evaluate(rule, 0), "check": lab.evaluate(rule, 1),
                   "check_p": round(R.p_value(rule, lab, 1), 5)}
            c = row["check"]
            row["survives_check"] = bool(c["trades"] >= R.min_trades(name) / 3 and c["net_usd"] > 0 and row["check_p"] < 0.05 / N_CHECKS
                                         and (min_win is None or c["win_pct"] >= min_win))
            top.append((rule, row))
        survivors = [x for x in top if x[1]["survives_check"]]
        for rule, row in survivors:                                       # exam: survivors only, once
            row["exam"] = lab.evaluate(rule, 2)
            row["exam_p"] = round(R.p_value(rule, lab, 2), 5)
            row["passed"] = bool(row["exam"]["net_usd"] > 0 and row["exam_p"] < 0.05 / len(survivors)
                                 and (min_win is None or row["exam"]["win_pct"] >= min_win))
        n = len(s); a, b = E.part_bounds(n)
        results[name] = {
            "bars": n, "parts": {"search": [str(s.t[0]), str(s.t[a - 1])], "check": [str(s.t[a]), str(s.t[b - 1])],
                                 "exam": [str(s.t[b]), str(s.t[-1])]},
            "rules_tried": res["rules_tried"], "generations": res["history"], "top": [r for _, r in top],
            "survivors": len(survivors), "passed": sum(1 for _, r in survivors if r.get("passed")),
            "lessons_worst": [{"indicator": k, "tried": t, "helped": g} for k, t, g in res["lessons"][:8]],
            "lessons_best": [{"indicator": k, "tried": t, "helped": g} for k, t, g in res["lessons"][-8:][::-1]],
            "seconds": round(time.time() - t0, 1)}
        log(f"{name}: tried {res['rules_tried']} rules; best search t {top[0][1]['search']['t'] if top else 'n/a'}; "
            f"survived check {len(survivors)}; passed exam {results[name]['passed']}")
        (OUT / "results.json").write_text(json.dumps(results, indent=1, default=str))
    total = sum(r["rules_tried"] for r in results.values())
    log(f"TOTAL rules tried {total}; passed {sum(r['passed'] for r in results.values())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
