"""SYNTHETIC trade factory for ENGINEERING TESTS ONLY.

Trades built here are not market results. They exist so the metrics, champion and Monte Carlo
code can be tested against hand-computable values. Never report numbers derived from them as
performance.
"""
from __future__ import annotations

from typing import Sequence

import numpy as np
import pandas as pd

from mesone.core.bracket import plan_bracket
from mesone.core.instruments import get_instrument
from mesone.core.types import ExecConfig, Signal, Trade

SYNTHETIC_LABEL = "SYNTHETIC (engineering test data, not market results)"


def et_ts(stamp: str) -> int:
    """UTC epoch seconds of an America/New_York wall-clock string such as '2024-03-04 10:15'."""
    return int(pd.Timestamp(stamp, tz="America/New_York").timestamp())


def make_trade(entry_ts: int, outcome: str | int = "target", *, risk_ticks: int = 20, side: int = 1,
               strategy: str = "synthetic", qty: int = 1, bars_held: int = 5, entry_ticks: int = 20000,
               cost_cents: int = 700, marks_cents: Sequence[int] | None = None, ambiguous: bool = False,
               exit_reason: str | None = None, mfe_ticks: int | None = None, mae_ticks: int | None = None,
               decision_idx: int = 0) -> Trade:
    """Build one SYNTHETIC ``Trade`` with internally consistent accounting.

    ``outcome``: ``"target"`` (full planned reward), ``"stop"`` (full planned risk) or an integer
    P&L in ticks per contract (recorded as a ``time`` exit unless ``exit_reason`` is given).
    ``marks_cents`` defaults to a flat zero-P&L mark (minus costs) for each bar held.
    """
    inst = get_instrument("MES")
    cfg = ExecConfig(round_trip_cost_cents=cost_cents)
    plan, why = plan_bracket(inst, side, entry_ticks, entry_ticks - side * risk_ticks, cfg, qty)
    if plan is None:
        raise ValueError(f"cannot build synthetic plan: {why}")
    if outcome == "target":
        pnl_ticks, reason = plan.reward_ticks, "target"
    elif outcome == "stop":
        pnl_ticks, reason = -plan.risk_ticks, "stop"
    elif isinstance(outcome, (int, np.integer)) and not isinstance(outcome, bool):
        pnl_ticks, reason = int(outcome), "time"
    else:
        raise ValueError("outcome must be 'target', 'stop' or an integer tick P&L")
    reason = exit_reason or reason
    gross = pnl_ticks * inst.tick_value_cents * qty
    cost = cost_cents * qty
    if marks_cents is None:
        marks = np.full(bars_held, -cost, dtype=np.int64)
    else:
        marks = np.asarray(list(marks_cents), dtype=np.int64)
        bars_held = int(marks.size)
    sig = Signal(decision_idx=decision_idx, side=side, strategy=strategy, stop_ticks=plan.stop_ticks)
    return Trade(
        signal=sig, plan=plan, fill_idx=decision_idx + 1, exit_idx=decision_idx + 1 + bars_held,
        entry_ts=int(entry_ts), exit_ts=int(entry_ts) + 60 * bars_held,
        exit_ticks=entry_ticks + side * pnl_ticks, exit_reason=reason, ambiguous_same_bar=ambiguous,
        pnl_ticks=pnl_ticks, gross_pnl_cents=gross, cost_cents=cost, net_pnl_cents=gross - cost,
        mfe_ticks=max(pnl_ticks, 0) if mfe_ticks is None else mfe_ticks,
        mae_ticks=max(-pnl_ticks, 0) if mae_ticks is None else mae_ticks,
        bars_held=bars_held, marks_cents=marks,
    )


def make_trade_series(n_days: int, outcomes_per_day: Sequence[Sequence[str | int]], start: str = "2024-03-04",
                      **kw) -> tuple[list[Trade], list[int]]:
    """SYNTHETIC trades on consecutive weekdays. ``outcomes_per_day[d]`` lists day d's outcomes
    (cycled if shorter than ``n_days``). Returns (trades, trading_days as YYYYMMDD ints)."""
    trades: list[Trade] = []
    days: list[int] = []
    day = pd.Timestamp(start)
    made = 0
    idx = 0
    while made < n_days:
        if day.weekday() < 5:
            days.append(int(day.strftime("%Y%m%d")))
            for k, oc in enumerate(outcomes_per_day[made % len(outcomes_per_day)]):
                ts = et_ts(f"{day.strftime('%Y-%m-%d')} {10 + k}:00")
                trades.append(make_trade(ts, oc, decision_idx=idx, **kw))
                idx += 100
            made += 1
        day += pd.Timedelta(days=1)
    return trades, days
