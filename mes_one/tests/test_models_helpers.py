"""Shared SYNTHETIC fixtures for the models tests (not market data, not evidence about markets).

Candidate trades are produced by the real simulator on synthetic martingale bars from
deterministic hand-made signals. Features are then attached to ``Signal.features``:
pure-noise features for null tests, and -- for planted-signal tests -- a feature drawn from a
class-conditional Gaussian (x | win ~ N(+delta, 1), x | loss ~ N(-delta, 1)), which makes the
true P(win | x) exactly logistic in x with coefficient 2*delta.
"""
from __future__ import annotations

from dataclasses import replace
from functools import lru_cache

import numpy as np

from mesone.core.instruments import get_instrument
from mesone.core.simulator import simulate_trade
from mesone.core.synthetic import make_bars
from mesone.core.timeutil import et_minute_of_day
from mesone.core.types import ExecConfig, Signal, Trade

MES = get_instrument("MES")
NOISE = [f"noise_{j}" for j in range(6)]


@lru_cache(maxsize=4)
def base_trades(days: int = 60, seed: int = 7, cost_cents: int = 0, step: int = 9) -> tuple[Trade, ...]:
    """SYNTHETIC shadow trades (features empty). Sides come from a deterministic momentum rule
    (never random); two alternating strategy names; flat by 15:55 ET; no entries after 15:00."""
    bars = make_bars(days=days, seed=seed, rth_only=True)
    mod = et_minute_of_day(bars.ts)
    can_enter = (mod >= 570) & (mod < 900)
    force_flat = mod >= 955
    cfg = ExecConfig(round_trip_cost_cents=cost_cents, target_fill_through_ticks=0 if cost_cents == 0 else 1,
                     max_hold_bars=120)
    out: list[Trade] = []
    k = 0
    for d in range(30, len(bars) - 2, step):
        if not can_enter[d + 1] or mod[d] < 580:
            continue
        mom = int(bars.c[d]) - int(bars.c[d - 10])
        trend = k % 2 == 0
        side = (1 if mom >= 0 else -1) * (1 if trend else -1)
        k += 1
        dist = (12, 16, 20)[k % 3]                     # varied stop distance -> plan_risk_ticks varies
        sig = Signal(d, side, "trend" if trend else "fade", int(bars.c[d]) - side * dist)
        res = simulate_trade(bars, sig, cfg, MES, can_enter=can_enter, force_flat=force_flat)
        if isinstance(res, Trade):
            out.append(res)
    return tuple(out)


def with_features(trades, feature_seed: int = 0, delta: float = 0.0, n_noise: int = 6,
                  extra: dict | None = None) -> list[Trade]:
    """Attach SYNTHETIC features. ``delta > 0`` plants a genuine signal in ``planted``."""
    rng = np.random.default_rng(feature_seed)
    n = len(trades)
    noise = rng.standard_normal((n, n_noise))
    planted = rng.standard_normal(n)
    out = []
    for i, t in enumerate(trades):
        f = {f"noise_{j}": float(noise[i, j]) for j in range(n_noise)}
        if delta > 0:
            f["planted"] = float(planted[i] + (delta if t.net_pnl_cents > 0 else -delta))
        if extra:
            f.update(extra)
        out.append(replace(t, signal=replace(t.signal, features=f)))
    return out


@lru_cache(maxsize=16)
def dataset(feature_seed: int = 0, delta: float = 0.0, cost_cents: int = 0):
    """Cached SYNTHETIC ``Dataset`` (treat as read-only: copy before modifying)."""
    from mesone.models import build_dataset
    return build_dataset(with_features(base_trades(cost_cents=cost_cents), feature_seed, delta))
