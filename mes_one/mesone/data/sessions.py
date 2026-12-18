"""Session labels and trading-permission masks, DST-correct via ``zoneinfo`` (IANA database).

All inputs are UTC epoch seconds of the bar OPEN. Three local clocks are consulted:

* ``America/New_York`` - CME equity-index hours, the RTH segments and the daily break;
* ``Europe/London``    - the London open (08:00 London time);
* ``Asia/Tokyo``       - the Tokyo cash session flag (Japan has no DST).

Label definitions (first match wins)
------------------------------------
=================  ================================================================
``maintenance``    17:00-18:00 ET every day, and the weekend close (Fri 17:00 - Sun 18:00 ET)
``rth_open``       09:30-10:00 ET
``rth_morning``    10:00-11:30 ET
``rth_midday``     11:30-14:00 ET
``rth_afternoon``  14:00-15:30 ET
``rth_close``      15:30-16:00 ET
``post_close``     16:00-17:00 ET
``us_premarket``   08:00-09:30 ET (contains the 08:30 ET data releases)
``london``         from 08:00 London time until 08:00 ET
``asia``           the rest of the Globex night: 18:00 ET until 08:00 London time
=================  ================================================================

Because London and New York change clocks on different dates, the London open is 03:00 ET for
most of the year but 04:00 ET in the mismatch weeks (2nd Sunday of March -> last Sunday of March,
and last Sunday of October -> 1st Sunday of November). Using London local time handles that.
The ``asia`` label spans the whole pre-London night; :func:`session_flags` additionally exposes
the Tokyo cash session (09:00-15:30 JST, constant in UTC) for finer research cuts.
"""
from __future__ import annotations

from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

NY = ZoneInfo("America/New_York")
LONDON = ZoneInfo("Europe/London")
TOKYO = ZoneInfo("Asia/Tokyo")

SESSION_NAMES: tuple[str, ...] = (
    "asia", "london", "us_premarket", "rth_open", "rth_morning", "rth_midday", "rth_afternoon",
    "rth_close", "post_close", "maintenance",
)

RTH_START = 9 * 60 + 30
RTH_END = 16 * 60
DAY_START = 18 * 60          # trading day starts 18:00 ET
BREAK_START = 17 * 60
GAP_FLAT_SECONDS = 30 * 60


def _as_ts(ts) -> np.ndarray:
    return np.atleast_1d(np.asarray(ts, dtype=np.int64))


def local_clock(ts, tz: ZoneInfo) -> tuple[np.ndarray, np.ndarray]:
    """(minute of day, weekday Mon=0) of each UTC epoch second on the wall clock of ``tz``."""
    loc = pd.DatetimeIndex(pd.to_datetime(_as_ts(ts), unit="s", utc=True)).tz_convert(tz)
    return ((loc.hour * 60 + loc.minute).to_numpy().astype(np.int64),
            loc.weekday.to_numpy().astype(np.int64))


def parse_hhmm(text: str) -> int:
    """``"15:30"`` -> 930 (minute of day)."""
    try:
        hh, mm = text.split(":")
        h, m = int(hh), int(mm)
    except Exception as exc:
        raise ValueError(f"time must look like 'HH:MM', got {text!r}") from exc
    if not (0 <= h < 24 and 0 <= m < 60):
        raise ValueError(f"time out of range: {text!r}")
    return h * 60 + m


def market_closed_mask(ts) -> np.ndarray:
    """True where CME equity-index futures are scheduled closed (daily break or weekend).
    Exchange holidays are NOT modelled here; they show up as data gaps."""
    et, wd = local_clock(ts, NY)
    return (((et >= BREAK_START) & (et < DAY_START)) | (wd == 5) | ((wd == 4) & (et >= BREAK_START))
            | ((wd == 6) & (et < DAY_START)))


def session_labels(ts) -> np.ndarray:
    """Session label of each bar (see the module docstring for exact definitions)."""
    et, _ = local_clock(ts, NY)
    lon, _ = local_clock(ts, LONDON)
    closed = market_closed_mask(ts)
    london_hours = (lon >= 8 * 60) & (et < 8 * 60)
    conds = [
        closed,
        (et >= 570) & (et < 600),
        (et >= 600) & (et < 690),
        (et >= 690) & (et < 840),
        (et >= 840) & (et < 930),
        (et >= 930) & (et < 960),
        (et >= 960) & (et < 1020),
        (et >= 480) & (et < 570),
        london_hours,
    ]
    names = ["maintenance", "rth_open", "rth_morning", "rth_midday", "rth_afternoon", "rth_close",
             "post_close", "us_premarket", "london"]
    return np.select(conds, names, default="asia").astype("<U13")


def session_flags(ts) -> pd.DataFrame:
    """Overlapping cash-session flags from each centre's own clock (one row per timestamp):
    ``tokyo_cash`` 09:00-15:30 JST Mon-Fri, ``london_cash`` 08:00-16:30 London Mon-Fri,
    ``ny_rth`` 09:30-16:00 ET Mon-Fri, plus the three local minute-of-day columns."""
    et, et_wd = local_clock(ts, NY)
    lon, lon_wd = local_clock(ts, LONDON)
    tok, tok_wd = local_clock(ts, TOKYO)
    return pd.DataFrame({
        "et_minute": et, "london_minute": lon, "tokyo_minute": tok,
        "tokyo_cash": (tok >= 9 * 60) & (tok < 15 * 60 + 30) & (tok_wd < 5),
        "london_cash": (lon >= 8 * 60) & (lon < 16 * 60 + 30) & (lon_wd < 5),
        "ny_rth": (et >= RTH_START) & (et < RTH_END) & (et_wd < 5),
    })


def rth_mask(ts) -> np.ndarray:
    """True where 09:30 <= ET < 16:00 (bar-open time)."""
    et, _ = local_clock(ts, NY)
    return (et >= RTH_START) & (et < RTH_END)


def can_enter_mask(ts, last_entry_et: str = "15:30", rth_only: bool = True) -> np.ndarray:
    """True on bars at whose OPEN a new position may be filled.

    ``rth_only=True``: 09:30 ET <= bar open <= ``last_entry_et``.
    ``rth_only=False``: any time from the 18:00 ET session start up to and including
    ``last_entry_et``; never in the daily break or on the weekend.
    """
    last = parse_hhmm(last_entry_et)
    et, _ = local_clock(ts, NY)
    closed = market_closed_mask(ts)
    if rth_only:
        return (et >= RTH_START) & (et < RTH_END) & (et <= last) & ~closed
    since_open = (et - DAY_START) % 1440               # minutes since 18:00 ET
    return (since_open <= (last - DAY_START) % 1440) & ~closed


def gap_before_mask(ts, gap_seconds: int = GAP_FLAT_SECONDS, bar_seconds: int | None = None) -> np.ndarray:
    """True on the last bar before any hole longer than ``gap_seconds`` in the timestamps
    (for bars coarser than ``gap_seconds`` a hole is anything beyond one bar; the bar size is
    taken from ``bar_seconds`` or inferred as the smallest spacing present).

    NOTE: element ``i`` depends on ``ts[i + 1]``. It encodes knowledge of the *schedule*
    (maintenance break, weekend, holiday close - all published in advance), and it also fires
    before unscheduled outages in the data, where it is conservative for a simulator (a position
    is never carried across missing data) but would not be knowable live. It must only be used
    as a force-flat / no-entry control, never as a predictive feature.
    """
    t = _as_ts(ts)
    out = np.zeros(len(t), dtype=bool)
    if len(t) > 1:
        d = np.diff(t)
        step = int(bar_seconds) if bar_seconds is not None else int(d.min())
        out[:-1] = d > max(int(gap_seconds), step)
    return out


def force_flat_mask(ts, flat_et: str = "15:55", gap_seconds: int = GAP_FLAT_SECONDS,
                    bar_seconds: int | None = None) -> np.ndarray:
    """True on bars where any open position must be closed and no entry may be filled:

    * every bar at/after ``flat_et`` within its trading day (i.e. from ``flat_et`` until the
      next 18:00 ET session start), and
    * the last bar before any data gap longer than ``gap_seconds`` (default 30 min), so a
      position never spans the maintenance break, a weekend, a holiday, a data hole or the
      contract-roll jump that sits inside such a break (see :func:`gap_before_mask`).
    """
    flat = parse_hhmm(flat_et)
    et, _ = local_clock(ts, NY)
    since_open = (et - DAY_START) % 1440
    return (since_open >= (flat - DAY_START) % 1440) | gap_before_mask(ts, gap_seconds, bar_seconds)
