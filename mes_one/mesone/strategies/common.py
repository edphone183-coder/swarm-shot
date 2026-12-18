"""Shared plumbing for all strategies: decision context, session gate, structural stops.

Rules enforced here for every strategy (see ``docs/INTERFACES.md`` and the task brief):

* A decision at index ``i`` is taken at the CLOSE of bar ``i`` from ``feats`` rows ``<= i`` and
  ``bars[..i]`` only.
* RTH decisions only: the decision TIME (close of bar ``i``) must lie in 09:35-15:30 ET.
* The stop is a structural invalidation price pushed further away by a volatility buffer
  (a multiple of ATR, never a fixed distance) and rounded AWAY from the entry to a whole tick.
  The implied risk measured from the decision close must be 6..80 ticks, otherwise no signal.
* ``max_reward_ticks`` = ``reward_cap_mult * mins_remaining_expected_range`` so that the
  simulator rejects (and journals) trades whose 3R target is not plausibly reachable today.
* ``Signal.features`` = every feature of row ``i`` as a float (NaN -> 0.0, counted in
  ``_nan_count``) plus the setup's own measurements.

Defaults are a-priori choices from the strategy definitions; nothing here was tuned on data.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from mesone.core.timeutil import trading_day
from mesone.core.types import Bars, Signal


@dataclass(frozen=True)
class CommonParams:
    decision_start_et: int = 9 * 60 + 35    # earliest decision time (bar CLOSE), minute of ET day
    decision_end_et: int = 15 * 60 + 30     # latest decision time
    min_risk_ticks: int = 6
    max_risk_ticks: int = 80
    reward_cap_mult: float = 1.5            # max_reward_ticks = mult * atr14 * sqrt(minutes to RTH close)
    expiry_bars: int = 3


COMMON = CommonParams()

# Stop-size limits are in ticks, and a tick is a different fraction of price on each market. The
# Nasdaq-100 contracts move roughly four times as many 0.25 ticks as the S&P 500 contracts, so
# their limits are four times wider. Fixed a priori (cycle 003 pre-registration), not fitted.
COMMON_BY_SYMBOL: dict[str, CommonParams] = {
    "MNQ": CommonParams(min_risk_ticks=24, max_risk_ticks=320),
    "NQ": CommonParams(min_risk_ticks=24, max_risk_ticks=320),
}


def common_for(symbol: str) -> CommonParams:
    return COMMON_BY_SYMBOL.get(symbol, COMMON)

REQUIRED_COLUMNS = ("atr14", "et_minute", "is_rth", "mins_remaining_expected_range")


class Context:
    """Arrays shared by the strategies for one (bars, feats) pair. Built once per call."""

    def __init__(self, bars: Bars, feats: pd.DataFrame, common: CommonParams | None = None) -> None:
        common = common if common is not None else common_for(bars.symbol)
        if len(feats) != len(bars):
            raise ValueError(f"feats has {len(feats)} rows but bars has {len(bars)}")
        missing = [k for k in REQUIRED_COLUMNS if k not in feats.columns]
        if missing:
            raise KeyError(f"feature frame lacks required columns: {missing}")
        self.bars = bars
        self.feats = feats
        self.common = common
        self.n = len(bars)
        self.o = bars.o.astype(np.float64)
        self.h = bars.h.astype(np.float64)
        self.l = bars.l.astype(np.float64)
        self.c = bars.c.astype(np.float64)
        self.columns = [str(k) for k in feats.columns]
        self.matrix = feats.to_numpy(dtype=np.float64)
        atr = feats["atr14"].to_numpy(dtype=np.float64)
        self.atr = np.where(atr > 0, atr, np.nan)
        self.mre = feats["mins_remaining_expected_range"].to_numpy(dtype=np.float64)
        et_min = feats["et_minute"].to_numpy(dtype=np.int64)
        self.et_min = et_min
        decision_time = et_min + bars.bar_seconds // 60
        self.decision_ok = ((feats["is_rth"].to_numpy() == 1)
                            & (decision_time >= common.decision_start_et)
                            & (decision_time <= common.decision_end_et)
                            & np.isfinite(self.atr) & np.isfinite(self.mre))
        # run_len[i] = number of time-adjacent bars ending at i (1 = isolated)
        idx = np.arange(self.n)
        brk = np.ones(self.n, dtype=bool)
        if self.n > 1:
            brk[1:] = np.diff(bars.ts) != bars.bar_seconds
        self.run_len = idx - np.maximum.accumulate(np.where(brk, idx, 0)) + 1
        td = trading_day(bars.ts) if self.n else np.zeros(0, dtype=np.int64)
        new_day = np.ones(self.n, dtype=bool)
        if self.n > 1:
            new_day[1:] = td[1:] != td[:-1]
        self.day_idx = np.cumsum(new_day) - 1

    def col(self, name: str) -> np.ndarray:
        if name not in self.feats.columns:
            raise KeyError(f"strategy needs feature column '{name}'")
        return self.feats[name].to_numpy(dtype=np.float64)

    def level_from_dist(self, dist_col: str) -> np.ndarray:
        """Absolute level (ticks, float) recovered from a signed ATR distance: close - dist*atr.

        Integer levels are recovered exactly with ``np.rint``; NaN where unavailable."""
        d = self.col(dist_col)
        return np.rint(self.c - d * self.atr)

    def snapshot(self, i: int) -> dict[str, Any]:
        row = self.matrix[i]
        out: dict[str, Any] = {}
        nan_count = 0
        for k, x in zip(self.columns, row.tolist()):
            if math.isfinite(x):
                out[k] = float(x)
            else:
                out[k] = 0.0
                nan_count += 1
        out["_nan_count"] = int(nan_count)
        return out

    def make_signal(self, i: int, side: int, strategy: str, structural: float, buffer_atr: float,
                    level: float | None = None, target_hint: float | None = None,
                    extra: dict[str, float] | None = None) -> Signal | None:
        """Build a Signal with the stop ``buffer_atr`` ATR beyond ``structural``; None if any rule fails."""
        if not bool(self.decision_ok[i]):
            return None
        atr = float(self.atr[i])
        raw = float(structural) - side * buffer_atr * atr
        if not math.isfinite(raw):
            return None
        stop = math.floor(raw) if side == 1 else math.ceil(raw)      # round away from the entry
        close = int(self.bars.c[i])
        risk = side * (close - stop)
        cm = self.common
        if risk < cm.min_risk_ticks or risk > cm.max_risk_ticks:
            return None
        max_reward = int(math.floor(cm.reward_cap_mult * float(self.mre[i])))
        hint: int | None = None
        if target_hint is not None and math.isfinite(target_hint):
            h_ticks = int(round(target_hint))
            if side * (h_ticks - close) > 0:                         # a target must be ahead of price
                hint = h_ticks
        feats = self.snapshot(i)
        feats["side"] = float(side)
        feats["risk_ticks_at_decision"] = float(risk)
        feats["risk_atr_at_decision"] = float(risk / atr)
        feats["stop_buffer_atr"] = float(buffer_atr)
        feats["max_reward_ticks"] = float(max_reward)
        feats["has_target_hint"] = 1.0 if hint is not None else 0.0
        if extra:
            for k, x in extra.items():
                x = float(x)
                feats[k] = x if math.isfinite(x) else 0.0
        return Signal(decision_idx=int(i), side=int(side), strategy=strategy, stop_ticks=int(stop),
                      level_ticks=None if level is None or not math.isfinite(level) else int(round(level)),
                      target_hint_ticks=hint, max_reward_ticks=max_reward,
                      expiry_bars=cm.expiry_bars, features=feats)


def roll_max(x: np.ndarray, w: int) -> np.ndarray:
    """max(x[i-w+1..i]) (NaN until w bars exist)."""
    return pd.Series(x).rolling(w).max().to_numpy()


def roll_min(x: np.ndarray, w: int) -> np.ndarray:
    return pd.Series(x).rolling(w).min().to_numpy()


def lag(x: np.ndarray, d: int) -> np.ndarray:
    """out[i] = x[i-d]; NaN for the first d rows."""
    out = np.full(len(x), np.nan)
    if d < len(x):
        out[d:] = x[:len(x) - d]
    return out
