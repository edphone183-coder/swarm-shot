"""Shared experiment context: data, masks, features, signals and the pre-registered split.

The split follows research/PREREGISTRATION_cycle_001.md exactly: first 60% of tradable days =
research, one embargo day, the rest = holdout. A day is tradable when it has a full 390-minute
RTH session and is not the first session after a suspected contract roll (levels from before
the roll are not comparable; see reports/data_quality.md).
"""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from mesone.core.instruments import Instrument, get_instrument
from mesone.core.timeutil import et_minute_of_day, trading_day
from mesone.core.types import Bars, ExecConfig, Signal
from mesone.data import can_enter_mask, force_flat_mask, suspected_rolls
from mesone.features import compute_features
from mesone.strategies import STRATEGIES, all_signals

COSTS_CENTS = (450, 700, 1200)
DELAYS = (0, 1, 2)
RESEARCH_FRACTION = 0.60
EMBARGO_DAYS = 1


def standard_profile(cost_cents: int = 700, delay: int = 1, **kw) -> ExecConfig:
    """Standard comparable profile: entry delayed `delay` bars, discretionary exits delayed the same."""
    return ExecConfig(entry_delay_bars=delay, exit_delay_bars=delay, round_trip_cost_cents=cost_cents, **kw)


@dataclass
class Context:
    bars: Bars
    inst: Instrument
    feats: pd.DataFrame
    day: np.ndarray                    # trading day per bar
    can_enter: np.ndarray
    force_flat: np.ndarray
    signals: list[Signal]
    tradable_days: list[int]
    research_days: list[int]
    embargo_days: list[int]
    holdout_days: list[int]
    excluded_days: dict[int, str]
    rolls: list[dict]
    dataset_hash: str
    timings: dict = field(default_factory=dict)

    def signals_for(self, days: list[int], strategy: str | None = None) -> list[Signal]:
        dset = set(days)
        return [s for s in self.signals if int(self.day[s.decision_idx]) in dset
                and (strategy is None or s.strategy == strategy)]

    def enter_mask_for(self, days: list[int]) -> np.ndarray:
        return self.can_enter & np.isin(self.day, np.asarray(days, dtype=np.int64))


def bars_hash(bars: Bars) -> str:
    h = hashlib.sha256()
    for a in (bars.ts, bars.o, bars.h, bars.l, bars.c, bars.v):
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def build_context(bars: Bars, strategies: list[str] | None = None, *,
                  known_excluded: dict[int, str] | None = None) -> Context:
    """``known_excluded`` (trading day -> reason) replaces the price-gap roll heuristic when the
    data source identifies rolls and data holes itself (e.g. by contract identifier)."""
    t0 = time.time()
    inst = get_instrument(bars.symbol)
    day = trading_day(bars.ts)
    minute = et_minute_of_day(bars.ts)
    rth = (minute >= 570) & (minute < 960)
    rth_count = pd.Series(rth.astype(int)).groupby(day).sum()

    rolls = [] if (bars.synthetic or known_excluded is not None) else suspected_rolls(bars)
    excluded: dict[int, str] = dict(known_excluded or {})
    for r in rolls:
        nxt = r.get("next_idx")
        if nxt is not None and 0 <= int(nxt) < len(day):
            excluded[int(day[int(nxt)])] = "first session after suspected contract roll"
    for d, n in rth_count.items():
        if n < 390 and int(d) not in excluded:
            excluded[int(d)] = f"incomplete RTH session ({int(n)} of 390 minutes)"

    tradable = [int(d) for d in sorted(rth_count.index) if int(d) not in excluded]
    n_res = int(np.floor(len(tradable) * RESEARCH_FRACTION))
    research = tradable[:n_res]
    embargo = tradable[n_res:n_res + EMBARGO_DAYS]
    holdout = tradable[n_res + EMBARGO_DAYS:]

    t1 = time.time()
    feats = compute_features(bars)
    t2 = time.time()
    sigs = all_signals(bars, feats, strategies)
    t3 = time.time()
    can_enter = can_enter_mask(bars.ts) & np.isin(day, np.asarray(tradable, dtype=np.int64))
    ff = force_flat_mask(bars.ts, bar_seconds=bars.bar_seconds)
    return Context(bars, inst, feats, day, can_enter, ff, sigs, tradable, research, embargo, holdout, excluded,
                   rolls, bars_hash(bars),
                   {"prep_s": round(t1 - t0, 2), "features_s": round(t2 - t1, 2), "signals_s": round(t3 - t2, 2)})
