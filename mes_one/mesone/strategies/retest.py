"""Breakout-retest strategies: ``trend_retest`` (the prior system's setup) and ``retest_plain``.

Definition (decision bar = i, the 5th bar of the pattern window):

* Level window: the 15 completed bars ``i-19 .. i-5``. Resistance R = their highest high,
  support S = their lowest low.
* Pattern window: the 5 bars ``i-4 .. i``.
  Long: some bar j among the first four closes above R (the breakout); a LATER bar t in
  ``j+1 .. i`` trades back down to R (low <= R, the retest); bar i closes above R with a bullish
  body (close > open). Short is the exact mirror on S.
* ``trend_retest`` additionally requires the 30-minute trend measured BEFORE the pattern window
  (feature ``trend30`` at bar ``i-5`` = close[i-5] - close[i-35]) to point in the trade direction.
* Exactly one side may qualify. All 20 bars must be time-adjacent (no data gap inside the setup).
* Stop = lowest low (highest high) of the retest bars ``j+1 .. i`` minus (plus) 0.25 ATR.

The numbers 15 / 5 / 30 are the prior system's definition, 0.25 ATR is the brief's buffer;
none of them was tuned on the local data. ``retest_plain`` exists so that the marginal value of
the trend filter can be measured honestly.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mesone.core.types import Bars, Signal

from .common import Context, lag, roll_max, roll_min


@dataclass(frozen=True)
class RetestParams:
    level_bars: int = 15
    window_bars: int = 5
    stop_buffer_atr: float = 0.25
    cooldown_bars: int = 5


RETEST_PARAMS = RetestParams()


def _retest(bars: Bars, feats: pd.DataFrame, p: RetestParams, name: str, use_trend: bool) -> list[Signal]:
    ctx = Context(bars, feats)
    n, W, LB = ctx.n, p.window_bars, p.level_bars
    if n < W + LB:
        return []
    h, l, c, o = ctx.h, ctx.l, ctx.c, ctx.o
    res = lag(roll_max(h, LB), W)            # highest high of bars i-W-LB+1 .. i-W
    sup = lag(roll_min(l, LB), W)
    trend_before = lag(ctx.col("trend30"), W)
    long_pat = np.zeros(n, dtype=bool)
    short_pat = np.zeros(n, dtype=bool)
    with np.errstate(invalid="ignore"):
        for d in range(1, W):                # breakout close on bar i-d (one of the first four)
            low_after = roll_min(l, d)       # lowest low of the d bars after the breakout bar
            high_after = roll_max(h, d)
            long_pat |= (lag(c, d) > res) & (low_after <= res)
            short_pat |= (lag(c, d) < sup) & (high_after >= sup)
        long_ok = long_pat & (c > res) & (c > o)
        short_ok = short_pat & (c < sup) & (c < o)
        if use_trend:
            long_ok &= trend_before > 0
            short_ok &= trend_before < 0
    cand = (long_ok ^ short_ok) & ctx.decision_ok & (ctx.run_len >= W + LB)
    out: list[Signal] = []
    last = -10**9
    for i in np.flatnonzero(cand):
        i = int(i)
        if i - last < p.cooldown_bars:
            continue
        side = 1 if long_ok[i] else -1
        level = float(res[i] if side == 1 else sup[i])
        first4 = range(i - W + 1, i)
        j = next(t for t in first4 if side * (c[t] - level) > 0)        # earliest breakout close
        retest = slice(j + 1, i + 1)
        extreme = float(l[retest].min() if side == 1 else h[retest].max())
        atr = float(ctx.atr[i])
        beyond = max(side * (float(c[t]) - level) for t in first4)
        tb = float(trend_before[i])
        extra = {
            "breakout_strength_atr": beyond / atr,
            "retest_depth_atr": side * (level - extreme) / atr,
            "close_beyond_level_atr": side * (float(c[i]) - level) / atr,
            "level_width_atr": float(res[i] - sup[i]) / atr,
            "bars_breakout_to_decision": float(i - j),
            "trend_before_atr": side * tb if np.isfinite(tb) else 0.0,
        }
        sig = ctx.make_signal(i, side, name, extreme, p.stop_buffer_atr, level=level, extra=extra)
        if sig is not None:
            out.append(sig)
            last = i
    return out


def trend_retest(bars: Bars, feats: pd.DataFrame, params: RetestParams = RETEST_PARAMS) -> list[Signal]:
    """Trend-confirmed breakout retest (faithful re-implementation of the prior system's setup)."""
    return _retest(bars, feats, params, "trend_retest", use_trend=True)


def retest_plain(bars: Bars, feats: pd.DataFrame, params: RetestParams = RETEST_PARAMS) -> list[Signal]:
    """The same breakout retest WITHOUT the 30-minute trend filter (control for the filter)."""
    return _retest(bars, feats, params, "retest_plain", use_trend=False)
