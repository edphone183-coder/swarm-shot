"""RSI(2) pullback (Connors & Alvarez 2008) with a protective stop. Registered in research/PREREGISTRATION_cycle_013.md.

Decision at the close of day i using days up to i only; entry at the open of day i+1. Exits, first wins: a gap
through the stop fills at the open; a day touching the stop sells at the stop; otherwise sell at the close of the
first day that closes above its 5-day average. One position at a time, one contract.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from mesone.daily.data import DailyBars
from mesone.daily.swing import DailyTrade

TREND_LOOKBACK, TREND_MIN = 200, 100
RSI_PERIOD, RSI_BELOW = 2, 10.0
EXIT_AVG = 5
RANGE_LOOKBACK, STOP_RANGES = 20, 2.0


def rsi(close: pd.Series, period: int = RSI_PERIOD) -> pd.Series:
    """Wilder RSI. NaN until `period` changes exist."""
    d = close.diff()
    up = d.clip(lower=0.0).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    dn = (-d).clip(lower=0.0).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    out = 100 - 100 / (1 + up / dn)
    out[(dn == 0) & up.notna()] = 100.0
    return out


def features(b: DailyBars) -> pd.DataFrame:
    c = pd.Series(b.c)
    f = pd.DataFrame({"close": c})
    f["trend_avg"] = c.rolling(TREND_LOOKBACK, min_periods=TREND_MIN).mean()
    f["exit_avg"] = c.rolling(EXIT_AVG, min_periods=EXIT_AVG).mean()
    f["rsi2"] = rsi(c)
    f["usual_range"] = pd.Series(b.h - b.l).rolling(RANGE_LOOKBACK, min_periods=RANGE_LOOKBACK).median()
    f["entry"] = (c > f["trend_avg"]) & (f["rsi2"] < RSI_BELOW) & f["usual_range"].notna()
    return f


def simulate(b: DailyBars, cost_usd: float = 7.0) -> list[DailyTrade]:
    f = features(b)
    ok = f["entry"].to_numpy()
    above_exit = (f["close"] > f["exit_avg"]).to_numpy()
    M, n = b.usd_per_point, len(b.c)
    out: list[DailyTrade] = []
    i = 0
    while i < n - 1:
        if not ok[i]:
            i += 1; continue
        e = i + 1
        fill = b.o[e]
        stop = math.floor((fill - STOP_RANGES * float(f["usual_range"].iat[i])) / b.tick) * b.tick
        x = px = why = None
        for j in range(e, n):
            if j > e and b.o[j] <= stop:
                x, px, why = j, b.o[j], "stop_gap"; break
            if b.l[j] <= stop:
                x, px, why = j, stop, "stop"; break
            if above_exit[j]:
                x, px, why = j, b.c[j], "bounce_exit"; break
        if x is None:
            break                                      # still open at the end of the data: not counted
        net = (px - fill) * M - cost_usd
        out.append(DailyTrade(i, e, x, fill, stop, float("nan"), px, why, net, (fill - stop) * M + cost_usd))
        i = x
    return out
