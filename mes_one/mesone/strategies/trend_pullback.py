"""Trend continuation after a pullback to the 20-EMA.

Long (short is the mirror):

* regime: the completed-15-minute trend (``htf15_trend``) and the 30-minute trend (``trend30``)
  are both up, and the 30-bar efficiency ratio is high (``eff30 >= eff_min``; a random walk
  averages about 0.18, so 0.30 denotes a directional tape);
* pullback: within the last ``touch_lookback`` bars the low reached the 20-EMA zone (low <=
  EMA + ``zone_atr`` ATR, EMA taken at the decision bar);
* trigger: the bar that just completed closes up (close > open) and above the EMA.

Stop = the pullback swing (lowest low of the last ``swing_lookback`` bars) minus 0.25 ATR.
All thresholds are a-priori (EMA 20 from the definition, the rest round-number priors); none was
tuned on the local data.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mesone.core.types import Bars, Signal

from .common import Context, roll_max, roll_min


@dataclass(frozen=True)
class TrendPullbackParams:
    eff_min: float = 0.30
    zone_atr: float = 0.25
    touch_lookback: int = 3
    swing_lookback: int = 5
    impulse_lookback: int = 10
    stop_buffer_atr: float = 0.25
    cooldown_bars: int = 10


TREND_PULLBACK_PARAMS = TrendPullbackParams()


def trend_pullback(bars: Bars, feats: pd.DataFrame,
                   params: TrendPullbackParams = TREND_PULLBACK_PARAMS) -> list[Signal]:
    """Continuation entry on a with-trend close after a pullback into the 20-EMA zone."""
    p = params
    ctx = Context(bars, feats)
    n = ctx.n
    need = max(p.swing_lookback, p.touch_lookback)
    if n < need:
        return []
    htf = ctx.col("htf15_trend")
    tr30 = ctx.col("trend30")
    eff = ctx.col("eff30")
    h, l, c, o, atr = ctx.h, ctx.l, ctx.c, ctx.o, ctx.atr
    ema = c - ctx.col("ema20_dist_atr") * atr
    with np.errstate(invalid="ignore"):
        base = ctx.decision_ok & (ctx.run_len >= need) & (eff >= p.eff_min) & np.isfinite(ema)
        long_ok = (base & (htf > 0) & (tr30 > 0) & (roll_min(l, p.touch_lookback) <= ema + p.zone_atr * atr)
                   & (c > o) & (c > ema))
        short_ok = (base & (htf < 0) & (tr30 < 0) & (roll_max(h, p.touch_lookback) >= ema - p.zone_atr * atr)
                    & (c < o) & (c < ema))
    swing_lo = roll_min(l, p.swing_lookback)
    swing_hi = roll_max(h, p.swing_lookback)
    imp_hi = pd.Series(h).rolling(p.impulse_lookback, min_periods=1).max().to_numpy()
    imp_lo = pd.Series(l).rolling(p.impulse_lookback, min_periods=1).min().to_numpy()
    out: list[Signal] = []
    last = -10**9
    for i in np.flatnonzero(long_ok ^ short_ok):
        i = int(i)
        if i - last < p.cooldown_bars:
            continue
        side = 1 if long_ok[i] else -1
        a = float(atr[i])
        swing = float(swing_lo[i] if side == 1 else swing_hi[i])
        impulse = float(imp_hi[i] if side == 1 else imp_lo[i])
        extra = {
            "pullback_depth_atr": abs(impulse - swing) / a,
            "pullback_to_ema_atr": side * (swing - float(ema[i])) / a,
            "trigger_body_atr": abs(float(c[i] - o[i])) / a,
            "trend_strength_atr": side * float(tr30[i]),
        }
        sig = ctx.make_signal(i, side, "trend_pullback", swing, p.stop_buffer_atr,
                              level=float(ema[i]), extra=extra)
        if sig is not None:
            out.append(sig)
            last = i
    return out
