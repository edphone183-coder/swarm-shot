"""Research reward for evaluating decisions after the fact (SIMULATION ONLY).

reward = realised R - penalties. Every coefficient below is an UNVALIDATED RESEARCH HYPOTHESIS:
none has been fitted or tested, and changing them changes what any learner optimises.

Guards against reward hacking
-----------------------------
* "No trade" is worth exactly 0.0 -- never positive, so abstaining cannot be farmed.
* There are no bonus terms: every penalty is >= 0 and negative penalty inputs are rejected, so
  the reward can never exceed the realised R.
* A trade that violated a risk rule can never score above ``-risk_violation``, however
  profitable it happened to be.
* Invalid risk (zero / negative / non-finite) raises instead of producing a huge fake R.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, fields
from typing import Any

__all__ = ["RewardConfig", "calculate_reward", "reward_breakdown"]


@dataclass(frozen=True)
class RewardConfig:
    """Penalty coefficients, in R units. UNVALIDATED research hypotheses, not calibrated values."""

    drawdown: float = 0.10            # per R of account drawdown the trade deepened
    calibration: float = 0.50         # per unit of calibration error (|frozen probability - outcome|^2, in [0, 1])
    exposure: float = 0.02            # for holding the full allowed time (scaled by fraction of max hold)
    execution_cost: float = 1.00      # per R of AVOIDABLE execution cost (e.g. slippage beyond the plan)
    risk_violation: float = 5.00      # flat penalty when any risk rule was violated

    def __post_init__(self) -> None:
        for f in fields(self):
            v = getattr(self, f.name)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
                raise ValueError(f"RewardConfig.{f.name} must be a finite number >= 0, got {v!r}")


def _nonneg(name: str, v: Any, upper: float | None = None) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
        raise ValueError(f"{name} must be a finite number >= 0, got {v!r}")
    if upper is not None and v > upper:
        raise ValueError(f"{name} must be <= {upper}, got {v!r}")
    return float(v)


def reward_breakdown(*, traded: bool, net_pnl_cents: int | None = None, net_risk_cents: int | None = None,
                     drawdown_r: float = 0.0, calibration_error: float = 0.0, exposure_fraction: float = 0.0,
                     avoidable_cost_r: float = 0.0, risk_violation: bool = False,
                     config: RewardConfig | None = None) -> dict[str, float]:
    """Itemised reward. See ``calculate_reward`` for the arguments."""
    cfg = config or RewardConfig()
    if not isinstance(traded, bool):
        raise ValueError("traded must be a bool")
    if not traded:
        return {"realised_r": 0.0, "drawdown_penalty": 0.0, "calibration_penalty": 0.0, "exposure_penalty": 0.0,
                "execution_cost_penalty": 0.0, "risk_violation_penalty": 0.0, "reward": 0.0}
    for name, v in (("net_pnl_cents", net_pnl_cents), ("net_risk_cents", net_risk_cents)):
        if isinstance(v, bool) or not isinstance(v, int):
            raise ValueError(f"{name} must be integer cents for a taken trade, got {v!r}")
    if net_risk_cents <= 0:                                     # type: ignore[operator]
        raise ValueError(f"invalid risk: net_risk_cents must be > 0, got {net_risk_cents!r}")
    if not isinstance(risk_violation, bool):
        raise ValueError("risk_violation must be a bool")
    realised_r = net_pnl_cents / net_risk_cents                 # type: ignore[operator]
    parts = {
        "realised_r": realised_r,
        "drawdown_penalty": cfg.drawdown * _nonneg("drawdown_r", drawdown_r),
        "calibration_penalty": cfg.calibration * _nonneg("calibration_error", calibration_error, 1.0),
        "exposure_penalty": cfg.exposure * _nonneg("exposure_fraction", exposure_fraction, 1.0),
        "execution_cost_penalty": cfg.execution_cost * _nonneg("avoidable_cost_r", avoidable_cost_r),
        "risk_violation_penalty": cfg.risk_violation if risk_violation else 0.0,
    }
    base = min(realised_r, 0.0) if risk_violation else realised_r   # a rule-breaking win earns nothing
    parts["reward"] = base - sum(v for k, v in parts.items() if k.endswith("_penalty"))
    return parts


def calculate_reward(*, traded: bool, net_pnl_cents: int | None = None, net_risk_cents: int | None = None,
                     drawdown_r: float = 0.0, calibration_error: float = 0.0, exposure_fraction: float = 0.0,
                     avoidable_cost_r: float = 0.0, risk_violation: bool = False,
                     config: RewardConfig | None = None) -> float:
    """Realised R minus penalties, for one decision.

    traded             False for "no trade": the reward is exactly 0.0 whatever else is passed.
    net_pnl_cents      realised net P&L of the trade (integer cents, after costs).
    net_risk_cents     planned net risk (``BracketPlan.net_risk_cents``); must be > 0.
    drawdown_r         how much (in R, >= 0) this trade deepened the account drawdown.
    calibration_error  squared error of the frozen probability vs the outcome, in [0, 1].
    exposure_fraction  bars held / maximum allowed hold, in [0, 1].
    avoidable_cost_r   execution cost beyond the planned assumptions, in R (>= 0).
    risk_violation     True if any risk rule was broken to take or manage this trade.
    """
    return reward_breakdown(traded=traded, net_pnl_cents=net_pnl_cents, net_risk_cents=net_risk_cents,
                            drawdown_r=drawdown_r, calibration_error=calibration_error,
                            exposure_fraction=exposure_fraction, avoidable_cost_r=avoidable_cost_r,
                            risk_violation=risk_violation, config=config)["reward"]
