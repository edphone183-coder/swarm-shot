"""Whole-contract account sizing with hard limits, a historical replay and a vectorised Monte Carlo (cycle 021)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

MARGIN = {"MES": 2_500.0, "MNQ": 3_500.0}       # placeholders, deliberately conservative; check CME/broker before any use
MAX_MARGIN_USE = 0.5
OUT_OF_BUSINESS = MARGIN["MES"] / MAX_MARGIN_USE   # below this not even one MES contract can be opened: the account can no longer trade


@dataclass(frozen=True)
class Trade:
    market: str
    r: float            # net result in units of the planned risk (after the official $7)
    year: int
    month: int          # yyyymm of exit


def contracts(equity: float, budget: float, risk_per_contract: float, market: str) -> int:
    """Whole contracts within the risk budget and the margin cap. 0 means: reject the trade."""
    if equity <= 0 or risk_per_contract <= 0:
        return 0
    by_risk = int(np.floor(budget * equity / risk_per_contract + 1e-9))
    by_margin = int(np.floor(equity * MAX_MARGIN_USE / MARGIN[market] + 1e-9))
    return max(0, min(by_risk, by_margin))


def replay(trades: list[Trade], start: float, budget: float, risk_today: dict[str, float],
           extra_cost: float = 0.0) -> dict:
    eq, peak, max_dd = start, start, 0.0
    taken = rejected = 0
    curve = []
    out = False
    for t in trades:
        if eq < OUT_OF_BUSINESS:
            out = True; break
        q = contracts(eq, budget, risk_today[t.market], t.market)
        if q == 0:
            rejected += 1; continue
        taken += 1
        eq += q * (t.r * risk_today[t.market] - extra_cost)
        peak = max(peak, eq); max_dd = max(max_dd, (peak - eq) / peak)
        curve.append(eq)
    return {"start": start, "end": round(eq, 2), "taken": taken, "rejected": rejected, "max_dd_pct": round(100 * max_dd, 1),
            "out_of_business": out or eq < OUT_OF_BUSINESS}


def block_bootstrap(n_paths: int, n_trades: int, pool_len: int, block: int, rng: np.random.Generator) -> np.ndarray:
    """Indices into a chronological pool, drawn in runs of `block` consecutive trades (wrapping)."""
    n_blocks = -(-n_trades // block)
    starts = rng.integers(0, pool_len, size=(n_paths, n_blocks))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % pool_len
    return idx.reshape(n_paths, -1)[:, :n_trades]


def monte_carlo(r: np.ndarray, mkt: np.ndarray, risk_today: dict[str, float], budget: float, n_trades: int,
                n_paths: int = 1_000_000, start: float = 10_000.0, block: int = 5, seed: int = 2026,
                extra_cost: float = 0.0, chunk: int = 250_000, last_month_trades: int | None = None) -> dict:
    """Paths of `n_trades` resampled trades. Whole contracts, rejection, margin cap, out-of-business stop."""
    rng = np.random.default_rng(seed)
    markets = sorted(set(mkt.tolist()))
    risk = np.array([risk_today[m] for m in markets]); marg = np.array([MARGIN[m] for m in markets])
    code = np.searchsorted(markets, mkt)
    ends, dds, outs, rej, tot, last_profit = [], [], [], 0, 0, []
    lm = last_month_trades or max(1, round(n_trades / 12))
    done = 0
    while done < n_paths:
        n = min(chunk, n_paths - done); done += n
        idx = block_bootstrap(n, n_trades, len(r), block, rng)
        R, C = r[idx], code[idx]
        eq = np.full(n, start); peak = eq.copy(); mdd = np.zeros(n); dead = np.zeros(n, bool)
        eq_before_last = eq.copy()
        for k in range(n_trades):
            if k == n_trades - lm:
                eq_before_last = eq.copy()
            rk, mk = risk[C[:, k]], marg[C[:, k]]
            q = np.minimum(np.floor(budget * eq / rk + 1e-9), np.floor(eq * MAX_MARGIN_USE / mk + 1e-9))
            q = np.where(dead, 0, np.maximum(q, 0))
            rej += int(((q == 0) & ~dead).sum()); tot += int((~dead).sum())
            eq = eq + q * (R[:, k] * rk - extra_cost)
            peak = np.maximum(peak, eq); mdd = np.maximum(mdd, (peak - eq) / peak)
            dead |= eq < OUT_OF_BUSINESS
        ends.append(eq); dds.append(mdd); outs.append(dead); last_profit.append(eq - eq_before_last)
    E, D, O, L = np.concatenate(ends), np.concatenate(dds), np.concatenate(outs), np.concatenate(last_profit)
    pct = lambda q: round(float(np.percentile(E, q)), 0)
    return {"paths": int(len(E)), "trades_per_path": n_trades,
            "ending_balance": {"p1": pct(1), "p5": pct(5), "p25": pct(25), "median": pct(50), "mean": round(float(E.mean()), 0),
                               "p75": pct(75), "p95": pct(95), "p99": pct(99)},
            "p_lose_money": round(float((E < start).mean()), 4), "p_out_of_business": round(float(O.mean()), 4),
            "p_dd": {f"{x}%": round(float((D >= x / 100).mean()), 4) for x in (10, 20, 30, 50)},
            "p_reach": {f"${x:,}": round(float((E >= x).mean()), 4) for x in (20_000, 50_000, 100_000)},
            "p_last_month_profit_30k": round(float((L >= 30_000).mean()), 6),
            "share_of_trades_rejected": round(rej / max(tot, 1), 4)}
