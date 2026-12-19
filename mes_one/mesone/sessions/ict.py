"""ICT-style patterns, written as exact rules on price bars (research/PREREGISTRATION_cycle_011.md).

"ICT" (the Inner Circle Trader) names describe candle patterns. The teaching claims they reveal
institutional order flow; nothing in one-minute OHLC data can confirm that, and this module does not
pretend to. It only tests whether the patterns, defined exactly, make money at 3:1 after costs.

Definitions (fixed before any test; New York time; 5-minute candles built from 1-minute bars):

* overnight range: high and low of 18:00-09:30 for the trading day (complete before New York opens);
* sell-side liquidity taken: a New York low (from 09:30) below the overnight low; buy-side: a high above it;
* bullish fair value gap (FVG) at 5-minute candle k: low[k] > high[k-2]; bearish: high[k] < low[k-2].

Rules, one trade per day each, flat by 15:55, planned 3:1 after costs, entry at the next 1-minute open:

* `ict_silver_bullet` - between 10:00 and 11:00, the first FVG that completes after the matching side's
  liquidity was taken (bullish FVG after sell-side, bearish after buy-side). Stop beyond the two candles
  before the gap (min of their lows for a long, max of their highs for a short).
* `ict_judas` - between 09:30 and 10:30, the first 5-minute candle that closes back inside the overnight
  range after New York traded beyond it (above the high -> short; below the low -> long). Stop one tick
  beyond the most extreme price reached since 09:30.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from mesone.core.types import Bars, Signal
from mesone.data.sessions import gap_before_mask, market_closed_mask
from mesone.sessions.night import window_table

ARMS = ("ict_silver_bullet", "ict_judas")
NY_OPEN, NY_FLAT = 570, 955


def masks(ts: np.ndarray, et_min: np.ndarray, bar_seconds: int = 60) -> tuple[np.ndarray, np.ndarray]:
    flat = (et_min < NY_OPEN) | (et_min >= NY_FLAT) | market_closed_mask(ts) | gap_before_mask(ts, bar_seconds=bar_seconds)
    can = (et_min >= NY_OPEN) & (et_min < NY_FLAT - 10)
    return can & ~flat, flat


def five_minute(bars: Bars, day: np.ndarray, et_min: np.ndarray) -> pd.DataFrame:
    ny = (et_min >= NY_OPEN) & (et_min < 960)
    idx = np.flatnonzero(ny)
    g = pd.DataFrame({"i": idx, "day": day[idx], "b": et_min[idx] // 5 * 5, "h": bars.h[idx], "l": bars.l[idx], "c": bars.c[idx]})
    t = g.groupby(["day", "b"], sort=True).agg(h=("h", "max"), l=("l", "min"), c=("c", "last"), last_i=("i", "max"), n=("i", "size"))
    return t.reset_index()


def signals(bars: Bars, frame: pd.DataFrame, arm: str) -> list[Signal]:
    if arm not in ARMS:
        raise ValueError(arm)
    day = frame["day"].to_numpy(); et = frame["et_minute"].to_numpy()
    night = window_table(bars, day, et, "night")
    t = five_minute(bars, day, et)
    out: list[Signal] = []
    for d, g in t.groupby("day", sort=True):
        if d not in night.index or night.loc[d, "bars"] < 0.65 * 930:
            continue
        on_hi, on_lo = int(night.loc[d, "high"]), int(night.loc[d, "low"])
        h, l, c, b, li, n = (g[k].to_numpy() for k in ("h", "l", "c", "b", "last_i", "n"))
        run_hi = np.maximum.accumulate(h); run_lo = np.minimum.accumulate(l)
        sig = None
        for k in range(len(g)):
            if n[k] < 5:
                continue                                   # incomplete 5-minute candle: data hole
            if arm == "ict_silver_bullet":
                if not (600 <= b[k] < 660) or k < 2 or b[k] - b[k - 2] != 10:
                    continue
                if run_lo[k] < on_lo and l[k] > h[k - 2]:
                    sig = (1, int(min(l[k - 2], l[k - 1])) - 1)
                elif run_hi[k] > on_hi and h[k] < l[k - 2]:
                    sig = (-1, int(max(h[k - 2], h[k - 1])) + 1)
            else:
                if not (570 <= b[k] < 630):
                    continue
                if run_hi[k] > on_hi and c[k] < on_hi:
                    sig = (-1, int(run_hi[k]) + 1)
                elif run_lo[k] < on_lo and c[k] > on_lo:
                    sig = (1, int(run_lo[k]) - 1)
            if sig:
                i = int(li[k])
                if sig[0] * (int(bars.c[i]) - sig[1]) > 0:
                    out.append(Signal(decision_idx=i, side=sig[0], strategy=arm, stop_ticks=sig[1], level_ticks=None,
                                      target_hint_ticks=None, max_reward_ticks=None, expiry_bars=3, features={}))
                break
    return out
