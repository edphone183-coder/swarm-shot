"""The $10,000 -> $500,000 challenge, run on the Monte Carlo account engine.

Everything returned is ``category == "monte_carlo"``: a re-arrangement of the SAME historical
trades under account rules. It can show what the supplied trades would imply for an account;
it cannot add evidence that the trades' edge is real.
"""
from __future__ import annotations

import math
from typing import Any, Iterable, Sequence

import numpy as np

from .montecarlo import CATEGORY, DISCLAIMER, _as_day_arrays, describe_days, run_account_paths

START_CENTS = 1_000_000
TARGET_CENTS = 50_000_000

__all__ = ["challenge_10k_to_500k", "growth_requirements"]


def growth_requirements(start_usd: float = 10_000.0, target_usd: float = 500_000.0,
                        n_trades: int = 120_000) -> dict[str, Any]:
    """Pure arithmetic: the constant per-trade geometric return that turns ``start`` into ``target``
    in ``n_trades`` trades, ``g = (target / start) ** (1 / n_trades) - 1``. No market assumption."""
    if not (start_usd > 0 and target_usd > start_usd and n_trades >= 1):
        raise ValueError("need 0 < start < target and n_trades >= 1")
    mult = target_usd / start_usd
    lg = math.log(mult) / n_trades
    return {
        "start_usd": start_usd, "target_usd": target_usd, "n_trades": int(n_trades), "multiple": mult,
        "per_trade_geometric_return": math.expm1(lg),
        "per_trade_geometric_return_pct": 100.0 * math.expm1(lg),
        "log_growth_per_trade": lg,
        "doublings_needed": math.log2(mult),
        "trades_per_doubling": math.log(2.0) / lg,
        "formula": "(target / start) ** (1 / n_trades) - 1",
        "note": ("a constant compounding rate; real accounts trade whole contracts, so the realised path "
                 "is lumpier and needs a somewhat larger average edge"),
    }


def challenge_10k_to_500k(
    day_trades: Sequence[Any],
    n_paths: int,
    horizon_trades: int = 120_000,
    *,
    risk_fraction: float = 0.01,
    max_contracts: int = 100,
    margin_per_contract_cents: int = 200_000,
    daily_loss_limit_fraction: float | None = None,
    drawdown_breach_fraction: float | None = 0.25,
    mean_block_days: float = 5.0,
    seed: int = 0,
    chunk_size: int = 10_000,
    max_days: int | None = None,
    max_seconds: float | None = None,
    n_offsets: int = 5,
    checkpoint_path: str | None = None,
    trading_days: Iterable[int] | None = None,
) -> dict[str, Any]:
    """Bootstrap the account from $10,000 towards $500,000 within ``horizon_trades`` executed trades.

    ``base``: stationary-bootstrap paths (stop at target, ruin, ``horizon_trades`` or ``max_days``;
    default ``max_days`` = 1.25 x the days needed at the historical trade frequency + one history).
    ``contiguous_offsets``: ``n_offsets`` deterministic replays of the real history in its true
    order from different start days, no resampling and no wrap-around (they end with the data).
    Cost / edge-decay / risk-fraction sensitivity grids are NOT implemented in this version.
    """
    days = _as_day_arrays(day_trades, trading_days)
    info = describe_days(days)
    d_hist, n_hist = info["unique_historical_days"], info["unique_historical_trades"]
    warnings: list[str] = []
    if n_hist == 0:
        warnings.append("no historical trades supplied: nothing to simulate")
    if n_hist < 1000:
        warnings.append(f"only {n_hist} unique historical trades: every path re-arranges these same trades")
    if max_days is None:
        tpd = info["trades_per_day"] or 0.0
        max_days = d_hist + (int(math.ceil(1.25 * horizon_trades / tpd)) if tpd > 0 else 0)
    common = dict(start_equity_cents=START_CENTS, risk_fraction=risk_fraction, max_contracts=max_contracts,
                  margin_per_contract_cents=margin_per_contract_cents,
                  daily_loss_limit_fraction=daily_loss_limit_fraction,
                  drawdown_breach_fraction=drawdown_breach_fraction)
    base = run_account_paths(days, n_paths, target_equity_cents=TARGET_CENTS, horizon_trades=horizon_trades,
                             horizon_days=max_days, mean_block_days=mean_block_days, seed=seed,
                             chunk_size=chunk_size, max_seconds=max_seconds, checkpoint_path=checkpoint_path,
                             label="challenge_10k_to_500k/base", **common)
    if base["run"]["stopped_early"]:
        warnings.append(f"time budget reached: {base['bootstrap_paths']} of {n_paths} paths completed")
    offsets = sorted(set(np.linspace(0, d_hist, max(1, n_offsets), endpoint=False).astype(int).tolist()))
    rep = run_account_paths(days, len(offsets), target_equity_cents=TARGET_CENTS, horizon_trades=horizon_trades,
                            horizon_days=d_hist, mean_block_days=None, start_day_offsets=offsets, wrap=False,
                            seed=seed, return_paths=True, label="challenge_10k_to_500k/contiguous", **common)
    p = rep["paths"]
    replays = [{"start_day_index": int(o), "days_replayed": p["days"][i], "trades": p["trades"][i],
                "skipped": p["skipped"][i], "ending_equity_usd": p["ending_equity"][i] / 100.0,
                "max_drawdown_usd": p["max_dd_cents"][i] / 100.0, "outcome": p["outcome_name"][i]}
               for i, o in enumerate(offsets)]
    tpd = info["trades_per_day"]
    return {
        "category": CATEGORY,
        "disclaimer": DISCLAIMER,
        "label": "challenge_10k_to_500k",
        "growth_requirements": growth_requirements(START_CENTS / 100, TARGET_CENTS / 100, horizon_trades),
        "historical_input": info,
        "unique_historical_days": d_hist,
        "unique_historical_trades": n_hist,
        "bootstrap_paths": base["bootstrap_paths"],
        "simulated_trade_events": base["simulated_trade_events"],
        "horizon_trades": int(horizon_trades),
        "max_days_per_path": int(max_days),
        "sessions_needed_for_horizon_at_historical_frequency": (horizon_trades / tpd) if tpd else None,
        "years_needed_at_252_sessions": (horizon_trades / tpd / 252.0) if tpd else None,
        "base": base,
        "contiguous_offsets": {"kind": "deterministic historical replay (no resampling, no wrap-around)",
                               "replays": replays},
        "sensitivity": None,
        "sensitivity_note": "not implemented in this version (cost, edge-decay and risk-fraction grids)",
        "warnings": warnings,
    }
