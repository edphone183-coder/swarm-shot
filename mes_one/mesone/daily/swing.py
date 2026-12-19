"""The cycle 006 swing rule on daily bars, and three registered variants (research/PREREGISTRATION_cycle_009.md).

Decision at the close of day i using days up to i only. Entry at the open of day i+1. Stop at
`STOP_RANGES` x the usual daily range below the decision close; target set for 3:1 AFTER costs from the
actual fill. From the entry day on, each day: a gap through the stop or target fills at the open for the
stop and at the target price for the target (never better); if a day's range touches both, the stop is
assumed first; a trend exit sells at the close of the first day that closes below the trend average.
One position at a time, whole contracts, $7 per round trip.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from mesone.daily.data import DailyBars

TREND_LOOKBACK, TREND_MIN = 200, 100
RANGE_LOOKBACK = 20
STOP_RANGES = 1.0
PULLBACK_AVG = 10
CALM_LOOKBACK = 250
COST_USD = 7.0
MIN_RR = 3.0
VARIANTS = ("A_baseline", "B_pullback", "C_calm", "D_pullback_calm")
# Paper-only version added in cycle 017: C_calm entries with a wide stop (2x ATR(14)), still 3:1 after costs.
PAPER_VARIANTS = VARIANTS + ("C_calm_wide",)
WIDE_ATR_MULT, ATR_LOOKBACK = 2.0, 14


def features(b: DailyBars) -> pd.DataFrame:
    c = pd.Series(b.c)
    rng = pd.Series(b.h - b.l)
    f = pd.DataFrame({"close": c})
    f["trend_avg"] = c.rolling(TREND_LOOKBACK, min_periods=TREND_MIN).mean()
    f["usual_range"] = rng.rolling(RANGE_LOOKBACK, min_periods=RANGE_LOOKBACK).median()
    f["rel_range"] = f["usual_range"] / c
    f["rel_range_typical"] = f["rel_range"].rolling(CALM_LOOKBACK, min_periods=CALM_LOOKBACK // 2).median()
    f["short_avg"] = c.rolling(PULLBACK_AVG, min_periods=PULLBACK_AVG).mean()
    f["up"] = c > f["trend_avg"]
    hi, lo = pd.Series(b.h), pd.Series(b.l)
    tr = pd.concat([hi - lo, (hi - c.shift()).abs(), (lo - c.shift()).abs()], axis=1).max(axis=1)
    f["atr14"] = tr.ewm(alpha=1 / ATR_LOOKBACK, adjust=False, min_periods=ATR_LOOKBACK).mean()
    return f


def stop_distance(f: pd.DataFrame, i: int, variant: str) -> float:
    """Points from the decision close to the stop."""
    if variant == "C_calm_wide":
        return WIDE_ATR_MULT * float(f["atr14"].iat[i])
    return STOP_RANGES * float(f["usual_range"].iat[i])


def entry_ok(f: pd.DataFrame, variant: str) -> np.ndarray:
    base = f["up"].to_numpy() & f["usual_range"].notna().to_numpy()
    pull = (f["close"] < f["short_avg"]).to_numpy()
    calm = (f["rel_range"] <= f["rel_range_typical"]).to_numpy()
    return {"A_baseline": base, "B_pullback": base & pull, "C_calm": base & calm, "D_pullback_calm": base & pull & calm,
            "C_calm_wide": base & calm & f["atr14"].notna().to_numpy()}[variant]


@dataclass
class DailyTrade:
    decided: int
    entered: int
    exited: int
    entry: float
    stop: float
    target: float
    exit: float
    reason: str
    net_usd: float
    risk_usd: float

    @property
    def r(self) -> float:
        return self.net_usd / self.risk_usd


def simulate(b: DailyBars, variant: str, start: int = 0, end: int | None = None) -> list[DailyTrade]:
    f = features(b)
    ok = entry_ok(f, variant)
    up = f["up"].to_numpy()
    M = b.usd_per_point
    n = len(b.c) if end is None else end
    out: list[DailyTrade] = []
    i = start
    while i < n - 1:
        if not ok[i]:
            i += 1; continue
        dist = stop_distance(f, i, variant)
        stop = math.floor((b.c[i] - dist) / b.tick) * b.tick
        e = i + 1
        fill = b.o[e]
        risk_pts = fill - stop
        if risk_pts <= 0:
            i += 1; continue
        net_risk = risk_pts * M + COST_USD
        tgt_pts = math.ceil(((MIN_RR * net_risk + COST_USD) / M) / b.tick) * b.tick
        target = fill + tgt_pts
        x, px, why = None, None, None
        for j in range(e, len(b.c)):
            if j > e and b.o[j] <= stop:
                x, px, why = j, b.o[j], "stop_gap"; break
            if j > e and b.o[j] >= target:
                x, px, why = j, target, "target_gap"; break
            hit_s, hit_t = b.l[j] <= stop, b.h[j] >= target
            if hit_s:
                x, px, why = j, stop, "stop"; break
            if hit_t:
                x, px, why = j, target, "target"; break
            if not up[j]:
                x, px, why = j, b.c[j], "trend_exit"; break
        if x is None:
            break                                      # still open at the end of the data: not counted
        net = (px - fill) * M - COST_USD
        out.append(DailyTrade(i, e, x, fill, stop, target, px, why, net, net_risk))
        i = x
    return [t for t in out if t.decided < n]


def summary(b: DailyBars, trades: list[DailyTrade], first: int, last: int) -> dict:
    tr = [t for t in trades if first <= t.decided <= last]
    if not tr:
        return {"trades": 0, "net_usd": 0.0}
    net = np.array([t.net_usd for t in tr]); wins = net > 0
    eq = np.concatenate([[0.0], np.cumsum(net)]); dd = float(np.max(np.maximum.accumulate(eq) - eq))
    years = pd.Series(net).groupby([str(b.date[t.decided])[:4] for t in tr]).agg(["sum", "size"])
    reasons = pd.Series([t.reason for t in tr]).value_counts(normalize=True).round(4).to_dict()
    from mesone.evaluation.stats import wilson_interval
    return {"trades": len(tr), "wins": int(wins.sum()), "win_rate": round(float(wins.mean()), 4),
            "win_rate_wilson95": [round(x, 4) for x in wilson_interval(int(wins.sum()), len(tr))],
            "net_usd": round(float(net.sum()), 2), "before_costs_usd": round(float(net.sum() + COST_USD * len(tr)), 2),
            "avg_win_usd": round(float(net[wins].mean()), 2) if wins.any() else None,
            "avg_loss_usd": round(float(net[~wins].mean()), 2) if (~wins).any() else None,
            "worst_trade_usd": round(float(net.min()), 2), "max_drawdown_usd": round(dd, 2),
            "mean_r": round(float(np.mean([t.r for t in tr])), 4), "mean_risk_usd": round(float(np.mean([t.risk_usd for t in tr])), 2),
            "mean_days_held": round(float(np.mean([t.exited - t.entered + 1 for t in tr])), 1),
            "ended_at": reasons, "losing_years": int((years["sum"] < 0).sum()), "years": int(len(years)),
            "by_year": {y: [int(r["size"]), round(float(r["sum"]), 2)] for y, r in years.iterrows()}}
