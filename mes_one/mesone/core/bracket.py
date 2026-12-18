"""Bracket planning with the 3:1 net reward-to-risk rule, in exact integer arithmetic.

net_risk   = risk_ticks * tick_value * qty + round_trip_cost * qty + stop_slippage reserve
net_reward = reward_ticks * tick_value * qty - round_trip_cost * qty
accept iff net_reward / net_risk >= min_rr

The target is never stretched beyond ``max_reward_ticks`` (the signal's achievability cap):
if 3R needs more room than the market plausibly offers, the trade is rejected rather
than given a fictional target.
"""
from __future__ import annotations

from .instruments import Instrument, validate_qty
from .types import BracketPlan, ExecConfig


def min_reward_ticks(inst: Instrument, risk_ticks: int, cfg: ExecConfig) -> int:
    """Smallest whole-tick reward distance that satisfies the net RR rule (per contract)."""
    tv = inst.tick_value_cents
    cost = cfg.round_trip_cost_cents
    net_risk = (risk_ticks + cfg.stop_slippage_ticks) * tv + cost
    # need reward*tv - cost >= min_rr * net_risk  -> reward >= (min_rr*net_risk + cost) / tv
    need = cfg.min_rr * net_risk + cost
    r = int(need // tv)
    while r * tv - cost < cfg.min_rr * net_risk:   # ceil without float error at the boundary
        r += 1
    return r


def plan_bracket(
    inst: Instrument,
    side: int,
    entry_ticks: int,
    stop_ticks: int,
    cfg: ExecConfig,
    qty: int = 1,
    target_hint_ticks: int | None = None,
    max_reward_ticks: int | None = None,
) -> tuple[BracketPlan | None, str]:
    """Return (plan, "") or (None, rejection_code)."""
    if side not in (1, -1):
        return None, "invalid_side"
    try:
        qty = validate_qty(qty)
    except ValueError:
        return None, "invalid_quantity"
    risk = side * (entry_ticks - stop_ticks)
    if risk <= 0:
        return None, "stop_not_protective"
    if risk < cfg.min_risk_ticks:
        return None, "risk_too_small"
    if risk > cfg.max_risk_ticks:
        return None, "risk_too_large"

    reward = min_reward_ticks(inst, risk, cfg)
    if target_hint_ticks is not None:
        hinted = side * (target_hint_ticks - entry_ticks)
        if hinted > reward:
            reward = hinted          # a structural target beyond the 3R minimum is allowed
    if max_reward_ticks is not None and reward > max_reward_ticks:
        return None, "rr_unreachable"

    tv = inst.tick_value_cents
    cost = cfg.round_trip_cost_cents * qty
    gross_risk = risk * tv * qty
    gross_reward = reward * tv * qty
    net_risk = gross_risk + cost + cfg.stop_slippage_ticks * tv * qty
    net_reward = gross_reward - cost
    if net_risk <= 0 or net_reward <= 0:
        return None, "non_positive_net"
    rr = net_reward / net_risk
    if rr < cfg.min_rr:
        return None, "rr_below_minimum"
    return BracketPlan(side, entry_ticks, stop_ticks, entry_ticks + side * reward, risk, reward, qty,
                       gross_risk, gross_reward, net_risk, net_reward, rr), ""
