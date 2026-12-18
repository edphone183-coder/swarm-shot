"""Minimal timezone helpers shared by every module (DST-correct via the IANA database).

CME equity-index futures trade Sunday-Friday 18:00-17:00 America/New_York with a daily
maintenance break 17:00-18:00 ET. A *trading day* therefore starts at 18:00 ET on the
previous calendar day; we label it with the calendar date on which it ENDS.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

NY = "America/New_York"


def to_local(ts: np.ndarray, tz: str = NY) -> pd.DatetimeIndex:
    return pd.to_datetime(np.asarray(ts, dtype=np.int64), unit="s", utc=True).tz_convert(tz)


def et_minute_of_day(ts: np.ndarray) -> np.ndarray:
    loc = to_local(ts)
    return (loc.hour * 60 + loc.minute).to_numpy().astype(np.int64)


def trading_day(ts: np.ndarray) -> np.ndarray:
    """Trading-day label as int YYYYMMDD (the ET calendar date on which the session ends)."""
    loc = to_local(ts) + pd.Timedelta(hours=6)       # 18:00 ET -> midnight of the next date
    return (loc.year * 10000 + loc.month * 100 + loc.day).to_numpy().astype(np.int64)


def iso_week(ts: np.ndarray) -> np.ndarray:
    loc = to_local(ts) + pd.Timedelta(hours=6)
    iso = loc.isocalendar()
    return (iso.year.to_numpy().astype(np.int64) * 100 + iso.week.to_numpy().astype(np.int64))
