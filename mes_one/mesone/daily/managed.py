"""C_calm with risk-management options (cycle 018): breakeven stop and a walk-forward "looks like a loser" filter.

With no options this reproduces mesone.daily.swing.simulate exactly (tested).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from mesone.daily.data import DailyBars
from mesone.daily.swing import COST_USD, MIN_RR, DailyTrade, entry_ok, features, stop_distance

Q_FEATURES = ["above_trend", "turbulence", "vs_short_avg", "rsi14", "ret20", "atr_rel"]
Q_MIN_EXAMPLES = 60


def _one(b: DailyBars, f: pd.DataFrame, up: np.ndarray, i: int, variant: str, breakeven: bool):
    M = b.usd_per_point
    stop = math.floor((b.c[i] - stop_distance(f, i, variant)) / b.tick) * b.tick
    e = i + 1
    fill = b.o[e]
    risk_pts = fill - stop
    if risk_pts <= 0:
        return None
    net_risk = risk_pts * M + COST_USD
    target = fill + math.ceil(((MIN_RR * net_risk + COST_USD) / M) / b.tick) * b.tick
    be_px = fill + math.ceil((COST_USD / M) / b.tick) * b.tick
    cur = stop
    for j in range(e, len(b.c)):
        if j > e and b.o[j] <= cur:
            return j, b.o[j], "stop_gap", stop, target, fill, net_risk
        if j > e and b.o[j] >= target:
            return j, target, "target_gap", stop, target, fill, net_risk
        if b.l[j] <= cur:
            return j, cur, ("breakeven" if cur > stop else "stop"), stop, target, fill, net_risk
        if b.h[j] >= target:
            return j, target, "target", stop, target, fill, net_risk
        if not up[j]:
            return j, b.c[j], "trend_exit", stop, target, fill, net_risk
        if breakeven and b.c[j] >= fill + risk_pts:
            cur = max(cur, be_px)
    return None


def quality_features(b: DailyBars, f: pd.DataFrame) -> pd.DataFrame:
    c = pd.Series(b.c)
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    dn = (-d).clip(lower=0).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    return pd.DataFrame({"above_trend": c / f["trend_avg"] - 1, "turbulence": f["rel_range"] / f["rel_range_typical"],
                         "vs_short_avg": c / f["short_avg"] - 1, "rsi14": 100 - 100 / (1 + up / dn),
                         "ret20": c / c.shift(20) - 1, "atr_rel": f["atr14"] / c})


def quality_skip(b: DailyBars, variant: str = "C_calm") -> np.ndarray:
    """skip[i] True if the yearly-refitted model rates signal day i below the training win rate."""
    f = features(b)
    ok = entry_ok(f, variant)
    up = f["up"].to_numpy()
    X = quality_features(b, f)
    n = len(b.c)
    lab = np.full(n, np.nan); done = np.full(n, n + 10)
    for j in np.flatnonzero(ok[:-1]):
        r = _one(b, f, up, j, variant, False)
        if r is not None:
            lab[j] = float((r[1] - r[5]) * b.usd_per_point - COST_USD > 0); done[j] = r[0]
    years = pd.DatetimeIndex(b.date).year.to_numpy()
    skip = np.zeros(n, bool)
    good = X.notna().all(axis=1).to_numpy()
    for y in np.unique(years):
        first = int(np.flatnonzero(years == y)[0])
        tr = np.flatnonzero((done < first) & np.isfinite(lab) & good)
        if len(tr) < Q_MIN_EXAMPLES or len(np.unique(lab[tr])) < 2:
            continue
        model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
        model.fit(X.iloc[tr].to_numpy(), lab[tr])
        base = float(lab[tr].mean())
        days = np.flatnonzero((years == y) & ok & good)
        if len(days):
            p = model.predict_proba(X.iloc[days].to_numpy())[:, 1]
            skip[days[p < base]] = True
    return skip


def simulate(b: DailyBars, variant: str = "C_calm", breakeven: bool = False, skip: np.ndarray | None = None) -> list[DailyTrade]:
    f = features(b)
    ok = entry_ok(f, variant)
    if skip is not None:
        ok = ok & ~skip
    up = f["up"].to_numpy()
    out, i, n = [], 0, len(b.c)
    while i < n - 1:
        if not ok[i]:
            i += 1; continue
        r = _one(b, f, up, i, variant, breakeven)
        if r is None:
            if i + 1 < n and b.o[i + 1] - math.floor((b.c[i] - stop_distance(f, i, variant)) / b.tick) * b.tick <= 0:
                i += 1; continue
            break
        x, px, why, stop, target, fill, net_risk = r
        out.append(DailyTrade(i, i + 1, x, fill, stop, target, px, why, (px - fill) * b.usd_per_point - COST_USD, net_risk))
        i = x
    return out
