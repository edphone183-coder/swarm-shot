"""Mean reversion to the RTH-anchored VWAP in a range regime.

Long (short is the mirror): the close is at least ``dev_min_atr`` ATR below RTH VWAP; the
Kaufman efficiency ratio of the last 30 bars is low (<= ``eff_max``: a random walk of 30 steps
has an expected ratio of about 0.18, so 0.25 means "no directional efficiency"); and the bar that
just completed is a rejection candle at the extreme -- it makes the lowest low of the last
``extreme_lookback`` bars, has a lower wick >= ``wick_min`` of its range, closes in the upper
part of its range (``close_loc >= close_loc_min``) and closes up (close > open), i.e. back
toward VWAP. Target hint = VWAP. Stop = the rejection low minus 0.25 ATR.

Thresholds are conventional priors stated in the brief (2.5 ATR) or standard candle heuristics;
none was tuned on the local data.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mesone.core.types import Bars, Signal

from .common import Context, roll_max, roll_min


@dataclass(frozen=True)
class VwapReversionParams:
    dev_min_atr: float = 2.5
    eff_max: float = 0.25
    wick_min: float = 0.4
    close_loc_min: float = 0.6
    extreme_lookback: int = 5
    stop_buffer_atr: float = 0.25
    cooldown_bars: int = 10


VWAP_REVERSION_PARAMS = VwapReversionParams()


def vwap_reversion(bars: Bars, feats: pd.DataFrame,
                   params: VwapReversionParams = VWAP_REVERSION_PARAMS) -> list[Signal]:
    """Rejection-candle fade back to RTH VWAP when price is stretched and the tape is inefficient."""
    p = params
    ctx = Context(bars, feats)
    n = ctx.n
    if n < p.extreme_lookback:
        return []
    dev = ctx.col("rth_vwap_dev_atr")
    eff = ctx.col("eff30")
    close_loc = ctx.col("close_loc")
    upper = ctx.col("upper_wick_ratio")
    lower = ctx.col("lower_wick_ratio")
    h, l, c, o = ctx.h, ctx.l, ctx.c, ctx.o
    with np.errstate(invalid="ignore"):
        regime = (eff <= p.eff_max) & ctx.decision_ok & (ctx.run_len >= p.extreme_lookback)
        long_ok = (regime & (dev <= -p.dev_min_atr) & (lower >= p.wick_min)
                   & (close_loc >= p.close_loc_min) & (c > o) & (l <= roll_min(l, p.extreme_lookback)))
        short_ok = (regime & (dev >= p.dev_min_atr) & (upper >= p.wick_min)
                    & (close_loc <= 1.0 - p.close_loc_min) & (c < o) & (h >= roll_max(h, p.extreme_lookback)))
    out: list[Signal] = []
    last = -10**9
    for i in np.flatnonzero(long_ok | short_ok):
        i = int(i)
        if i - last < p.cooldown_bars:
            continue
        side = 1 if long_ok[i] else -1
        atr = float(ctx.atr[i])
        vwap = float(c[i]) - float(dev[i]) * atr
        extreme = float(l[i] if side == 1 else h[i])
        extra = {
            "vwap_stretch_atr": abs(float(dev[i])),
            "rejection_wick_ratio": float(lower[i] if side == 1 else upper[i]),
            "rejection_range_atr": float(h[i] - l[i]) / atr,
            "extreme_to_vwap_atr": abs(vwap - extreme) / atr,
        }
        sig = ctx.make_signal(i, side, "vwap_reversion", extreme, p.stop_buffer_atr,
                              level=vwap, target_hint=vwap, extra=extra)
        if sig is not None:
            out.append(sig)
            last = i
    return out
