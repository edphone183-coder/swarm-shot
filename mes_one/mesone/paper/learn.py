"""The paper trader's learning rule (research/PREREGISTRATION_cycle_010.md).

Learning happens only from paper trades, i.e. from days that had not happened when the rule was fixed.
Once per calendar month the versions are compared, both markets pooled. The main version changes only if
another version has at least MIN_TRADES closed paper trades (the main one too), more net profit, at least
the same win rate and no larger drawdown. Every switch is logged; earlier results are never rewritten.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from mesone.paper.engine import RULE

MIN_TRADES = 50


def load_main(d: Path) -> dict:
    p = d / "main.json"
    return json.loads(p.read_text()) if p.exists() else {"main": RULE, "history": [], "last_review_month": None}


def pooled(d: Path, markets, variant: str) -> dict:
    trades = []
    for m in markets:
        p = d / (f"ledger_{m}.json" if variant == RULE else f"ledger_{m}_{variant}.json")
        if p.exists():
            trades += json.loads(p.read_text())["trades"]
    trades.sort(key=lambda t: (t["exit_date"], t["entry_date"]))
    net = np.array([t["net_usd"] for t in trades]) if trades else np.zeros(0)
    eq = np.concatenate([[0.0], np.cumsum(net)])
    return {"trades": len(trades), "wins": int((net > 0).sum()), "win_rate": float((net > 0).mean()) if len(net) else None,
            "net_usd": round(float(net.sum()), 2), "max_drawdown_usd": round(float(np.max(np.maximum.accumulate(eq) - eq)), 2)}


def review(d: Path, markets, variants) -> str | None:
    st = load_main(d)
    dates = []
    for m in markets:
        p = d / f"ledger_{m}.json"
        if p.exists() and json.loads(p.read_text())["last_processed_date"]:
            dates.append(json.loads(p.read_text())["last_processed_date"])
    if not dates:
        return None
    today = max(dates); month = today[:7]
    if st["last_review_month"] == month:
        return None
    st["last_review_month"] = month
    cur = st["main"]; base = pooled(d, markets, cur)
    best = None
    if base["trades"] >= MIN_TRADES:
        for v in variants:
            if v == cur:
                continue
            s = pooled(d, markets, v)
            if (s["trades"] >= MIN_TRADES and s["net_usd"] > base["net_usd"] and s["win_rate"] >= base["win_rate"]
                    and s["max_drawdown_usd"] <= base["max_drawdown_usd"]):
                if best is None or s["net_usd"] > best[1]["net_usd"]:
                    best = (v, s)
    note = f"monthly review {month}: main stays {cur}"
    if best:
        st["history"].append({"date": today, "from": cur, "to": best[0], "evidence": {"main": base, "new": best[1]}})
        st["main"] = best[0]
        note = f"monthly review {month}: main version switched {cur} -> {best[0]} on paper evidence"
    (d / "main.json").write_text(json.dumps(st, indent=1))
    return note
