"""Multi-day holding rules with a stop and a 3:1 target ("swing").

Run 1 of cycle 006 showed the long side earns money before costs but pays the fee every day.
These rules pay it roughly once a week instead: enter in the evening, hold across days until
the stop, the 3:1 target, a trend exit or a contract-roll week ends the trade.

Rules, fixed before any test (research/PREREGISTRATION_cycle_006.md, run 2):

* daily values come from trading days (18:00 -> 17:00 New York time) and use past days only;
* trend is UP when yesterday's close is above the average of up to the last 200 daily closes
  (at least 100 needed);
* `swing_long`  - when trend is up: buy at the evening decision bar (first bar opening
  18:14-18:23); stop one usual daily range below, where usual = median high-low range of the
  previous 20 trading days; target 3:1 after costs; closed if the trend turns down;
* `swing_short` - the mirror image when trend is down (placebo);
* `hold_long`   - the long rule with no trend filter (comparison);
* nothing is held across a contract-roll week: flat from the afternoon before the ninth
  calendar day ahead of each quarterly expiry (third Friday of Mar/Jun/Sep/Dec) until the
  expiry day's session has ended. A "front month" price series jumps when the contract
  switches; that jump is not profit or loss and must never be counted.
"""
from __future__ import annotations

import datetime as dt
import math

import numpy as np
import pandas as pd

from mesone.core.types import Bars, Signal
from mesone.data.sessions import market_closed_mask
from mesone.sessions.night import DECISION_FROM, DECISION_TO, window_minute

TREND_LOOKBACK, TREND_MIN = 200, 100
RANGE_LOOKBACK, RANGE_MIN = 20, 10
STOP_RANGES = 1.0
ROLL_DAYS_BEFORE_EXPIRY = 9
MIN_BARS_IN_DAY = 60
PRE_ROLL_FLAT_FROM = 990            # 16:30 New York time on the last day before a roll week
ARMS = ("swing_long", "swing_short", "hold_long")


def third_friday(year: int, month: int) -> dt.date:
    d = dt.date(year, month, 1)
    return d + dt.timedelta(days=(4 - d.weekday()) % 7 + 14)


def in_roll_week(days: np.ndarray) -> np.ndarray:
    """True for trading days (YYYYMMDD) from nine calendar days before a quarterly expiry up to the expiry."""
    out = np.zeros(len(days), dtype=bool)
    for k, d in enumerate(np.asarray(days, dtype=np.int64)):
        date = dt.date(int(d) // 10000, int(d) // 100 % 100, int(d) % 100)
        for m in (3, 6, 9, 12):
            delta = (third_friday(date.year, m) - date).days
            if 0 <= delta <= ROLL_DAYS_BEFORE_EXPIRY:
                out[k] = True
    return out


def daily_table(bars: Bars, day: np.ndarray) -> pd.DataFrame:
    """One row per trading day with values known at the START of that day (from earlier days only)."""
    g = pd.DataFrame({"day": day, "h": bars.h, "l": bars.l, "c": bars.c}).groupby("day")
    t = g.agg(high=("h", "max"), low=("l", "min"), close=("c", "last"), bars=("c", "size"))
    ok = t["bars"] >= MIN_BARS_IN_DAY
    rng = (t["high"] - t["low"]).astype(float).where(ok)
    close = t["close"].astype(float).where(ok)
    avg = close.rolling(TREND_LOOKBACK, min_periods=TREND_MIN).mean()
    up = pd.Series(np.where(avg.notna() & close.notna(), (close > avg).astype(float), np.nan), index=t.index)
    t["prev_close"] = close.shift(1)
    t["prev_trend_up"] = up.shift(1)                      # 1.0 up, 0.0 down, NaN unknown
    t["usual_range"] = rng.shift(1).rolling(RANGE_LOOKBACK, min_periods=RANGE_MIN).median()
    t["roll_week"] = in_roll_week(t.index.to_numpy())
    t["next_is_roll_week"] = t["roll_week"].shift(-1, fill_value=False) & ~t["roll_week"]
    return t


def swing_masks(bars: Bars, day: np.ndarray, et_min: np.ndarray, arm: str, table: pd.DataFrame | None = None
                ) -> tuple[np.ndarray, np.ndarray]:
    """(can_enter, force_flat) for one arm."""
    t = daily_table(bars, day) if table is None else table
    wm = window_minute(et_min, "night")
    closed = market_closed_mask(bars.ts)
    roll = t["roll_week"].reindex(day).to_numpy(dtype=bool)
    pre_roll = t["next_is_roll_week"].reindex(day).to_numpy(dtype=bool) & (et_min >= PRE_ROLL_FLAT_FROM) & (et_min < 1080)
    trend = t["prev_trend_up"].reindex(day).to_numpy(dtype=float)
    flat = closed | roll | pre_roll
    if arm == "swing_long":
        flat = flat | ~(trend == 1.0)
    elif arm == "swing_short":
        flat = flat | ~(trend == 0.0)
    can_enter = (wm >= DECISION_FROM) & (wm <= DECISION_TO + 6) & ~flat
    return can_enter, flat


def swing_signals(bars: Bars, frame: pd.DataFrame, arm: str, model_cols: list[str], table: pd.DataFrame | None = None) -> list[Signal]:
    """One decision per trading day for `arm`, at the first bar opening 18:14-18:23 New York time."""
    if arm not in ARMS:
        raise ValueError(arm)
    day = frame["day"].to_numpy(); et_min = frame["et_minute"].to_numpy()
    t = daily_table(bars, day) if table is None else table
    wm = window_minute(et_min, "night")
    idx = np.flatnonzero((wm >= DECISION_FROM) & (wm <= DECISION_TO))
    first = idx[np.concatenate([[True], day[idx][1:] != day[idx][:-1]])] if len(idx) else idx
    cols = {k: frame[k].to_numpy() for k in model_cols}
    side = -1 if arm == "swing_short" else 1
    out: list[Signal] = []
    for i in first:
        i = int(i); d = int(day[i])
        if d not in t.index:
            continue
        row = t.loc[d]
        usual, trend, prev_close = float(row["usual_range"]), float(row["prev_trend_up"]), float(row["prev_close"])
        if not (math.isfinite(usual) and usual > 0) or bool(row["roll_week"]):
            continue
        if (arm == "swing_long" and trend != 1.0) or (arm == "swing_short" and trend != 0.0):
            continue
        close = int(bars.c[i])
        dist = STOP_RANGES * usual
        stop = math.floor(close - dist) if side == 1 else math.ceil(close + dist)
        if side * (close - stop) < 8:
            continue
        feats: dict[str, float] = {}
        nan_count = 0
        for name, arr in cols.items():
            x = float(arr[i])
            if math.isfinite(x):
                feats[name] = x
            else:
                feats[name] = 0.0; nan_count += 1
        feats["gap_from_prev_close_r"] = (close - prev_close) / usual if math.isfinite(prev_close) else 0.0
        feats["_nan_count"] = float(nan_count)
        out.append(Signal(decision_idx=i, side=side, strategy=arm, stop_ticks=int(stop), level_ticks=None,
                          target_hint_ticks=None, max_reward_ticks=None, expiry_bars=3, features=feats))
    return out


def hold_benchmark_ticks(bars: Bars, day: np.ndarray, table: pd.DataFrame | None = None) -> dict:
    """What simply holding one contract outside roll weeks would have gained, in ticks, per trading day.

    Bar-to-bar price changes are summed where both bars are outside roll weeks and belong to the same or
    to neighbouring trading days, so no contract-switch jump is counted. Costs are not included.
    """
    t = daily_table(bars, day) if table is None else table
    pos = pd.Series(np.arange(len(t)), index=t.index)
    k = pos.reindex(day).to_numpy()
    roll = t["roll_week"].reindex(day).to_numpy(dtype=bool)
    dc = np.diff(bars.c.astype(np.int64))
    ok = ~roll[1:] & ~roll[:-1] & ((k[1:] - k[:-1]) <= 1)
    s = pd.Series(np.where(ok, dc, 0)).groupby(day[1:]).sum()
    return {"total_ticks": int(s.sum()), "per_day": s}
