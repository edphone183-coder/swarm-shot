"""Cycle 020: robust rule ensemble and walk-forward gradient boosting (research/PREREGISTRATION_cycle_020.md)."""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

from mesone.autoresearch import engine as E, indicators as I, patterns as PT
from mesone.autoresearch.search import BANDS
from mesone.autoresearch.series import Series

MIN_TOTAL, MIN_PER_THIRD, VOTES = 40, 8, 2
P_MIN, FIRST_YEAR = 0.33, 2008


def take_range(mask: np.ndarray, side: int, oc: E.Outcomes, lo: int, hi: int) -> np.ndarray:
    ex = oc.exit_idx[side]
    cand = np.flatnonzero(mask[lo:hi]) + lo
    cand = cand[(ex[cand] >= 0) & (ex[cand] < hi)]
    out, k = [], 0
    while k < len(cand):
        i = cand[k]; out.append(i)
        k = int(np.searchsorted(cand, ex[i], side="left"))
    return np.asarray(out, dtype=np.int64)


def quintile_bins(feats: dict[str, np.ndarray], a: int) -> dict[str, np.ndarray]:
    out = {}
    for k, x in feats.items():
        dev = x[:a][np.isfinite(x[:a])]
        if len(dev) < 50 or np.unique(dev).size < 5:
            continue
        edges = np.quantile(dev, [0.2, 0.4, 0.6, 0.8])
        q = np.full(len(x), -1, dtype=np.int8)
        ok = np.isfinite(x)
        q[ok] = np.searchsorted(edges, x[ok], side="right")
        out[k] = q
    return out


class Market:
    def __init__(self, s: Series):
        self.s = s
        self.n = len(s)
        self.a, _ = E.part_bounds(self.n)
        self.oc = E.outcomes(s)
        self.feats = I.compute(s)
        self.pats = {k: m for k, (m, _) in {**PT.candles(s), **PT.chart_patterns(s)}.items()}
        self.bins = quintile_bins(self.feats, self.a)
        self.thirds = [(0, self.a // 3), (self.a // 3, 2 * self.a // 3), (2 * self.a // 3, self.a)]

    def cond(self, k: str, band: tuple[int, int]) -> np.ndarray:
        q = self.bins[k]
        return (q >= band[0]) & (q <= band[1])


def robust_rules(markets: list[Market]) -> list[tuple[int, tuple]]:
    common = sorted(set.intersection(*(set(m.bins) for m in markets)))
    singles = [(k, b) for k in common for b in BANDS]
    cache = [{c: m.cond(*c) for c in singles} for m in markets]
    found = []
    combos = [(c,) for c in singles] + [(c1, c2) for c1, c2 in itertools.combinations(singles, 2) if c1[0] != c2[0]]
    for side in (1, -1):
        for combo in combos:
            ok = True
            for m, cc in zip(markets, cache):
                mask = cc[combo[0]] if len(combo) == 1 else cc[combo[0]] & cc[combo[1]]
                if int(mask[:m.a].sum()) < MIN_TOTAL:
                    ok = False; break
                if len(take_range(mask, side, m.oc, 0, m.a)) < MIN_TOTAL:
                    ok = False; break
                for lo, hi in m.thirds:
                    idx = take_range(mask, side, m.oc, lo, hi)
                    if len(idx) < MIN_PER_THIRD or m.oc.net[side][idx].sum() <= 0:
                        ok = False; break
                if not ok:
                    break
            if ok:
                found.append((side, combo))
    return found


def ensemble_mask(m: Market, rules: list[tuple[int, tuple]]) -> dict[int, np.ndarray]:
    votes = {1: np.zeros(m.n, int), -1: np.zeros(m.n, int)}
    for side, combo in rules:
        mask = np.ones(m.n, bool)
        for c in combo:
            mask &= m.cond(*c)
        votes[side] += mask
    return {1: (votes[1] >= VOTES) & (votes[-1] == 0), -1: (votes[-1] >= VOTES) & (votes[1] == 0)}


def trade_two_sided(m: Market, masks: dict[int, np.ndarray], lo: int, hi: int) -> list[tuple[int, int]]:
    """One position at a time across both sides: (decision index, side)."""
    out, i = [], lo
    ex = m.oc.exit_idx
    while i < hi:
        s = 1 if masks[1][i] else (-1 if masks[-1][i] else 0)
        if s and ex[s][i] >= 0 and ex[s][i] < hi:
            out.append((i, s)); i = int(ex[s][i]); continue
        i += 1
    return out


def design(m: Market) -> np.ndarray:
    cols = sorted(m.feats) + sorted(m.pats)
    return np.column_stack([m.feats[k] for k in sorted(m.feats)] + [m.pats[k].astype(float) for k in sorted(m.pats)]), cols


def walkforward(markets: list[Market]) -> dict[str, dict[int, np.ndarray]]:
    """Predicted chance of a 3:1 win per market, side and day; NaN where no model existed yet."""
    X = {m.s.name: design(m)[0] for m in markets}
    years = {m.s.name: pd.DatetimeIndex(m.s.t).year.to_numpy() for m in markets}
    dates = {m.s.name: pd.DatetimeIndex(m.s.t) for m in markets}
    out = {m.s.name: {1: np.full(m.n, np.nan), -1: np.full(m.n, np.nan)} for m in markets}
    last = max(int(y.max()) for y in years.values())
    for y in range(FIRST_YEAR, last + 1):
        cut = pd.Timestamp(f"{y}-01-01")
        for side in (1, -1):
            xs, ys = [], []
            for m in markets:
                nm = m.s.name
                ex = m.oc.exit_idx[side]
                ok = (ex >= 0) & np.isfinite(m.oc.net[side])
                fin = np.zeros(m.n, bool)
                fin[ok] = dates[nm][ex[ok]] < cut
                xs.append(X[nm][fin]); ys.append((m.oc.net[side][fin] > 0).astype(int))
            Xt, yt = np.vstack(xs), np.concatenate(ys)
            if len(yt) < 200 or len(np.unique(yt)) < 2:
                continue
            model = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0,
                                                   min_samples_leaf=50, random_state=2026)
            model.fit(Xt, yt)
            for m in markets:
                d = np.flatnonzero(years[m.s.name] == y)
                if len(d):
                    out[m.s.name][side][d] = model.predict_proba(X[m.s.name][d])[:, 1]
    return out
