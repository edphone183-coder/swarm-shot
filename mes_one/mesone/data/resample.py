"""Causal multi-timeframe support.

``resample`` builds higher-timeframe (HTF) bars from base bars and emits a bar ONLY when it is
complete. ``last_completed_htf_index`` maps every base bar to the newest HTF bar that has fully
closed by the time the base bar itself has closed - e.g. at the 10:07 one-minute bar (data
available 10:08:00) the 10:00-10:15 bar is still forming and is NOT visible; the newest visible
15-minute bar is 09:45-10:00. At the 10:14 bar (available 10:15:00) the 10:00-10:15 bar is.
"""
from __future__ import annotations

import math

import numpy as np

from mesone.core.types import Bars

from .sessions import DAY_START, NY, local_clock

SESSION_SECONDS = 23 * 3600          # 18:00 -> 17:00 ET


def session_start_ts(ts) -> np.ndarray:
    """UTC epoch second of the 18:00 ET session start of the trading day each stamp belongs to.
    (ET never changes clocks while the market is open, so wall-clock subtraction is exact.)"""
    t = np.asarray(ts, dtype=np.int64)
    et_min, _ = local_clock(t, NY)
    since = ((et_min - DAY_START) % 1440) * 60 + (t % 60)
    return t - since


def resample(bars: Bars, seconds: int, min_coverage: float = 1.0, origin: str = "auto") -> Bars:
    """Aggregate ``bars`` into bars of ``seconds`` (a multiple of ``bars.bar_seconds``).

    Only COMPLETE bars are emitted:

    * a bucket needs at least ``ceil(min_coverage * expected)`` base bars (default: all of
      them - a bucket touched by any missing base bar, a break or a data hole is dropped);
    * a bucket whose end lies beyond the end of the data is never emitted, so the output for a
      prefix of the data is always a prefix of the output for the full data.

    ``origin="utc"`` aligns buckets to the UTC epoch (identical to wall-clock alignment for
    every size up to one hour). ``origin="session"`` aligns them to the 18:00 ET session start;
    the final bucket of a session is truncated at the 17:00 ET close and its expected bar count
    shrinks accordingly (``seconds=86400`` therefore yields one bar per 23-hour trading day).
    ``"auto"`` picks ``"utc"`` up to one hour and ``"session"`` above.

    The HTF bar's ``ts`` is the bucket OPEN and its ``bar_seconds`` is ``seconds``; its content
    is available at ``ts + seconds``.
    """
    bs = int(bars.bar_seconds)
    seconds = int(seconds)
    if seconds < bs or seconds % bs:
        raise ValueError(f"target {seconds}s must be a multiple of the base bar ({bs}s)")
    if not (0.0 < min_coverage <= 1.0):
        raise ValueError("min_coverage must be in (0, 1]")
    if origin not in ("auto", "utc", "session"):
        raise ValueError("origin must be 'auto', 'utc' or 'session'")
    if origin == "auto":
        origin = "utc" if seconds <= 3600 else "session"
    n = len(bars)
    src = f"resample({bars.source},{seconds}s,{origin})"
    if n == 0:
        z = np.zeros(0, np.int64)
        return Bars(bars.symbol, z, z, z, z, z, z, seconds, src, bars.synthetic)
    ts = bars.ts
    if np.any(ts % bs):
        raise ValueError("base bars are not on their own time grid; cannot resample safely")
    per = seconds // bs
    if origin == "utc":
        key = ts // seconds * seconds
        expected_all = None
    else:
        start = session_start_ts(ts)
        key = start + (ts - start) // seconds * seconds
        expected_all = np.minimum(seconds, start + SESSION_SECONDS - key) // bs
    first = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    last = np.r_[first[1:], n] - 1
    count = last - first + 1
    expected = np.full(len(first), per, dtype=np.int64) if expected_all is None else np.maximum(expected_all[first], 1)
    need = np.ceil(min_coverage * expected - 1e-9).astype(np.int64)
    ok = (count >= need) & (key[first] + seconds <= ts[-1] + bs)
    if origin == "session":          # a truncated final session bucket closes with the session
        ok = (count >= need) & (key[first] + expected * bs <= ts[-1] + bs)
    o = bars.o[first]
    h = np.maximum.reduceat(bars.h, first)
    l = np.minimum.reduceat(bars.l, first)
    c = bars.c[last]
    v = np.add.reduceat(bars.v, first)
    return Bars(bars.symbol, key[first][ok], o[ok], h[ok], l[ok], c[ok], v[ok], seconds, src, bars.synthetic)


def last_completed_htf_index(bars: Bars, htf: Bars) -> np.ndarray:
    """For each base bar ``i``: index of the newest ``htf`` bar that is fully available when
    base bar ``i`` has completed, i.e. ``htf.ts[j] + htf.bar_seconds <= bars.ts[i] + bars.bar_seconds``;
    ``-1`` if there is none yet. Safe to use for decisions taken at bar ``i``."""
    if htf.bar_seconds < bars.bar_seconds:
        raise ValueError("htf bars must not be finer than the base bars")
    avail = htf.ts + int(htf.bar_seconds)
    decide = bars.ts + int(bars.bar_seconds)
    return (np.searchsorted(avail, decide, side="right") - 1).astype(np.int64)


def htf_feature_asof(bars: Bars, htf: Bars, values: np.ndarray, fill: float = math.nan) -> np.ndarray:
    """Project a per-HTF-bar array onto the base bars without look-ahead (``fill`` before the
    first completed HTF bar)."""
    values = np.asarray(values)
    if len(values) != len(htf):
        raise ValueError("values must have one entry per htf bar")
    idx = last_completed_htf_index(bars, htf)
    out = np.full(len(bars), fill, dtype=np.float64)
    m = idx >= 0
    out[m] = values[idx[m]]
    return out
