"""Candlestick and chart patterns as boolean arrays, plus market-condition masks (cycle 016).

Every value at bar i uses bars 0..i only (tested). Registered in research/PREREGISTRATION_cycle_016.md.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from mesone.autoresearch.series import Series
from mesone.daily.patterns import LAG, WINDOW, _near, turning_points

BUY, SELL, BOTH = (1,), (-1,), (1, -1)
RECT_TOL = 0.0075


def _sh(x: np.ndarray, k: int) -> np.ndarray:
    out = np.full(len(x), np.nan)
    out[k:] = x[:-k]
    return out


def candles(s: Series) -> dict[str, tuple[np.ndarray, tuple]]:
    o, h, l, c = s.o, s.h, s.l, s.c
    body, rng = np.abs(c - o), h - l
    up, dn = c > o, c < o
    upper, lower = h - np.maximum(o, c), np.minimum(o, c) - l
    big = body >= pd.Series(body).shift(1).rolling(20, min_periods=20).median().to_numpy()
    o1, h1, l1, c1, o2, c2 = _sh(o, 1), _sh(h, 1), _sh(l, 1), _sh(c, 1), _sh(o, 2), _sh(c, 2)
    up1, dn1, up2, dn2 = _sh(up.astype(float), 1) == 1, _sh(dn.astype(float), 1) == 1, _sh(up.astype(float), 2) == 1, _sh(dn.astype(float), 2) == 1
    body1, body2, big1, big2 = _sh(body, 1), _sh(body, 2), _sh(big.astype(float), 1) == 1, _sh(big.astype(float), 2) == 1
    ret5 = c / _sh(c, 5) - 1
    hi20 = pd.Series(h).shift(1).rolling(20, min_periods=20).max().to_numpy()
    lo20 = pd.Series(l).shift(1).rolling(20, min_periods=20).min().to_numpy()
    min7 = pd.Series(rng).rolling(7, min_periods=7).min().to_numpy()
    with np.errstate(invalid="ignore"):
        p = {
            "bull_engulfing": (dn1 & up & (o <= c1) & (c >= o1) & (body > body1), BUY),
            "bear_engulfing": (up1 & dn & (o >= c1) & (c <= o1) & (body > body1), SELL),
            "hammer": ((lower >= 2 * body) & (upper <= body) & (rng > 0) & (ret5 < 0), BUY),
            "shooting_star": ((upper >= 2 * body) & (lower <= body) & (rng > 0) & (ret5 > 0), SELL),
            "doji": ((body <= 0.1 * rng) & (rng > 0), BOTH),
            "morning_star": (dn2 & big2 & (body1 <= 0.3 * body2) & up & (c > (o2 + c2) / 2), BUY),
            "evening_star": (up2 & big2 & (body1 <= 0.3 * body2) & dn & (c < (o2 + c2) / 2), SELL),
            "three_white_soldiers": (up & up1 & up2 & (c > c1) & (c1 > c2) & (o >= o1) & (o <= c1) & (o1 >= o2) & (o1 <= c2), BUY),
            "three_black_crows": (dn & dn1 & dn2 & (c < c1) & (c1 < c2) & (o <= o1) & (o >= c1) & (o1 <= o2) & (o1 >= c2), SELL),
            "bull_harami": (dn1 & big1 & up & (o >= c1) & (c <= o1) & (body < body1), BUY),
            "bear_harami": (up1 & big1 & dn & (o <= c1) & (c >= o1) & (body < body1), SELL),
            "piercing_line": (dn1 & big1 & up & (o < c1) & (c > (o1 + c1) / 2) & (c < o1), BUY),
            "dark_cloud": (up1 & big1 & dn & (o > c1) & (c < (o1 + c1) / 2) & (c > o1), SELL),
            "inside_bar": ((h < h1) & (l > l1), BOTH),
            "outside_bar": ((h > h1) & (l < l1), BOTH),
            "nr7": ((rng <= min7) & (rng > 0), BOTH),
            "breakout_20": (c > hi20, BUY),
            "breakdown_20": (c < lo20, SELL),
        }
    return {k: (np.asarray(m, bool) & np.isfinite(c), d) for k, (m, d) in p.items()}


CHART_DIR = {"head_shoulders": SELL, "inverse_head_shoulders": BUY, "double_top": SELL, "double_bottom": BUY,
             "triangle_top": BOTH, "triangle_bottom": BOTH, "rectangle_top": BOTH, "rectangle_bottom": BOTH,
             "broadening_top": BOTH, "broadening_bottom": BOTH}


def detect_all(tp) -> list[tuple[str, int]]:
    from mesone.daily.patterns import detect
    found = list(detect(tp))
    if len(tp) >= 5:
        E = tp[-5:]
        k, v = [x[1] for x in E], [x[2] for x in E]
        last = E[-1][0]
        if k[0] == "max":
            if v[0] < v[2] < v[4] and v[1] > v[3]:
                found.append(("broadening_top", last))
            if v[0] > v[2] > v[4] and v[1] < v[3]:
                found.append(("triangle_top", last))
            tops, bots = [v[0], v[2], v[4]], [v[1], v[3]]
            if (all(abs(t - np.mean(tops)) <= RECT_TOL * np.mean(tops) for t in tops) and _near(bots[0], bots[1], RECT_TOL)
                    and min(tops) > max(bots)):
                found.append(("rectangle_top", last))
        else:
            if v[0] > v[2] > v[4] and v[1] < v[3]:
                found.append(("broadening_bottom", last))
            if v[0] < v[2] < v[4] and v[1] > v[3]:
                found.append(("triangle_bottom", last))
            bots, tops = [v[0], v[2], v[4]], [v[1], v[3]]
            if (all(abs(b - np.mean(bots)) <= RECT_TOL * np.mean(bots) for b in bots) and _near(tops[0], tops[1], RECT_TOL)
                    and max(bots) < min(tops)):
                found.append(("rectangle_bottom", last))
    return found


def chart_patterns(s: Series) -> dict[str, tuple[np.ndarray, tuple]]:
    n = len(s)
    out = {k: np.zeros(n, bool) for k in CHART_DIR}
    seen = set()
    for i in range(WINDOW - 1, n):
        a = i - WINDOW + 1
        tp = [(a + j, k, v) for j, k, v in turning_points(s.h[a:i + 1], s.l[a:i + 1], s.c[a:i + 1]) if a + j <= i - LAG]
        for name, last in detect_all(tp):
            if (name, last) not in seen:
                seen.add((name, last))
                out[name][i] = True
    return {k: (m, CHART_DIR[k]) for k, m in out.items()}


def conditions(s: Series, feats: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    c = pd.Series(s.c)
    sma200 = c.rolling(200, min_periods=100).mean().to_numpy()
    atr_rel = feats["atr14_rel"]
    typical = pd.Series(atr_rel).rolling(250, min_periods=125).median().to_numpy()
    with np.errstate(invalid="ignore"):
        out = {"all": np.ones(len(s), bool), "uptrend": s.c > sma200, "downtrend": s.c < sma200,
               "calm": atr_rel <= typical, "turbulent": atr_rel > typical}
    if s.intraday:
        m = s.context["minutes_since_open"]
        out.update({"first_hour": m < 60, "midday": (m >= 60) & (m < 270), "last_two_hours": m >= 270})
    return out
