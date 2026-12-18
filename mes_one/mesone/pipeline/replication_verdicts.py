"""Verdicts for research/PREREGISTRATION_cycle_002.md, computed from the runner's results file.

Written and committed before cycle 002 was run, so the pass/fail logic cannot bend to the results.
Usage: python -m mesone.pipeline.replication_verdicts reports/cycle_002/results_full.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

Z_BAR = 2.5


def verdicts(full: dict) -> list[dict]:
    d = full["dashboard"]
    names = [c["name"] for c in full["candidates"]] if full.get("candidates") else []
    edge = {(r["strategy"], r["split"]): r for r in d["edge_diagnostics"]}
    rows = {(r["name"], r["split"]): r for r in d["strategies"]}
    out = []

    qualified = [c["name"] for c in full.get("candidates", []) if c.get("qualifies")]
    out.append({"id": "R1", "supported": bool(qualified),
                "evidence": {"qualifying": qualified,
                             "research_net": {n: rows[(n, "research")]["net"] for n in names if (n, "research") in rows},
                             "research_net_excl_best3": {c["name"]: c.get("excl_best3") for c in full.get("candidates", [])}}})

    r2 = []
    for (name, split), r in edge.items():
        if split != "research" or name == "all_combined":
            continue
        h = edge.get((name, "holdout"))
        if r["z_vs_random_walk"] is not None and r["z_vs_random_walk"] >= Z_BAR and h and (h["z_vs_random_walk"] or 0) > 0:
            r2.append(name)
    out.append({"id": "R2", "supported": bool(r2),
                "evidence": {"passing": r2, "z": {f"{n}|{s}": round(r["z_vs_random_walk"], 2)
                                                  for (n, s), r in edge.items() if r["z_vs_random_walk"] is not None},
                             "observed_vs_random": {f"{n}|{s}": [round(r["target_rate_observed"], 4),
                                                                 round(r["target_rate_random_walk"], 4), r["n"]]
                                                    for (n, s), r in edge.items()}}})

    tp = edge.get(("trend_pullback", "research"), {})
    ci = tp.get("pre_cost_ticks_per_day") or {}
    out.append({"id": "R3", "supported": bool(ci.get("lo") is not None and ci["lo"] > 0), "evidence": ci})

    ml = d.get("ml") or {}
    aci = ml.get("auc_ci") or [None, None]
    out.append({"id": "R4", "supported": bool(aci[0] is not None and aci[0] > 0.5 and (ml.get("brier_skill") or 0) > 0),
                "evidence": {"auc": ml.get("auc"), "auc_ci": aci, "brier_skill": ml.get("brier_skill"),
                             "n_tested": ml.get("n_tested"), "gbm": ml.get("gbm")}})

    gate = ml.get("gate") or {}
    sci = gate.get("selection_ci") or [None, None]
    out.append({"id": "R5", "supported": bool(sci[0] is not None and sci[0] > 0),
                "evidence": {k: gate.get(k) for k in ("ungated_total_r", "gated_total_r", "ungated_n", "gated_n",
                                                      "selection_ci")}})

    orb = [m for m in d["scenario_matrix"] if m["strategy"] == "orb" and m["cost"] == 7.0]
    out.append({"id": "R6", "supported": None, "evidence": [{k: m[k] for k in ("split", "delay", "completed", "net")}
                                                           for m in orb]})
    return out


def main(argv=None) -> int:
    path = Path((argv or sys.argv[1:])[0])
    res = verdicts(json.loads(path.read_text()))
    (path.parent / "replication_verdicts.json").write_text(json.dumps(res, indent=1))
    for r in res:
        print(r["id"], "SUPPORTED" if r["supported"] else ("diagnostic" if r["supported"] is None else "not supported"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
