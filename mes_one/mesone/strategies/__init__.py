"""Rule-based setups for MES One (simulation / research only -- nothing here routes orders).

Every strategy is ``fn(bars, feats) -> list[Signal]`` with decisions taken at the close of bar
``decision_idx`` from information up to and including that bar. Parameters live in module-level
frozen dataclasses whose defaults come from the setup definitions and stated priors -- they were
NOT tuned on the local data file.
"""
from __future__ import annotations

from typing import Callable

import pandas as pd

from mesone.core.types import Bars, Signal

from .common import COMMON, CommonParams, Context
from .failed_breakout import FAILED_BREAKOUT_PARAMS, LEVEL_KINDS, FailedBreakoutParams, failed_breakout
from .orb import ORB_PARAMS, OrbParams, orb
from .retest import RETEST_PARAMS, RetestParams, retest_plain, trend_retest
from .trend_pullback import TREND_PULLBACK_PARAMS, TrendPullbackParams, trend_pullback
from .vwap_reversion import VWAP_REVERSION_PARAMS, VwapReversionParams, vwap_reversion

Strategy = Callable[[Bars, pd.DataFrame], list[Signal]]

STRATEGIES: dict[str, Strategy] = {
    "trend_retest": trend_retest,
    "retest_plain": retest_plain,
    "orb": orb,
    "vwap_reversion": vwap_reversion,
    "failed_breakout": failed_breakout,
    "trend_pullback": trend_pullback,
}


def all_signals(bars: Bars, feats: pd.DataFrame, strategies: list[str] | None = None) -> list[Signal]:
    """Signals of the named strategies (default: all), ordered by (decision_idx, strategy).

    Conflicts between strategies are NOT resolved here; ``run_backtest`` rejects opposing
    signals on the same bar explicitly."""
    names = list(STRATEGIES) if strategies is None else list(strategies)
    unknown = [s for s in names if s not in STRATEGIES]
    if unknown:
        raise KeyError(f"unknown strategies {unknown}; known: {sorted(STRATEGIES)}")
    out: list[Signal] = []
    for name in names:
        out.extend(STRATEGIES[name](bars, feats))
    out.sort(key=lambda s: (s.decision_idx, s.strategy))
    return out


__all__ = ["STRATEGIES", "all_signals", "Context", "CommonParams", "COMMON", "LEVEL_KINDS",
           "RetestParams", "RETEST_PARAMS", "OrbParams", "ORB_PARAMS",
           "VwapReversionParams", "VWAP_REVERSION_PARAMS",
           "FailedBreakoutParams", "FAILED_BREAKOUT_PARAMS",
           "TrendPullbackParams", "TREND_PULLBACK_PARAMS",
           "trend_retest", "retest_plain", "orb", "vwap_reversion", "failed_breakout", "trend_pullback"]
