"""Failed breakout / liquidity-sweep reversal.

Levels considered (resting-liquidity references): the most recent CONFIRMED k=10 swing extreme,
the prior trading day's RTH high/low and the overnight high/low.

Short setup at decision bar i for a high level L (long is the exact mirror on low levels):

* reference bar b = i - (max_bars + 1): its high has not traded through L (high <= L). The swing
  level is the one known at bar b, so a level cannot be defined by the sweep itself;
* some bar s in ``b+1 .. i`` trades at least ``min_sweep_ticks`` above L (the sweep);
* every bar from s up to i-1 still closes at or above L, and bar i closes back below L
  (the FIRST close back inside, at most ``max_bars`` bars after the sweep bar);
* all bars b .. i are time-adjacent and inside the same RTH session.

If several levels qualify the most extreme one (highest for shorts) defines the trade. If a long
and a short setup qualify on the same bar there is no signal. Stop = the sweep extreme plus
0.25 ATR. ``max_bars = 3`` and the 1-tick sweep are the brief's definition; nothing is fitted.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mesone.core.types import Bars, Signal

from .common import Context, lag, roll_max

#: codes written to ``Signal.features['level_kind']``
LEVEL_KINDS = {"prior_day": 1.0, "overnight": 2.0, "swing_k10": 3.0}


@dataclass(frozen=True)
class FailedBreakoutParams:
    max_bars: int = 3
    min_sweep_ticks: int = 1
    stop_buffer_atr: float = 0.25
    cooldown_bars: int = 5


FAILED_BREAKOUT_PARAMS = FailedBreakoutParams()


def _side_candidates(ctx: Context, levels: dict[str, np.ndarray], sign: float, p: FailedBreakoutParams
                     ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Evaluate the sweep pattern for high levels (sign=+1) or, on mirrored prices, low levels.

    Returns (qualifies, chosen level, level kind, bars since the sweep bar) per bar.
    """
    n = ctx.n
    hi = ctx.h if sign > 0 else -ctx.l          # mirrored: sweeping a low == sweeping a high of -price
    cl = sign * ctx.c
    K = p.max_bars
    best_ok = np.zeros(n, dtype=bool)
    best_level = np.full(n, -np.inf)
    best_kind = np.zeros(n)
    best_age = np.zeros(n)
    ref_hi = lag(hi, K + 1)
    for kind, raw in levels.items():
        L = sign * raw
        with np.errstate(invalid="ignore"):
            base = np.isfinite(L) & (ref_hi <= L) & (cl < L)
            ok = np.zeros(n, dtype=bool)
            age = np.zeros(n)
            earlier_sweep = np.zeros(n, dtype=bool)      # a sweep on a bar before i-d inside the window
            for d in range(K, -1, -1):                   # sweep bar s = i - d, earliest first
                sweep_here = lag(hi, d) >= L + p.min_sweep_ticks if d else hi >= L + p.min_sweep_ticks
                first = sweep_here & ~earlier_sweep
                held = np.ones(n, dtype=bool)            # closes of s .. i-1 stayed at/above L
                for e in range(d, 0, -1):
                    held &= lag(cl, e) >= L
                hit = base & first & held
                age = np.where(hit, float(d), age)
                ok |= hit
                earlier_sweep |= sweep_here
            better = ok & (L > best_level)
        best_level = np.where(better, L, best_level)
        best_kind = np.where(better, LEVEL_KINDS[kind], best_kind)
        best_age = np.where(better, age, best_age)
        best_ok |= ok
    return best_ok, sign * best_level, best_kind, best_age


def failed_breakout(bars: Bars, feats: pd.DataFrame,
                    params: FailedBreakoutParams = FAILED_BREAKOUT_PARAMS) -> list[Signal]:
    """Reversal after a sweep of a swing / prior-day / overnight extreme that closes back inside."""
    p = params
    ctx = Context(bars, feats)
    n, K = ctx.n, p.max_bars
    if n < K + 2:
        return []
    is_rth = feats["is_rth"].to_numpy() == 1
    window_ok = (ctx.decision_ok & (ctx.run_len >= K + 2)
                 & np.r_[np.zeros(K + 1, dtype=bool), is_rth[:n - K - 1]])     # bar b is in RTH too
    highs = {"prior_day": ctx.level_from_dist("pdh_dist"), "overnight": ctx.level_from_dist("onh_dist"),
             "swing_k10": lag(ctx.col("last_swing_high_k10"), K + 1)}
    lows = {"prior_day": ctx.level_from_dist("pdl_dist"), "overnight": ctx.level_from_dist("onl_dist"),
            "swing_k10": lag(ctx.col("last_swing_low_k10"), K + 1)}
    s_ok, s_level, s_kind, s_age = _side_candidates(ctx, highs, +1.0, p)     # sweep of highs -> short
    l_ok, l_level, l_kind, l_age = _side_candidates(ctx, lows, -1.0, p)      # sweep of lows  -> long
    ext_hi = roll_max(ctx.h, K + 1)
    ext_lo = -roll_max(-ctx.l, K + 1)
    out: list[Signal] = []
    last = -10**9
    for i in np.flatnonzero((s_ok ^ l_ok) & window_ok):
        i = int(i)
        if i - last < p.cooldown_bars:
            continue
        side = -1 if s_ok[i] else 1
        level = float(s_level[i] if side == -1 else l_level[i])
        extreme = float(ext_hi[i] if side == -1 else ext_lo[i])
        atr = float(ctx.atr[i])
        extra = {
            "sweep_excess_atr": abs(extreme - level) / atr,
            "close_back_inside_atr": abs(level - float(ctx.c[i])) / atr,
            "level_kind": float(s_kind[i] if side == -1 else l_kind[i]),
            "bars_since_sweep": float(s_age[i] if side == -1 else l_age[i]),
        }
        sig = ctx.make_signal(i, side, "failed_breakout", extreme, p.stop_buffer_atr, level=level, extra=extra)
        if sig is not None:
            out.append(sig)
            last = i
    return out
