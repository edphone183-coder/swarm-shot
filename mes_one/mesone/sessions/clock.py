"""The three trading sessions of the 23-hour futures day, in New York time.

    ASIA    18:00 - 03:00   (Tokyo/Sydney hours; quiet)
    LONDON  03:00 - 09:30   (European hours; busier)
    NY      09:30 - 16:00   (US cash hours; busiest)
    LATE    16:00 - 17:00   (no trading by this system)

Boundaries are fixed in New York time. London and Tokyo change their clocks on different dates
from New York (or not at all), so for a few weeks a year the local open is an hour off these
boundaries; that is a stated simplification, not corrected here.

Rules: one position at a time, entries from 5 minutes after a session starts until 30 minutes
before it ends, and every position is closed 5 minutes before its session ends. Nothing is held
from one session into the next, through the daily break, or over a data gap.
"""
from __future__ import annotations

import numpy as np

from mesone.core.timeutil import to_local
from mesone.data.sessions import gap_before_mask, market_closed_mask

ASIA, LONDON, NY, LATE = 0, 1, 2, 3
NAMES = ["ASIA", "LONDON", "NY", "LATE"]
START = {ASIA: 1080, LONDON: 180, NY: 570, LATE: 960}       # minute of the ET day
LENGTH = {ASIA: 540, LONDON: 390, NY: 390, LATE: 60}
ENTRY_FROM_MIN = 5
ENTRY_UNTIL_BEFORE_END = 30
FLAT_BEFORE_END = 5


def et_minute(ts: np.ndarray) -> np.ndarray:
    loc = to_local(ts)
    return (loc.hour * 60 + loc.minute).to_numpy().astype(np.int64)


def session_code(et_min: np.ndarray) -> np.ndarray:
    m = np.asarray(et_min)
    return np.select([(m >= 1080) | (m < 180), (m >= 180) & (m < 570), (m >= 570) & (m < 960)],
                     [ASIA, LONDON, NY], LATE).astype(np.int64)


def session_minute(et_min: np.ndarray, code: np.ndarray) -> np.ndarray:
    """Minutes since the session started (0 on its first bar)."""
    start = np.array([START[k] for k in range(4)])[code]
    return (np.asarray(et_min) - start) % 1440


def session_masks(ts: np.ndarray, bar_seconds: int = 60) -> tuple[np.ndarray, np.ndarray]:
    """(can_enter, force_flat) for round-the-clock session trading; see the module rules."""
    m = et_minute(ts)
    code = session_code(m)
    sm = session_minute(m, code)
    length = np.array([LENGTH[k] for k in range(4)])[code]
    closed = market_closed_mask(ts)
    tradable = (code != LATE) & ~closed
    can_enter = tradable & (sm >= ENTRY_FROM_MIN) & (sm < length - ENTRY_UNTIL_BEFORE_END)
    force_flat = ~tradable | (sm >= length - FLAT_BEFORE_END) | gap_before_mask(ts, bar_seconds=bar_seconds)
    return can_enter, force_flat
