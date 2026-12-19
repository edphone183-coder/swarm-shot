"""Day-trading rules: every position opens and closes inside New York hours of the same day.

Rules, fixed before any test (research/PREREGISTRATION_cycle_007.md):

* `last30`  - market intraday momentum (published: Gao, Han, Li and Zhou 2018; Baltussen, Da, Lammers
  and Martens 2021). Decision at the close of the first bar opening 15:25-15:29 New York time. Side =
  sign of the move from the previous New York close (last bar before 16:00) to the decision close.
  Out by 15:55. Both directions.
* `last30_trend` - the same, only in the direction of the 200-day trend (long when yesterday's close is
  above its 200-day average, short when below).
* `day_trend_long` - long at 09:44-09:53 on up-trend days only, out by 15:55 (cycle 006 run 1's
  day_long with the trend filter added).

Stops: half the usual range of the trade's own window (median high-low range of that window over the
previous 20 trading days, at least 10 complete). Target: 3:1 after costs (execution profile).
Decisions use bars up to and including the decision bar only.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from mesone.core.types import Bars, Signal
from mesone.data.sessions import gap_before_mask, market_closed_mask
from mesone.sessions.swing import daily_table

LAST30 = (925, 955)            # 15:25 -> 15:55 New York time
LAST30_DECIDE = (925, 929)
NY = (570, 960)
STOP_FRACTION = 0.5
LOOKBACK, MIN_HISTORY = 20, 10
MIN_BARS_FRACTION = 0.65
ARMS = ("last30", "last30_trend", "day_trend_long")


def masks(ts: np.ndarray, et_min: np.ndarray, arm: str, bar_seconds: int = 60) -> tuple[np.ndarray, np.ndarray]:
    """(can_enter, force_flat) for an arm. Flat from 15:55 and outside New York hours."""
    closed = market_closed_mask(ts)
    gap = gap_before_mask(ts, bar_seconds=bar_seconds)
    if arm.startswith("last30"):
        can = (et_min >= LAST30[0]) & (et_min <= LAST30_DECIDE[1] + 6)
        flat = (et_min < LAST30[0]) | (et_min >= LAST30[1])
    else:
        can = (et_min >= NY[0] + 14) & (et_min <= NY[0] + 29)
        flat = (et_min < NY[0]) | (et_min >= NY[1] - 5)
    flat = flat | closed | gap
    return can & ~flat, flat


def _window_stats(bars: Bars, day: np.ndarray, et_min: np.ndarray, lo: int, hi: int) -> pd.DataFrame:
    inw = (et_min >= lo) & (et_min < hi)
    g = pd.DataFrame({"day": day[inw], "h": bars.h[inw], "l": bars.l[inw], "c": bars.c[inw]}).groupby("day")
    t = g.agg(high=("h", "max"), low=("l", "min"), close=("c", "last"), bars=("c", "size"))
    complete = t["bars"] >= MIN_BARS_FRACTION * (hi - lo)
    rng = (t["high"] - t["low"]).astype(float).where(complete)
    t["usual_range"] = rng.shift(1).rolling(LOOKBACK, min_periods=MIN_HISTORY).median()
    return t


def signals(bars: Bars, frame: pd.DataFrame, arm: str, model_cols: list[str], daily: pd.DataFrame | None = None) -> list[Signal]:
    if arm not in ARMS:
        raise ValueError(arm)
    day = frame["day"].to_numpy(); et_min = frame["et_minute"].to_numpy()
    daily = daily_table(bars, day) if daily is None else daily
    trend = daily["prev_trend_up"]
    if arm.startswith("last30"):
        win = _window_stats(bars, day, et_min, *LAST30)
        ny = _window_stats(bars, day, et_min, *NY)
        prev_ny_close = ny["close"].where(ny["bars"] >= MIN_BARS_FRACTION * (NY[1] - NY[0])).shift(1)
        ok = (et_min >= LAST30_DECIDE[0]) & (et_min <= LAST30_DECIDE[1])
    else:
        win = _window_stats(bars, day, et_min, *NY)
        prev_ny_close = None
        ok = (et_min >= NY[0] + 14) & (et_min <= NY[0] + 23)
    idx = np.flatnonzero(ok)
    first = idx[np.concatenate([[True], day[idx][1:] != day[idx][:-1]])] if len(idx) else idx
    cols = {k: frame[k].to_numpy() for k in model_cols}
    out: list[Signal] = []
    for i in first:
        i = int(i); d = int(day[i])
        usual = float(win["usual_range"].get(d, np.nan))
        if not (math.isfinite(usual) and usual > 0):
            continue
        tr = float(trend.get(d, np.nan))
        close = int(bars.c[i])
        if arm.startswith("last30"):
            ref = float(prev_ny_close.get(d, np.nan))
            if not math.isfinite(ref) or close == ref:
                continue
            side = 1 if close > ref else -1
            if arm == "last30_trend" and not ((side == 1 and tr == 1.0) or (side == -1 and tr == 0.0)):
                continue
            move_r = (close - ref) / usual
        else:
            if tr != 1.0:
                continue
            side, move_r = 1, 0.0
        dist = STOP_FRACTION * usual
        stop = math.floor(close - dist) if side == 1 else math.ceil(close + dist)
        if side * (close - stop) < 8:
            stop = close - 8 * side
        feats = {name: (float(a[i]) if math.isfinite(float(a[i])) else 0.0) for name, a in cols.items()}
        feats["move_from_prev_close_r"] = move_r
        out.append(Signal(decision_idx=i, side=side, strategy=arm, stop_ticks=int(stop), level_ticks=None,
                          target_hint_ticks=None, max_reward_ticks=None, expiry_bars=3, features=feats))
    return out
