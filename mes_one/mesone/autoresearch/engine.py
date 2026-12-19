"""3:1 brackets for every bar and side (computed once), and fast evaluation of a rule's entry mask."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from mesone.autoresearch.series import Series

COST_USD = 7.0
MIN_RR = 3.0
RANGE_LOOKBACK = 20
SPLITS = (0.6, 0.8)                  # search | check | exam
PARTS = ("search", "check", "exam")


@dataclass
class Outcomes:
    exit_idx: dict[int, np.ndarray]   # side -> exit bar index (or -1 if no trade possible / unfinished)
    net: dict[int, np.ndarray]        # side -> net dollars
    risk: dict[int, np.ndarray]       # side -> net dollars at risk
    part: np.ndarray                  # 0/1/2 part of each decision bar, -1 if its trade crosses a part boundary


def usual_range(s: Series) -> np.ndarray:
    r = pd.Series(s.h - s.l).rolling(RANGE_LOOKBACK, min_periods=RANGE_LOOKBACK).median().to_numpy()
    return np.maximum(r, s.min_stop)


def part_bounds(n: int) -> tuple[int, int]:
    return int(n * SPLITS[0]), int(n * SPLITS[1])


def bracket(s: Series, i: int, side: int, dist: float, cost: float = COST_USD, shape: str = "3to1"):
    """Trade decided at the close of bar i. Returns (exit_idx, exit_px, reason, net, risk) or None."""
    e = i + 1
    n = len(s)
    if e >= n or not np.isfinite(dist) or dist <= 0:
        return None
    if s.intraday and s.last_of_day[i]:
        return None                                    # next bar is another day
    M, tk = s.usd_per_point, s.tick
    stop = (math.floor((s.c[i] - dist) / tk) * tk) if side > 0 else (math.ceil((s.c[i] + dist) / tk) * tk)
    fill = s.o[e]
    risk_pts = (fill - stop) * side
    if risk_pts <= 0:
        return None
    net_risk = risk_pts * M + cost
    if shape == "win_often":          # cycle 019: target one third of the stop distance, in points
        target = fill + side * max(tk, math.ceil((risk_pts / 3) / tk) * tk)
    else:
        target = fill + side * math.ceil(((MIN_RR * net_risk + cost) / M) / tk) * tk
    for j in range(e, n):
        o, h, l = s.o[j], s.h[j], s.l[j]
        if j > e and (o - stop) * side <= 0:
            px, why = o, "stop_gap"
        elif j > e and (o - target) * side >= 0:
            px, why = target, "target_gap"
        elif (l if side > 0 else h) * side <= stop * side:
            px, why = stop, "stop"
        elif (h if side > 0 else l) * side >= target * side:
            px, why = target, "target"
        elif j - e + 1 >= s.max_hold or (s.intraday and s.last_of_day[j]):
            px, why = s.c[j], "time_exit"
        else:
            continue
        return j, float(px), why, (px - fill) * side * M - cost, net_risk
    return None


def stop_distances(s: Series, how: str) -> dict[int, np.ndarray]:
    """Distance from the decision close to the stop, per side. Placements registered in cycle 016."""
    if how == "range":
        d = usual_range(s); return {1: d, -1: d}
    if how == "wide":
        h, l, c = (pd.Series(x) for x in (s.h, s.l, s.c))
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        d = np.maximum(2 * tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean().to_numpy(), s.min_stop)
        return {1: d, -1: d}
    if how == "structure":
        lo3 = pd.Series(s.l).rolling(3, min_periods=3).min().to_numpy()
        hi3 = pd.Series(s.h).rolling(3, min_periods=3).max().to_numpy()
        return {1: np.maximum(s.c - lo3 + s.tick, s.min_stop), -1: np.maximum(hi3 - s.c + s.tick, s.min_stop)}
    raise ValueError(how)


def outcomes(s: Series, cost: float = COST_USD, stop: str = "range", shape: str = "3to1") -> Outcomes:
    n = len(s)
    dists = stop_distances(s, stop)
    a, b = part_bounds(n)
    ex, net, risk = {}, {}, {}
    for side in (1, -1):
        dist = dists[side]
        ex[side] = np.full(n, -1, dtype=np.int64)
        net[side] = np.full(n, np.nan)
        risk[side] = np.full(n, np.nan)
        for i in range(n):
            r = bracket(s, i, side, dist[i], cost, shape)
            if r is not None:
                ex[side][i], net[side][i], risk[side][i] = r[0], r[3], r[4]
    part = np.where(np.arange(n) < a, 0, np.where(np.arange(n) < b, 1, 2))
    return Outcomes(ex, net, risk, part)


def take(mask: np.ndarray, side: int, oc: Outcomes, which: int) -> np.ndarray:
    """Indices of trades a one-position-at-a-time rule takes in part `which` (decided and finished inside it)."""
    n = len(mask)
    a, b = part_bounds(n)
    lo, hi = ((0, a), (a, b), (b, n))[which]
    ex = oc.exit_idx[side]
    cand = np.flatnonzero(mask[lo:hi]) + lo
    cand = cand[(ex[cand] >= 0) & (ex[cand] < hi)]
    out = []
    k = 0
    while k < len(cand):
        i = cand[k]
        out.append(i)
        k = int(np.searchsorted(cand, ex[i], side="left"))   # next decision no earlier than the exit bar's close
    return np.asarray(out, dtype=np.int64)


def stats(idx: np.ndarray, side: int, oc: Outcomes) -> dict:
    if len(idx) == 0:
        return {"trades": 0, "net_usd": 0.0, "t": float("nan"), "mean_r": float("nan"), "win_pct": float("nan"), "max_dd": 0.0}
    net = oc.net[side][idx]
    r = net / oc.risk[side][idx]
    sd = r.std(ddof=1) if len(r) > 1 else float("nan")
    eq = np.concatenate([[0.0], np.cumsum(net)])
    return {"trades": int(len(idx)), "net_usd": round(float(net.sum()), 2), "mean_r": round(float(r.mean()), 4),
            "t": round(float(r.mean() / sd * np.sqrt(len(r))), 3) if sd and sd > 0 else float("nan"),
            "win_pct": round(100 * float((net > 0).mean()), 1),
            "max_dd": round(float(np.max(np.maximum.accumulate(eq) - eq)), 2)}
