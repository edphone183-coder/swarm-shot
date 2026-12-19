"""Day-by-day state machine for the paper trader.

It reproduces `mesone.daily.swing.simulate` exactly (tested), processing one completed daily bar at a
time so that each day's decision is recorded before the next day exists. Added for futures: nothing is
held into a contract-roll week (exit at the close of the last day before it) and no entry is decided
when the next trading day is in one.
"""
from __future__ import annotations

import datetime as dt
import math

import numpy as np
import pandas as pd

from mesone.daily.data import DailyBars
from mesone.daily.swing import COST_USD, MIN_RR, entry_ok, features, stop_distance
from mesone.sessions.swing import in_roll_week

RULE = "C_calm"          # the main paper rule at the start; shadow versions run beside it


def _int_day(s: str) -> int:
    return int(s.replace("-", ""))


def next_weekday(s: str) -> str:
    d = dt.date.fromisoformat(s) + dt.timedelta(days=1)
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d.isoformat()


def roll_week(s: str) -> bool:
    return bool(in_roll_week(np.array([_int_day(s)]))[0])


def new_state(market: str, symbol: str, usd_per_point: float, tick: float, start_date: str, variant: str = RULE) -> dict:
    return {"market": market, "variant": variant, "feed_symbol": symbol, "usd_per_point": usd_per_point, "tick": tick, "fee_usd": COST_USD,
            "rule": "cycle 006 swing_long on daily bars + cycle 009 calm filter (C_calm), 3:1 after costs, one contract",
            "start_date": start_date, "last_processed_date": None, "pending_entry": None, "position": None,
            "trades": [], "log": []}


def step(state: dict, hist: pd.DataFrame, use_rolls: bool = True) -> list[dict]:
    """Process every bar in `hist` (columns date,o,h,l,c; complete bars only) not processed yet."""
    events = []
    last = state["last_processed_date"]
    todo = hist[hist["date"] > last] if last else hist[hist["date"] >= state["start_date"]]
    M, tick = state["usd_per_point"], state["tick"]
    for j in todo.index:
        upto = hist.loc[:j]
        b = DailyBars(state["market"], upto["date"].to_numpy("datetime64[D]"), *(upto[k].to_numpy(float) for k in "ohlc"), M, tick)
        f = features(b)
        row = hist.loc[j]; d = row["date"]
        up = bool(f["up"].iat[-1])
        ev = {"date": d, "o": row.o, "h": row.h, "l": row.l, "c": row.c, "actions": []}
        pos = state["position"]
        entered_today = False
        if state["pending_entry"] is not None:
            pe = state["pending_entry"]; state["pending_entry"] = None
            fill = float(row.o); risk_pts = fill - pe["stop"]
            if risk_pts <= 0:
                ev["actions"].append("entry cancelled: opened at or below the stop")
            else:
                net_risk = risk_pts * M + COST_USD
                tgt = math.ceil(((MIN_RR * net_risk + COST_USD) / M) / tick) * tick
                pos = state["position"] = {"decided": pe["decided"], "entry_date": d, "entry": fill, "stop": pe["stop"],
                                           "target": fill + tgt, "risk_usd": round(net_risk, 2), "journal": pe.get("journal")}
                entered_today = True
                ev["actions"].append(f"BUY 1 at {fill} (stop {pe['stop']}, target {fill + tgt}, risk ${net_risk:.2f})")
        if pos is not None:
            x = None
            if not entered_today and row.o <= pos["stop"]:
                x = (float(row.o), "stop_gap")
            elif not entered_today and row.o >= pos["target"]:
                x = (pos["target"], "target_gap")
            elif row.l <= pos["stop"]:
                x = (pos["stop"], "stop")
            elif row.h >= pos["target"]:
                x = (pos["target"], "target")
            elif not up:
                x = (float(row.c), "trend_exit")
            elif use_rolls and roll_week(next_weekday(d)):
                x = (float(row.c), "roll_exit")
            if x is not None:
                net = (x[0] - pos["entry"]) * M - COST_USD
                state["trades"].append({**pos, "exit_date": d, "exit": x[0], "reason": x[1], "net_usd": round(net, 2)})
                state["position"] = pos = None
                ev["actions"].append(f"SELL 1 at {x[0]} ({x[1]}), net ${net:.2f}")
                note = check_breaker(state, d)
                if note:
                    ev["actions"].append(note)
        if pos is None and state["pending_entry"] is None and d >= state["start_date"] and not state.get("paused"):
            blocked = use_rolls and (roll_week(d) or roll_week(next_weekday(d)))
            if bool(entry_ok(f, state.get("variant", RULE))[-1]) and not blocked:
                dist = stop_distance(f, len(f) - 1, state.get("variant", RULE))
                stop = math.floor((float(row.c) - dist) / tick) * tick
                last = f.iloc[-1]
                state["pending_entry"] = {"decided": d, "stop": stop, "journal": {   # conditions at the decision, for review
                    "above_trend_pct": round(float(last.close / last.trend_avg - 1) * 100, 3),
                    "turbulence_vs_usual": round(float(last.rel_range / last.rel_range_typical), 3),
                    "vs_10day_avg_pct": round(float(last.close / last.short_avg - 1) * 100, 3),
                    "usual_range_points": float(last.usual_range)}}
                ev["actions"].append(f"decide: buy at next open, stop {stop}")
        ev["trend_up"] = up
        ev["calm"] = bool((f["rel_range"] <= f["rel_range_typical"]).iat[-1])
        state["log"].append(ev); events.append(ev)
        state["last_processed_date"] = d
    return events


BREAKER_R = 17.0        # research/PREREGISTRATION_cycle_018.md: worst drawdown since 2015, in units of risk


def drawdown_r(trades: list[dict]) -> float:
    r = np.array([t["net_usd"] / t["risk_usd"] for t in trades if t.get("risk_usd")]) if trades else np.zeros(0)
    eq = np.concatenate([[0.0], np.cumsum(r)])
    return float(np.max(np.maximum.accumulate(eq) - eq))


def check_breaker(state: dict, today: str | None = None) -> str | None:
    """Pause new entries once the ledger's drawdown reaches BREAKER_R. Only the owner lifts it (edit the ledger)."""
    if state.get("paused"):
        return None
    dd = drawdown_r(state["trades"])
    if dd >= BREAKER_R:
        state["paused"] = {"since": today or state.get("last_processed_date"), "drawdown_r": round(dd, 2),
                           "note": "PAUSED - needs the owner's review; open trades still exit by their rules"}
        return f"{state['market']} {state.get('variant')}: circuit breaker - drawdown {dd:.1f}R reached {BREAKER_R:.0f}R, new entries paused"
    return None


def summary(state: dict) -> dict:
    tr = state["trades"]
    net = np.array([t["net_usd"] for t in tr]) if tr else np.zeros(0)
    eq = np.concatenate([[0.0], np.cumsum(net)])
    return {"trades": len(tr), "wins": int((net > 0).sum()), "win_rate": round(float((net > 0).mean()), 4) if len(net) else None,
            "net_usd": round(float(net.sum()), 2), "worst_trade_usd": round(float(net.min()), 2) if len(net) else None,
            "max_drawdown_usd": round(float(np.max(np.maximum.accumulate(eq) - eq)), 2),
            "open_position": state["position"], "pending_entry": state["pending_entry"], "paused": state.get("paused"),
            "drawdown_r": round(drawdown_r(tr), 2),
            "days_processed": sum(1 for e in state["log"] if e["date"] >= state["start_date"])}
