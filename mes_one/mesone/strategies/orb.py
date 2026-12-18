"""Opening-range breakout.

The opening range (OR) is the high/low of the first 30 RTH minutes (09:30-10:00 ET) and is
exposed by the feature frame only from the 10:00 bar. Long: the FIRST bar of the trading day
whose close is above the OR high; short: the first close below the OR low. At most one signal
per direction per day -- if the first qualifying close fails a rule (risk cap, decision
window) that direction is spent for the day; it is never retried on a later, cherry-picked bar.

Stop = the OR midpoint or 1.0 ATR from the close, whichever is FURTHER from the close. A stop
further than 80 ticks means no signal. Parameters are the textbook definition, not fitted.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mesone.core.types import Bars, Signal

from .common import Context


@dataclass(frozen=True)
class OrbParams:
    min_stop_atr: float = 1.0


ORB_PARAMS = OrbParams()


def _first_per_day(flag: np.ndarray, day_idx: np.ndarray) -> np.ndarray:
    if not len(flag):
        return flag
    cnt = pd.Series(flag.astype(np.int64)).groupby(day_idx).cumsum().to_numpy()
    return flag & (cnt == 1)


def orb(bars: Bars, feats: pd.DataFrame, params: OrbParams = ORB_PARAMS) -> list[Signal]:
    """First close beyond the 30-minute RTH opening range (one per direction per day)."""
    ctx = Context(bars, feats)
    orh = ctx.level_from_dist("orh_dist")
    orl = ctx.level_from_dist("orl_dist")
    c = ctx.c
    with np.errstate(invalid="ignore"):
        up = np.isfinite(orh) & (c > orh)
        dn = np.isfinite(orl) & (c < orl)
    first_up = _first_per_day(up, ctx.day_idx)
    first_dn = _first_per_day(dn, ctx.day_idx)
    out: list[Signal] = []
    for i in np.flatnonzero((first_up | first_dn) & ctx.decision_ok):
        i = int(i)
        side = 1 if first_up[i] else -1
        atr = float(ctx.atr[i])
        hi, lo = float(orh[i]), float(orl[i])
        mid = (hi + lo) / 2.0
        vol_stop = float(c[i]) - side * params.min_stop_atr * atr
        structural = min(mid, vol_stop) if side == 1 else max(mid, vol_stop)
        level = hi if side == 1 else lo
        extra = {
            "breakout_strength_atr": side * (float(c[i]) - level) / atr,
            "or_width_atr": (hi - lo) / atr,
            "stop_is_or_midpoint": 1.0 if structural == mid else 0.0,
            "mins_after_or": float(ctx.et_min[i] - 600),
        }
        sig = ctx.make_signal(i, side, "orb", structural, 0.0, level=level, extra=extra)
        if sig is not None:
            out.append(sig)
    return out
