"""Cycle 014: chart patterns (Lo, Mamaysky & Wang 2000) and chart look-alikes (nearest neighbours), both at 3:1.

Registered in research/PREREGISTRATION_cycle_014.md. Decision at the close of day i using days up to i only; entry at
the open of day i+1; one contract; one position at a time per rule per market.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from mesone.daily.data import DailyBars

COST_USD = 7.0
MIN_RR = 3.0
RANGE_LOOKBACK = 20
MAX_HOLD = 20
WINDOW, LAG, BANDWIDTH = 38, 3, 1.5
SHOULDER_TOL, DOUBLE_TOL, DOUBLE_GAP = 0.015, 0.015, 22
SHAPE_DAYS, K, MIN_HISTORY, ENTER_AT = 20, 50, 500, 0.40
BULL = ("inverse_head_shoulders", "double_bottom")
BEAR = ("head_shoulders", "double_top")


@dataclass
class Trade:
    decided: int
    entered: int
    exited: int
    side: int          # +1 long, -1 short
    entry: float
    stop: float
    target: float
    exit: float
    reason: str
    net_usd: float
    risk_usd: float
    why: str

    @property
    def r(self) -> float:
        return self.net_usd / self.risk_usd


def usual_range(b: DailyBars) -> np.ndarray:
    return pd.Series(b.h - b.l).rolling(RANGE_LOOKBACK, min_periods=RANGE_LOOKBACK).median().to_numpy()


def bracket(b: DailyBars, i: int, side: int, rng_i: float, cost: float = COST_USD):
    """3:1-after-costs bracket decided at the close of day i. Returns (exit_idx, exit_px, reason, net, risk) or None."""
    e = i + 1
    if e >= len(b.c) or not np.isfinite(rng_i) or rng_i <= 0:
        return None
    M, tk = b.usd_per_point, b.tick
    stop = (math.floor((b.c[i] - rng_i) / tk) * tk) if side > 0 else (math.ceil((b.c[i] + rng_i) / tk) * tk)
    fill = b.o[e]
    risk_pts = (fill - stop) * side
    if risk_pts <= 0:
        return None
    net_risk = risk_pts * M + cost
    tgt_pts = math.ceil(((MIN_RR * net_risk + cost) / M) / tk) * tk
    target = fill + side * tgt_pts
    last = min(len(b.c) - 1, e + MAX_HOLD - 1)
    for j in range(e, len(b.c)):
        o, h, l = b.o[j], b.h[j], b.l[j]
        if j > e and (o - stop) * side <= 0:
            px, why = o, "stop_gap"
        elif j > e and (o - target) * side >= 0:
            px, why = target, "target_gap"
        elif (l if side > 0 else h) * side <= stop * side:
            px, why = stop, "stop"
        elif (h if side > 0 else l) * side >= target * side:
            px, why = target, "target"
        elif j == last and j == e + MAX_HOLD - 1:
            px, why = b.c[j], "time_exit"
        else:
            continue
        return j, float(px), why, (px - fill) * side * M - cost, net_risk, stop, target, fill
    return None                                         # still open at the end of the data


# ---------------------------------------------------------------- chart patterns
def smooth(p: np.ndarray, h: float = BANDWIDTH) -> np.ndarray:
    t = np.arange(len(p), dtype=float)
    w = np.exp(-0.5 * ((t[:, None] - t[None, :]) / h) ** 2)
    return (w @ p) / w.sum(axis=1)


def turning_points(hi: np.ndarray, lo: np.ndarray, close: np.ndarray) -> list[tuple[int, str, float]]:
    """Local highs/lows of the smoothed close, each moved to the raw extreme within one day."""
    s = smooth(close)
    d = np.sign(np.diff(s))
    out = []
    for k in range(1, len(s) - 1):
        if d[k - 1] > 0 and d[k] < 0:
            a, z = max(0, k - 1), min(len(s), k + 2)
            j = a + int(np.argmax(hi[a:z])); out.append((j, "max", float(hi[j])))
        elif d[k - 1] < 0 and d[k] > 0:
            a, z = max(0, k - 1), min(len(s), k + 2)
            j = a + int(np.argmin(lo[a:z])); out.append((j, "min", float(lo[j])))
    return out


def _near(a: float, b: float, tol: float) -> bool:
    m = (a + b) / 2
    return abs(a - m) <= tol * m and abs(b - m) <= tol * m


def detect(tp: list[tuple[int, str, float]]) -> list[tuple[str, int]]:
    """Patterns in a list of turning points; each with the index of its last turning point."""
    found = []
    if len(tp) >= 5:
        E = tp[-5:]
        k, v = [x[1] for x in E], [x[2] for x in E]
        if k[0] == "max" and v[2] > v[0] and v[2] > v[4] and _near(v[0], v[4], SHOULDER_TOL) and _near(v[1], v[3], SHOULDER_TOL):
            found.append(("head_shoulders", E[-1][0]))
        if k[0] == "min" and v[2] < v[0] and v[2] < v[4] and _near(v[0], v[4], SHOULDER_TOL) and _near(v[1], v[3], SHOULDER_TOL):
            found.append(("inverse_head_shoulders", E[-1][0]))
    for kind, name, better in (("max", "double_top", max), ("min", "double_bottom", min)):
        pts = [x for x in tp if x[1] == kind]
        if len(pts) >= 2:
            first = pts[0]
            later = [x for x in pts[1:] if x[0] - first[0] >= DOUBLE_GAP]
            if later:
                second = better(later, key=lambda x: x[2])
                if _near(first[2], second[2], DOUBLE_TOL):
                    found.append((name, second[0]))
    return found


def pattern_signals(b: DailyBars) -> dict[int, tuple[int, str]]:
    """day i -> (side, pattern) for the first day each pattern (by its last turning point) is confirmed."""
    seen, out = set(), {}
    for i in range(WINDOW - 1, len(b.c)):
        a = i - WINDOW + 1
        tp = [(a + j, k, v) for j, k, v in turning_points(b.h[a:i + 1], b.l[a:i + 1], b.c[a:i + 1]) if a + j <= i - LAG]
        for name, last in detect(tp):
            if (name, last) in seen:
                continue
            seen.add((name, last))
            if i not in out:
                out[i] = (1 if name in BULL else -1, name)
    return out


# ---------------------------------------------------------------- chart look-alikes
def shapes(b: DailyBars) -> np.ndarray:
    r = np.diff(np.log(b.c), prepend=np.nan)
    X = np.full((len(b.c), SHAPE_DAYS), np.nan)
    for i in range(SHAPE_DAYS, len(b.c)):
        w = r[i - SHAPE_DAYS + 1:i + 1]
        sd = w.std()
        if sd > 0:
            X[i] = (w - w.mean()) / sd
    return X


def lookalike_signals(b: DailyBars) -> dict[int, tuple[int, str]]:
    rng = usual_range(b)
    X = shapes(b)
    n = len(b.c)
    lab = {+1: np.full(n, np.nan), -1: np.full(n, np.nan)}
    done = {+1: np.full(n, n + 10), -1: np.full(n, n + 10)}   # day on which the labelled trade finished
    for j in range(n):
        if np.isfinite(X[j, 0]) and np.isfinite(rng[j]):
            for s in (1, -1):
                res = bracket(b, j, s, rng[j])
                if res is not None:
                    lab[s][j] = float(res[3] > 0); done[s][j] = res[0]
    out = {}
    for i in range(n - 1):
        if not (np.isfinite(X[i, 0]) and np.isfinite(rng[i])):
            continue
        p = {}
        for s in (1, -1):
            ok = np.where((done[s] < i) & np.isfinite(lab[s]))[0]     # finished strictly before today's decision
            if len(ok) < MIN_HISTORY:
                break
            dist = np.sum((X[ok] - X[i]) ** 2, axis=1)
            nn = ok[np.argpartition(dist, K)[:K]]
            p[s] = float(lab[s][nn].mean())
        if len(p) < 2:
            continue
        s = 1 if p[1] >= p[-1] else -1
        if p[s] >= ENTER_AT:
            out[i] = (s, f"lookalike {p[s]:.0%}")
    return out


def simulate(b: DailyBars, signals: dict[int, tuple[int, str]], cost: float = COST_USD) -> list[Trade]:
    rng = usual_range(b)
    out, free_from = [], 0
    for i in sorted(signals):
        if i < free_from:
            continue
        side, why = signals[i]
        res = bracket(b, i, side, rng[i], cost)
        if res is None:
            continue
        x, px, reason, net, risk, stop, target, fill = res
        out.append(Trade(i, i + 1, x, side, fill, stop, target, px, reason, net, risk, why))
        free_from = x          # next decision no earlier than the exit day's close
    return out
