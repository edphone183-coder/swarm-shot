"""Shared data contracts. Every module in the project builds against these.

Conventions (binding for the whole code base)
---------------------------------------------
* ``Bars.ts[i]`` is the UTC epoch-second at which bar ``i`` OPENS. The bar covers
  ``[ts[i], ts[i] + bar_seconds)``. Its OHLCV is *available* at ``ts[i] + bar_seconds``.
* Prices are integer ticks (see ``Instrument``). Money is integer cents.
* A ``Signal`` with ``decision_idx = i`` may use bars ``0..i`` only (bar ``i``
  completed). The earliest legitimate fill is the OPEN of bar ``i + 1``.
* ``side`` is ``+1`` (long) or ``-1`` (short). Nothing else is valid.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np


@dataclass
class Bars:
    symbol: str
    ts: np.ndarray            # int64, UTC epoch seconds of bar open, strictly increasing
    o: np.ndarray             # int64 ticks
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    v: np.ndarray             # int64 contracts
    bar_seconds: int = 60
    source: str = "unknown"
    synthetic: bool = False

    def __post_init__(self) -> None:
        n = len(self.ts)
        for name in ("o", "h", "l", "c", "v"):
            if len(getattr(self, name)) != n:
                raise ValueError(f"Bars.{name} length mismatch")
        self.ts = np.asarray(self.ts, dtype=np.int64)
        for name in ("o", "h", "l", "c", "v"):
            setattr(self, name, np.asarray(getattr(self, name), dtype=np.int64))
        if n > 1 and not np.all(np.diff(self.ts) > 0):
            raise ValueError("Bars.ts must be strictly increasing (duplicates or disorder found)")
        if n and (np.any(self.h < np.maximum(self.o, self.c)) or np.any(self.l > np.minimum(self.o, self.c))):
            raise ValueError("Bars OHLC inconsistent (high < max(o,c) or low > min(o,c))")

    def __len__(self) -> int:
        return len(self.ts)

    def slice(self, start: int, stop: int) -> "Bars":
        s = np.s_[start:stop]
        return Bars(self.symbol, self.ts[s], self.o[s], self.h[s], self.l[s], self.c[s], self.v[s],
                    self.bar_seconds, self.source, self.synthetic)


@dataclass(frozen=True)
class Signal:
    decision_idx: int                 # last completed bar the decision used
    side: int                         # +1 long / -1 short
    strategy: str
    stop_ticks: int                   # structural invalidation price (absolute, ticks)
    level_ticks: int | None = None    # the structural level the idea is built on
    target_hint_ticks: int | None = None   # optional structural target (absolute, ticks)
    max_reward_ticks: int | None = None    # achievability cap: reject if 3R needs more than this
    expiry_bars: int = 3              # stale if not filled within this many bars after decision
    features: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.side not in (1, -1):
            raise ValueError("Signal.side must be +1 or -1")
        if self.decision_idx < 0:
            raise ValueError("Signal.decision_idx must be >= 0")


@dataclass(frozen=True)
class ExecConfig:
    """Execution and bracket assumptions. One frozen object = one comparable scenario."""
    entry_delay_bars: int = 0            # extra bars waited after the first legitimate fill bar
    exit_delay_bars: int = 0             # applies to discretionary exits (time / session flat) only
    round_trip_cost_cents: int = 700     # all-in per contract: commission + fees + assumed spread/slippage
    entry_slippage_ticks: int = 0        # additional adverse ticks on market entry (stress)
    stop_slippage_ticks: int = 0         # additional adverse ticks on stop-market fills (stress)
    exit_slippage_ticks: int = 0         # additional adverse ticks on market time-exits (stress)
    target_fill_through_ticks: int = 1   # limit target fills only if price trades THROUGH by this many ticks
    same_bar_policy: str = "stop_first"  # "stop_first" (conservative) | "target_first" (optimistic bound)
    min_rr: float = 3.0                  # minimum planned NET reward / NET risk
    min_risk_ticks: int = 6
    max_risk_ticks: int = 80
    max_hold_bars: int = 240
    max_entry_gap_seconds: int = 30      # tolerated data gap beyond the intended delay before the signal is stale

    def __post_init__(self) -> None:
        if self.same_bar_policy not in ("stop_first", "target_first"):
            raise ValueError("same_bar_policy must be 'stop_first' or 'target_first'")
        for name in ("entry_delay_bars", "exit_delay_bars", "round_trip_cost_cents", "entry_slippage_ticks",
                     "stop_slippage_ticks", "exit_slippage_ticks", "target_fill_through_ticks"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be >= 0")
        if not (self.min_rr > 0):
            raise ValueError("min_rr must be > 0")


@dataclass(frozen=True)
class BracketPlan:
    side: int
    entry_ticks: int
    stop_ticks: int
    target_ticks: int
    risk_ticks: int
    reward_ticks: int
    qty: int
    gross_risk_cents: int
    gross_reward_cents: int
    net_risk_cents: int         # gross risk + costs + expected stop slippage
    net_reward_cents: int       # gross reward - costs
    planned_rr: float           # net_reward / net_risk


@dataclass(frozen=True)
class Rejection:
    signal: Signal
    reason: str                 # machine-readable code, e.g. "stale_gap", "rr_unreachable"
    detail: str = ""


@dataclass(frozen=True)
class Trade:
    signal: Signal
    plan: BracketPlan
    fill_idx: int
    exit_idx: int
    entry_ts: int               # UTC epoch seconds of the fill (bar open)
    exit_ts: int
    exit_ticks: int
    exit_reason: str            # target | stop | stop_gap | time | session_flat | data_end
    ambiguous_same_bar: bool    # stop and target both inside one bar; outcome decided by same_bar_policy
    pnl_ticks: int              # per contract, before costs
    gross_pnl_cents: int
    cost_cents: int
    net_pnl_cents: int
    mfe_ticks: int              # max favourable excursion while open (conservative on the exit bar)
    mae_ticks: int              # max adverse excursion while open
    bars_held: int
    marks_cents: np.ndarray = field(repr=False, compare=False, default_factory=lambda: np.zeros(0, np.int64))
    # marks_cents[k] = unrealised net P&L (after full round-trip cost) at the CLOSE of bar fill_idx + k,
    # for bars strictly before the exit bar. Used for minute-marked drawdown.

    @property
    def win(self) -> bool:
        return self.net_pnl_cents > 0

    @property
    def realised_r(self) -> float:
        return self.net_pnl_cents / self.plan.net_risk_cents


class RiskGate(Protocol):
    """Independent risk authority. The simulator must obey it and cannot override it."""

    def size(self, ts: int, risk_per_contract_cents: int) -> tuple[int, str]:
        """Return (quantity, reason). quantity 0 means the trade is refused."""
        ...

    def on_close(self, ts: int, net_pnl_cents: int) -> None:
        ...
