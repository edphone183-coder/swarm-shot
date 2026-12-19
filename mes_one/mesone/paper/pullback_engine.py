"""Day-by-day paper state machine for the cycle 013 RSI(2) pullback rule (a win-often comparison, not 3:1).

Reproduces `mesone.daily.pullback.simulate` exactly when rolls are off (tested). With rolls on, as for the main
paper rule: nothing is held into a contract-roll week and no entry is decided when the next day is in one.
It is reported beside the main 3:1 rule and is not one of the versions the monthly learning rule may choose.
"""
from __future__ import annotations

import math

import pandas as pd

from mesone.daily.data import DailyBars
from mesone.daily.pullback import STOP_RANGES, features
from mesone.paper.engine import check_breaker, next_weekday, roll_week

NAME = "rsi2_pullback"
COST_USD = 7.0


def new_state(market: str, symbol: str, usd_per_point: float, tick: float, start_date: str,
              stop_ranges: float | None = None, max_risk_usd: float | None = None, exit_rule: str | None = None) -> dict:
    """stop_ranges / max_risk_usd are research options (cycle 023); exit_rule "rsi>70" is the cycle 041 exit (sell at
    the first close with RSI(2) above 70 instead of the first close above the 5-day average)."""
    extra = {} if stop_ranges is None and max_risk_usd is None else {"stop_ranges": stop_ranges or STOP_RANGES, "max_risk_usd": max_risk_usd}
    if exit_rule is not None:
        if exit_rule != "rsi>70":
            raise ValueError("exit_rule must be None or 'rsi>70'")
        extra["exit_rule"] = exit_rule
    return {**extra, "market": market, "variant": NAME, "feed_symbol": symbol, "usd_per_point": usd_per_point, "tick": tick,
            "fee_usd": COST_USD, "rule": "cycle 013 RSI(2) pullback (Connors & Alvarez 2008) + 2x-range protective stop, one contract",
            "start_date": start_date, "last_processed_date": None, "pending_entry": None, "position": None,
            "trades": [], "log": []}


def _features_all(hist: pd.DataFrame, state: dict) -> pd.DataFrame:
    """Features for every row of `hist` in one pass. Every input is a trailing window or a recursive average that
    starts at the first row, so row j equals what features() gives on hist rows 0..j (checked in
    tests/test_pullback_fast.py and by comparing whole backtests trade by trade)."""
    b = DailyBars(state["market"], hist["date"].to_numpy("datetime64[D]"), *(hist[k].to_numpy(float) for k in "ohlc"),
                  state["usd_per_point"], state["tick"])
    return features(b).set_axis(hist.index)


def step(state: dict, hist: pd.DataFrame, use_rolls: bool = True, entry_filter=None, fast: bool = True) -> list[dict]:
    """entry_filter (optional, cycle 030): callable(market, hist_up_to_today, date) -> (keep, info). It can only skip an
    entry; it never changes a stop, the contract count or a risk limit. Every signal it sees is logged in state["signals"]."""
    events = []
    last = state["last_processed_date"]
    todo = hist[hist["date"] > last] if last else hist[hist["date"] >= state["start_date"]]
    M, tick = state["usd_per_point"], state["tick"]
    fa = _features_all(hist, state) if fast and len(todo) else None
    for j in todo.index:
        if fa is not None:
            f = fa.loc[[j]]                                             # one row; .iat[-1] / .iloc[-1] below read row j
        else:                                                           # reference path: recompute on rows 0..j
            upto = hist.loc[:j]
            b = DailyBars(state["market"], upto["date"].to_numpy("datetime64[D]"), *(upto[k].to_numpy(float) for k in "ohlc"), M, tick)
            f = features(b)
        row = hist.loc[j]; d = row["date"]
        ev = {"date": d, "o": row.o, "h": row.h, "l": row.l, "c": row.c, "actions": []}
        pos = state["position"]
        entered_today = False
        if state["pending_entry"] is not None:
            pe = state["pending_entry"]; state["pending_entry"] = None
            fill = float(row.o)
            stop = round(math.floor((fill - state.get("stop_ranges", STOP_RANGES) * pe["usual_range"]) / tick) * tick, 10)
            pos = state["position"] = {"decided": pe["decided"], "entry_date": d, "entry": fill, "stop": stop,
                                       "risk_usd": round((fill - stop) * M + COST_USD, 2), "journal": pe.get("journal"),
                                       **({"exit_rule": state["exit_rule"]} if "exit_rule" in state else {})}
            entered_today = True
            why = "the first close with RSI(2) above 70" if state.get("exit_rule") == "rsi>70" else "the first close above the 5-day average"
            ev["actions"].append(f"BUY 1 at {fill} (stop {stop}, sell on {why})")
        if pos is not None:
            x = None
            if not entered_today and row.o <= pos["stop"]:
                x = (float(row.o), "stop_gap")
            elif row.l <= pos["stop"]:
                x = (pos["stop"], "stop")
            elif bool((f["rsi2"] > 70).iat[-1] if state.get("exit_rule") == "rsi>70" else (f["close"] > f["exit_avg"]).iat[-1]):
                x = (float(row.c), "bounce_exit")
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
            lr = f.iloc[-1]
            cap = state.get("max_risk_usd")
            if (bool(f["entry"].iat[-1]) and not blocked and cap is not None
                    and state.get("stop_ranges", STOP_RANGES) * float(lr.usual_range) * M + COST_USD > cap):
                ev["actions"].append(f"skip: risk above the ${cap:.0f} cap")
            elif bool(f["entry"].iat[-1]) and not blocked and entry_filter is not None and not _ask(state, entry_filter, hist.loc[:j], d, ev):
                pass
            elif bool(f["entry"].iat[-1]) and not blocked:
                state["pending_entry"] = {"decided": d, "usual_range": float(lr.usual_range), "journal": {
                    "rsi2": round(float(lr.rsi2), 2), "above_trend_pct": round(float(lr.close / lr.trend_avg - 1) * 100, 3)}}
                ev["actions"].append("decide: buy at next open (RSI(2) below 10 in an uptrend)")
        state["log"].append(ev); events.append(ev)
        state["last_processed_date"] = d
    return events


def _ask(state: dict, entry_filter, upto: pd.DataFrame, d: str, ev: dict) -> bool:
    keep, info = entry_filter(state["market"], upto, d)
    state.setdefault("signals", []).append({"decided": d, "kept": bool(keep), **info})
    if not keep:
        ev["actions"].append("skip: learning layer " + info.get("why", ""))
    return bool(keep)
