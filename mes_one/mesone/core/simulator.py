"""Bar-driven bracket simulator with explicit, conservative fill rules.

Fill rules (bar data cannot justify anything finer; see KNOWN_WEAKNESSES.md)
---------------------------------------------------------------------------
ENTRY   market order filled at the OPEN of bar ``decision_idx + 1 + entry_delay_bars``,
        plus ``entry_slippage_ticks`` against us. Before filling, the signal is re-validated:
        * the fill bar must exist and open within the expected time (else ``stale_gap``);
        * no bar during the delay may have traded through the structural stop
          (``invalidated_before_entry``) -- an adverse move that does NOT breach the stop is
          deliberately tolerated (prior Discovery 2: pullbacks are not invalidation);
        * entry must still be on the right side of the stop, risk within bounds, and a
          realistic >= min_rr target must still exist from the ACTUAL fill price.
STOP    stop-market. Triggers when the bar trades at/through the stop. If the bar OPENS
        beyond the stop the fill is the open (gap), otherwise the stop price; both minus
        ``stop_slippage_ticks``.
TARGET  resting limit. Counts as filled only when price trades THROUGH the target by
        ``target_fill_through_ticks`` (a touch does not prove a fill: queue position unknown).
        Fill price is the target price (no price improvement assumed).
SAME BAR  stop and target inside one bar: order unknowable from OHLC -> ``same_bar_policy``
        decides (default stop first) and the trade is flagged ``ambiguous_same_bar``.
TIME    after ``max_hold_bars`` or at the first ``force_flat`` bar, exit at that bar's open
        (delayed by ``exit_delay_bars``; the bracket stays live during the delay).
"""
from __future__ import annotations

from typing import Callable, Iterable, Sequence

import numpy as np

from .bracket import plan_bracket
from .instruments import Instrument
from .types import Bars, ExecConfig, Rejection, RiskGate, Signal, Trade

Sizer = Callable[[int, int], tuple[int, str]]   # (fill_ts, risk_per_contract_cents) -> (qty, reason)


def _one(ts: int, risk_per_contract_cents: int) -> tuple[int, str]:
    return 1, ""


def simulate_trade(
    bars: Bars,
    sig: Signal,
    cfg: ExecConfig,
    inst: Instrument,
    sizer: Sizer = _one,
    can_enter: np.ndarray | None = None,
    force_flat: np.ndarray | None = None,
) -> Trade | Rejection:
    n = len(bars)
    side = sig.side
    d = sig.decision_idx
    fill_idx = d + 1 + cfg.entry_delay_bars
    if d >= n:
        return Rejection(sig, "no_data", "decision index beyond data")
    if cfg.entry_delay_bars > sig.expiry_bars:
        return Rejection(sig, "expired", "delay exceeds signal expiry")
    if fill_idx >= n:
        return Rejection(sig, "no_data", "no bar available for the fill")
    bs = bars.bar_seconds
    expected_ts = int(bars.ts[d]) + bs * (1 + cfg.entry_delay_bars)
    if int(bars.ts[fill_idx]) - expected_ts > cfg.max_entry_gap_seconds:
        return Rejection(sig, "stale_gap", "data gap between decision and fill")
    if can_enter is not None and not bool(can_enter[fill_idx]):
        return Rejection(sig, "session_closed", "entries not permitted at fill bar")
    if force_flat is not None and bool(np.any(force_flat[d + 1:fill_idx + 1])):
        return Rejection(sig, "session_closed", "flat time reached before fill")

    # structural invalidation during the delay window
    for j in range(d + 1, fill_idx):
        worst = int(bars.l[j]) if side == 1 else int(bars.h[j])
        if side * (worst - sig.stop_ticks) <= 0:
            return Rejection(sig, "invalidated_before_entry", "stop level traded during delay")

    entry = int(bars.o[fill_idx]) + side * cfg.entry_slippage_ticks
    if side * (entry - sig.stop_ticks) <= 0:
        return Rejection(sig, "invalidated_before_entry", "fill price beyond stop")

    plan1, why = plan_bracket(inst, side, entry, sig.stop_ticks, cfg, 1,
                              sig.target_hint_ticks, sig.max_reward_ticks)
    if plan1 is None:
        return Rejection(sig, why)
    qty, reason = sizer(int(bars.ts[fill_idx]), plan1.net_risk_cents)
    if qty < 1:
        return Rejection(sig, "risk_refused", reason)
    plan, why = plan_bracket(inst, side, entry, sig.stop_ticks, cfg, qty,
                             sig.target_hint_ticks, sig.max_reward_ticks)
    if plan is None:
        return Rejection(sig, why)

    stop, target = plan.stop_ticks, plan.target_ticks
    tv = inst.tick_value_cents
    cost = cfg.round_trip_cost_cents * qty
    thr = cfg.target_fill_through_ticks
    mfe = 0
    mae = 0
    marks: list[int] = []
    pending_exit: int | None = None
    pending_reason = ""
    exit_idx = -1
    exit_px = 0
    exit_reason = ""
    ambiguous = False

    j = fill_idx
    while j < n:
        o, h, l, c = int(bars.o[j]), int(bars.h[j]), int(bars.l[j]), int(bars.c[j])
        # schedule discretionary exits (evaluated at the open of bar j, never on the fill bar)
        if pending_exit is None and j > fill_idx:
            if force_flat is not None and bool(force_flat[j]):
                pending_exit, pending_reason = j + cfg.exit_delay_bars, "session_flat"
            elif j - fill_idx >= cfg.max_hold_bars:
                pending_exit, pending_reason = j + cfg.exit_delay_bars, "time"
        if pending_exit is not None and j >= pending_exit:
            exit_idx, exit_px, exit_reason = j, o - side * cfg.exit_slippage_ticks, pending_reason
            break
        # gap through the stop at the open (not possible on the fill bar: we entered at its open)
        if j > fill_idx and side * (o - stop) <= 0:
            exit_idx, exit_px, exit_reason = j, o - side * cfg.stop_slippage_ticks, "stop_gap"
            mae = max(mae, side * (entry - o))
            break
        adverse = l if side == 1 else h
        favour = h if side == 1 else l
        stop_hit = side * (adverse - stop) <= 0
        tgt_hit = side * (favour - target) >= thr
        if stop_hit and tgt_hit:
            ambiguous = True
            if cfg.same_bar_policy == "target_first":
                stop_hit = False
            else:
                tgt_hit = False
        if stop_hit:
            exit_idx, exit_px, exit_reason = j, stop - side * cfg.stop_slippage_ticks, "stop"
            mae = max(mae, plan.risk_ticks)
            break
        if tgt_hit:
            exit_idx, exit_px, exit_reason = j, target, "target"
            mfe = max(mfe, plan.reward_ticks)
            mae = max(mae, side * (entry - adverse)) if not ambiguous else mae
            break
        mfe = max(mfe, side * (favour - entry))
        mae = max(mae, side * (entry - adverse))
        marks.append(side * (c - entry) * tv * qty - cost)
        j += 1
    else:
        # ran out of data while in the position: close at the last available close, flagged
        exit_idx, exit_px, exit_reason = n - 1, int(bars.c[n - 1]), "data_end"
        if marks:
            marks.pop()

    pnl_ticks = side * (exit_px - entry)
    # excursions can never be smaller than what was actually realised (audit finding F-01)
    mfe = max(mfe, pnl_ticks)
    mae = max(mae, -pnl_ticks)
    gross = pnl_ticks * tv * qty
    return Trade(
        signal=sig, plan=plan, fill_idx=fill_idx, exit_idx=exit_idx,
        entry_ts=int(bars.ts[fill_idx]), exit_ts=int(bars.ts[exit_idx]),
        exit_ticks=exit_px, exit_reason=exit_reason, ambiguous_same_bar=ambiguous,
        pnl_ticks=pnl_ticks, gross_pnl_cents=gross, cost_cents=cost, net_pnl_cents=gross - cost,
        mfe_ticks=mfe, mae_ticks=mae, bars_held=exit_idx - fill_idx,
        marks_cents=np.asarray(marks, dtype=np.int64),
    )


class BacktestResult:
    def __init__(self, trades: list[Trade], rejections: list[Rejection], cfg: ExecConfig,
                 start_equity_cents: int) -> None:
        self.trades = trades
        self.rejections = rejections
        self.cfg = cfg
        self.start_equity_cents = start_equity_cents

    @property
    def net_cents(self) -> int:
        return sum(t.net_pnl_cents for t in self.trades)


def run_backtest(
    bars: Bars,
    signals: Iterable[Signal],
    cfg: ExecConfig,
    inst: Instrument,
    risk: RiskGate | None = None,
    can_enter: np.ndarray | None = None,
    force_flat: np.ndarray | None = None,
    start_equity_cents: int = 1_000_000,
) -> BacktestResult:
    """Chronological single-position backtest. Signals arriving while a position is open
    (or at/before the previous exit bar) are recorded as ``position_open`` rejections --
    they are never silently dropped. If two signals share a decision bar and disagree on
    direction, both are rejected (``conflicting_signals``): the engine never picks at random."""
    ordered: Sequence[Signal] = sorted(signals, key=lambda s: (s.decision_idx, s.strategy, -s.side))
    trades: list[Trade] = []
    rejections: list[Rejection] = []
    busy_until = -1          # index of the last exit bar
    sizer: Sizer = risk.size if risk is not None else _one
    i = 0
    while i < len(ordered):
        k = i
        while k + 1 < len(ordered) and ordered[k + 1].decision_idx == ordered[i].decision_idx:
            k += 1
        group = ordered[i:k + 1]
        i = k + 1
        if len({s.side for s in group}) > 1:
            rejections.extend(Rejection(s, "conflicting_signals") for s in group)
            continue
        if group[0].decision_idx + 1 + cfg.entry_delay_bars <= busy_until:
            rejections.extend(Rejection(s, "position_open") for s in group)
            continue
        # Same-bar, same-side signals: take the first that is actually tradable; an invalid
        # earlier one must not mask a valid later one (audit finding F-05).
        taken = False
        for sig in group:
            if taken:
                rejections.append(Rejection(sig, "duplicate_signal"))
                continue
            out = simulate_trade(bars, sig, cfg, inst, sizer, can_enter, force_flat)
            if isinstance(out, Rejection):
                rejections.append(out)
                continue
            taken = True
            trades.append(out)
            busy_until = out.exit_idx
            if risk is not None:
                risk.on_close(out.exit_ts, out.net_pnl_cents)
    return BacktestResult(trades, rejections, cfg, start_equity_cents)
