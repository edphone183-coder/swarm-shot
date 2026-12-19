"""Cycle 023: can the RSI(2) rule fit a $10,000 account? (research/PREREGISTRATION_cycle_023.md)"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from mesone.pipeline.run_futures_check import MARKETS, describe, history

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_023"
KS = (0.5, 0.75, 1.0, 1.5, 2.0)
CAP = 200.0
SEARCH_START = "2001-01-01"
LAST_2Y = "2024-12-19"
START_EQ, BUDGET, MARGIN, MAX_MARGIN_USE = 10_000.0, 0.02, 2_500.0, 0.5


def run(args: tuple) -> list[dict]:
    k, capped, market = args
    from mesone.paper import engine as E, pullback_engine as P
    E.BREAKER_R = float("inf")
    sym, usd, _ = MARKETS[market]
    h = history(sym)
    st = P.new_state(market, sym, usd, 0.25, SEARCH_START, stop_ranges=k, max_risk_usd=CAP if capped else None)
    P.step(st, h, use_rolls=True)
    return [{x: t[x] for x in ("decided", "entry_date", "exit_date", "entry", "exit", "reason", "net_usd", "risk_usd")} for t in st["trades"]]


def replay(tr: list[dict]) -> dict:
    eq = peak = START_EQ; dd = 0.0; taken = rejected = 0
    for t in tr:
        n = min(int(BUDGET * eq // t["risk_usd"]), int(MAX_MARGIN_USE * eq // MARGIN))
        if n <= 0:
            rejected += 1; continue
        taken += 1; eq += n * t["net_usd"]; peak = max(peak, eq); dd = max(dd, 1 - eq / peak)
    return {"start": START_EQ, "end": round(eq, 2), "taken": taken, "rejected": rejected, "max_dd_pct": round(100 * dd, 1),
            "out_of_business": eq < 5_000}


def name(k: float, capped: bool) -> str:
    return f"stop_{k}x" + ("_cap200" if capped else "")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True); t0 = time.time()
    jobs = [(k, c, m) for k in KS for c in (False, True) for m in MARKETS]
    with ProcessPoolExecutor(max_workers=4) as ex:
        res = dict(zip(jobs, ex.map(run, jobs)))
    table, qualified = {}, []
    for k in KS:
        for c in (False, True):
            v = name(k, c); row = {}
            for m, (_, _, check_start) in MARKETS.items():
                tr = res[(k, c, m)]
                s = [t for t in tr if t["decided"] < check_start]; ch = [t for t in tr if t["decided"] >= check_start]
                recent = [t for t in tr if t["decided"] >= LAST_2Y]
                row[m] = {"search": describe(s) | {"median_risk": round(float(np.median([t["risk_usd"] for t in s])), 2) if s else None},
                          "check": describe(ch) | {"median_risk": round(float(np.median([t["risk_usd"] for t in ch])), 2) if ch else None},
                          "last_2y": {"trades": len(recent), "fit_200": sum(t["risk_usd"] <= CAP + 0.25 * MARKETS[m][1] for t in recent),
                                      "median_risk": round(float(np.median([t["risk_usd"] for t in recent])), 2) if recent else None}}
            row["MES"]["replay_10k_2pct_check"] = replay([t for t in res[(k, c, "MES")] if t["decided"] >= MARKETS["MES"][2]])
            row["MES"]["replay_10k_2pct_search"] = replay([t for t in res[(k, c, "MES")] if t["decided"] < MARKETS["MES"][2]])
            table[v] = row
            fits = c or (row["MES"]["search"].get("median_risk") or 1e9) <= CAP
            if (fits and all(row[m]["search"].get("net_usd", 0) > 0 for m in MARKETS) and row["MES"]["search"].get("trades", 0) >= 100):
                qualified.append((row["MES"]["search"]["net_usd"], v))
    chosen = max(qualified)[1] if qualified else None
    verdict = "NO FIT"
    if chosen:
        ch = table[chosen]["MES"]["check"]; rp = table[chosen]["MES"]["replay_10k_2pct_check"]
        ok = ch.get("trades", 0) >= 20 and ch.get("net_usd", 0) > 0 and ch.get("win_pct", 0) >= 55 and rp["end"] > START_EQ
        verdict = "FITS" if ok else "DOES NOT FIT"
    out = {"variants": table, "qualified_on_search": [v for _, v in sorted(qualified, reverse=True)], "chosen": chosen,
           "verdict": verdict, "seconds": round(time.time() - t0, 1)}
    (OUT / "results.json").write_text(json.dumps(out, indent=1, default=str))
    for v, row in table.items():
        print(v, *(f"{m}: S {row[m]['search'].get('trades')}/{row[m]['search'].get('win_pct')}%/${row[m]['search'].get('net_usd')} risk {row[m]['search'].get('median_risk')}"
                   f" | C {row[m]['check'].get('trades')}/{row[m]['check'].get('win_pct')}%/${row[m]['check'].get('net_usd')} | 2y fit {row[m]['last_2y']['fit_200']}/{row[m]['last_2y']['trades']}"
                   for m in MARKETS), "| 10k:", row["MES"]["replay_10k_2pct_check"])
    print("qualified:", out["qualified_on_search"], "chosen:", chosen, "verdict:", verdict)
    return 0


if __name__ == "__main__":
    sys.exit(main())
