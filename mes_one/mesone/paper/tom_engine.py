"""Turn-of-the-month paper engine (research/PREREGISTRATION_cycle_040.md, rule from cycle 039, stop 3.0x).

Day-by-day state machine, like the RSI(2) engine. At the close of the trading day that has exactly two trading days
left in its month (the exchange calendar, published in advance): decide to buy one contract at the next open. Stop
3.0x the 20-day median daily range below the fill (never widened or removed; a gap through it fills at the open).
Sell at the close of the 3rd trading day of the next month, or at the stop. $7 a round trip. Long only.
Simulation only: no broker, no orders.
"""
from __future__ import annotations

import math

import pandas as pd

from mesone.paper.calendar import days_left_in_month, nth_day_of_month
from mesone.paper.engine import check_breaker

NAME, STOP_K, COST_USD, RANGE_N, EXIT_DAY = "tom_3x", 3.0, 7.0, 20, 3
RULE = ("turn of the month (cycle 039/040): buy at the open two trading days before month end, stop 3.0x the 20-day "
        "median range, sell at the close of the 3rd trading day of the next month; one contract, $7")


def new_state(market: str, symbol: str, usd_per_point: float, tick: float, start_date: str) -> dict:
    return {"market": market, "variant": NAME, "feed_symbol": symbol, "usd_per_point": usd_per_point, "tick": tick,
            "fee_usd": COST_USD, "rule": RULE, "start_date": start_date, "last_processed_date": None,
            "pending_entry": None, "position": None, "trades": [], "log": []}


def step(state: dict, hist: pd.DataFrame) -> list[dict]:
    events, last = [], state["last_processed_date"]
    h = hist.reset_index(drop=True)
    ur = (h.h - h.l).rolling(RANGE_N, min_periods=RANGE_N).median()
    M, tick = state["usd_per_point"], state["tick"]
    todo = h.index[h.date > last] if last else h.index[h.date >= state["start_date"]]
    for j in todo:
        row = h.loc[j]; d = row.date
        ev = {"date": d, "o": row.o, "h": row.h, "l": row.l, "c": row.c, "actions": []}
        pos, entered = state["position"], False
        if state["pending_entry"] is not None:
            pe = state["pending_entry"]; state["pending_entry"] = None
            fill = float(row.o)
            stop = round(math.floor((fill - STOP_K * pe["usual_range"]) / tick) * tick, 10)
            pos = state["position"] = {"decided": pe["decided"], "entry_date": d, "entry": fill, "stop": stop,
                                       "exit_month": pe["exit_month"], "risk_usd": round((fill - stop) * M + COST_USD, 2)}
            entered = True
            ev["actions"].append(f"BUY 1 at {fill} (stop {stop}, sell at the close of trading day 3 of {pe['exit_month']})")
        if pos is not None:
            x = None
            if not entered and row.o <= pos["stop"]:
                x = (float(row.o), "stop_gap")
            elif row.l <= pos["stop"]:
                x = (pos["stop"], "stop")
            elif d[:7] == pos["exit_month"] and (nth_day_of_month(d) or 0) >= EXIT_DAY:
                x = (float(row.c), "month_exit")
            if x is not None:
                net = (x[0] - pos["entry"]) * M - COST_USD
                state["trades"].append({**pos, "exit_date": d, "exit": x[0], "reason": x[1], "net_usd": round(net, 2)})
                state["position"] = pos = None
                ev["actions"].append(f"SELL 1 at {x[0]} ({x[1]}), net ${net:.2f}")
                note = check_breaker(state, d)
                if note:
                    ev["actions"].append(note)
        if (pos is None and state["pending_entry"] is None and d >= state["start_date"] and not state.get("paused")
                and nth_day_of_month(d) is not None and days_left_in_month(d) == 2 and pd.notna(ur.iat[j])):
            nxt = (pd.Timestamp(d[:7] + "-01") + pd.offsets.MonthBegin(1)).strftime("%Y-%m")
            state["pending_entry"] = {"decided": d, "usual_range": float(ur.iat[j]), "exit_month": nxt}
            ev["actions"].append("decide: buy at next open (two trading days left in the month)")
        state["log"].append(ev); events.append(ev)
        state["last_processed_date"] = d
    return events
