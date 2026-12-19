"""Risk desk (research/PREREGISTRATION_cycle_038.md): a read-only risk readout for the main rule's paper ledgers.

It never changes a ledger, a stop or a limit; it only reports.
"""
from __future__ import annotations

from mesone.paper.engine import BREAKER_R, drawdown_r
from mesone.paper.pullback_engine import COST_USD


def open_risk_usd(state: dict) -> float:
    """Dollars lost if the open position's stop is hit (fill at the stop, cost included); 0 when flat."""
    pos = state.get("position")
    if not pos:
        return 0.0
    return round(max(0.0, (pos["entry"] - pos["stop"]) * state["usd_per_point"]) + COST_USD, 2)


def losing_streak(states: list[dict]) -> int:
    """Consecutive losing trades at the end of the pooled book, in exit order."""
    tr = sorted((t for s in states for t in s["trades"]), key=lambda t: (t["exit_date"], t.get("entry_date", "")))
    n = 0
    for t in reversed(tr):
        if t["net_usd"] > 0:
            break
        n += 1
    return n


def desk(named: dict[str, dict]) -> dict:
    per = {m: {"open_risk_usd": open_risk_usd(s), "pending": bool(s.get("pending_entry")),
               "drawdown_r": round(drawdown_r(s["trades"]), 2), "to_breaker_r": round(BREAKER_R - drawdown_r(s["trades"]), 2),
               "paused": bool(s.get("paused"))} for m, s in named.items()}
    return {"open_positions": sum(1 for s in named.values() if s.get("position")),
            "pending_entries": sum(v["pending"] for v in per.values()),
            "open_risk_usd": round(sum(v["open_risk_usd"] for v in per.values()), 2),
            "losing_streak": losing_streak(list(named.values())), "per_market": per}


def lines(named: dict[str, dict]) -> list[str]:
    d = desk(named)
    closest = min(d["per_market"].items(), key=lambda kv: kv[1]["to_breaker_r"]) if d["per_market"] else None
    out = ["## Risk desk (main rule, read-only)", "",
           f"- Open positions: {d['open_positions']} of {len(named)}; buys waiting for the next open: {d['pending_entries']}.",
           f"- If every open stop is hit: **-${d['open_risk_usd']:,.2f}** (one contract each, $7 cost included; a gap can be worse).",
           f"- Losing streak now: {d['losing_streak']} trade(s) in a row."]
    if closest:
        m, v = closest
        out.append(f"- Closest to its circuit breaker: {m}, {v['drawdown_r']:.1f}R down, {v['to_breaker_r']:.1f}R before new entries pause.")
    paused = [m for m, v in d["per_market"].items() if v["paused"]]
    out.append("- Paused by the breaker: " + (", ".join(paused) if paused else "none") + ".")
    return out
