"""Overnight (and, for comparison, daytime) holding rules with a stop and a 3:1 target.

The idea tested is published and simple: US equity indexes have earned most of their long-run
return while the cash market is closed. `night_long` buys shortly after the futures reopen in
the evening and is out before New York opens. `night_short` is its mirror and exists only as a
placebo; `day_long` / `day_short` are the same rule in New York hours, for comparison.

Rules, fixed before any test (research/PREREGISTRATION_cycle_006.md):

* window "night": 18:00 -> 09:30 New York time; "day": 09:30 -> 16:00.
* decision at the close of the first bar that opens in minutes 14..23 of the window
  (18:14-18:23, or 09:44-09:53); the fill is the next bar's open (plus any configured delay).
* stop = 0.5 x the usual range of that window, where "usual" is the median high-low range of
  the same window on the previous 20 trading days (at least 10 of them must be complete).
* target = 3:1 after costs (set by the execution profile, not here).
* out at the latest five minutes before the window ends; never held across a data gap.

Decisions use bars up to and including the decision bar only.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from mesone.core.types import Bars, Signal
from mesone.data.sessions import gap_before_mask, market_closed_mask

WINDOWS = {"night": (1080, 570), "day": (570, 960)}      # start, end as minute of the New York day
DECISION_FROM, DECISION_TO = 14, 23
FLAT_BEFORE_END = 5
STOP_FRACTION = 0.5
LOOKBACK, MIN_HISTORY = 20, 10
MIN_BARS_FRACTION = 0.65                                  # a window counts as complete with 65% of its bars


def window_minute(et_min: np.ndarray, kind: str) -> np.ndarray:
    """Minutes since the window started; -1 outside the window."""
    start, end = WINDOWS[kind]
    length = (end - start) % 1440
    m = (np.asarray(et_min) - start) % 1440
    return np.where(m < length, m, -1)


def hold_masks(ts: np.ndarray, et_min: np.ndarray, kind: str, bar_seconds: int = 60) -> tuple[np.ndarray, np.ndarray]:
    """(can_enter, force_flat): entries only in the decision minutes, flat outside the window."""
    start, end = WINDOWS[kind]
    length = (end - start) % 1440
    wm = window_minute(et_min, kind)
    closed = market_closed_mask(ts)
    can_enter = (wm >= DECISION_FROM) & (wm <= DECISION_TO + 6) & ~closed
    force_flat = (wm < 0) | (wm >= length - FLAT_BEFORE_END) | closed | gap_before_mask(ts, bar_seconds=bar_seconds)
    return can_enter, force_flat


def window_table(bars: Bars, day: np.ndarray, et_min: np.ndarray, kind: str) -> pd.DataFrame:
    """One row per trading day: the window's open, close, range and its usual range (past days only)."""
    start, end = WINDOWS[kind]
    length = (end - start) % 1440
    wm = window_minute(et_min, kind)
    inw = wm >= 0
    g = pd.DataFrame({"day": day[inw], "o": bars.o[inw], "h": bars.h[inw], "l": bars.l[inw], "c": bars.c[inw]}).groupby("day")
    t = g.agg(open=("o", "first"), high=("h", "max"), low=("l", "min"), close=("c", "last"), bars=("c", "size"))
    t["range"] = (t["high"] - t["low"]).astype(float)
    complete = t["bars"] >= MIN_BARS_FRACTION * length
    t["usual_range"] = t["range"].where(complete).shift(1).rolling(LOOKBACK, min_periods=MIN_HISTORY).median()
    t["ret"] = (t["close"] - t["open"]).astype(float)
    return t


def hold_signals(bars: Bars, frame: pd.DataFrame, kind: str, sides: tuple[int, ...], model_cols: list[str]) -> list[Signal]:
    """`<kind>_long` / `<kind>_short` signals, one decision per trading day."""
    day = frame["day"].to_numpy(); et_min = frame["et_minute"].to_numpy()
    wm = window_minute(et_min, kind)
    this = window_table(bars, day, et_min, kind)
    other = window_table(bars, day, et_min, "day" if kind == "night" else "night")
    ok = (wm >= DECISION_FROM) & (wm <= DECISION_TO) & np.isfinite(frame["atr14"].to_numpy())
    idx = np.flatnonzero(ok)
    first = idx[np.concatenate([[True], day[idx][1:] != day[idx][:-1]])] if len(idx) else idx
    cols = {k: frame[k].to_numpy() for k in model_cols}
    days_sorted = this.index.to_numpy()
    out: list[Signal] = []
    for i in first:
        i = int(i); d = int(day[i])
        usual = float(this["usual_range"].get(d, np.nan))
        if not math.isfinite(usual) or usual <= 0:
            continue
        close = int(bars.c[i])
        k = int(np.searchsorted(days_sorted, d))
        prev_d = int(days_sorted[k - 1]) if k > 0 else None
        # what happened just before: for a night, the New York session that ended two hours ago;
        # for a day, the night that has just ended (same trading day)
        ref_d = prev_d if kind == "night" else d
        prev_other = float(other["ret"].get(ref_d, np.nan)) / usual if ref_d is not None else float("nan")
        prev_other_rng = float(other["range"].get(ref_d, np.nan)) / usual if ref_d is not None else float("nan")
        prev_same = float(this["ret"].get(prev_d, np.nan)) / usual if prev_d is not None else float("nan")
        feats: dict[str, float] = {}
        nan_count = 0
        for name, arr in cols.items():
            x = float(arr[i])
            if math.isfinite(x):
                feats[name] = x
            else:
                feats[name] = 0.0; nan_count += 1
        for name, x in (("before_ret_r", prev_other), ("before_range_r", prev_other_rng), ("last_same_ret_r", prev_same)):
            if math.isfinite(x):
                feats[name] = x
            else:
                feats[name] = 0.0; nan_count += 1
        feats["_nan_count"] = float(nan_count)
        feats["usual_range_atr"] = usual / float(frame["atr14"].to_numpy()[i])
        dist = STOP_FRACTION * usual
        for side in sides:
            stop = math.floor(close - dist) if side == 1 else math.ceil(close + dist)
            if side * (close - stop) < 8:
                continue
            out.append(Signal(decision_idx=i, side=side, strategy=f"{kind}_{'long' if side == 1 else 'short'}",
                              stop_ticks=int(stop), level_ticks=None, target_hint_ticks=None, max_reward_ticks=None,
                              expiry_bars=3, features=dict(feats)))
    out.sort(key=lambda s: (s.decision_idx, s.strategy))
    return out
