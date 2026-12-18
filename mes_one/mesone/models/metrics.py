"""Scoring rules, reliability tables and day-block bootstrap utilities.

Trades inside one trading day share the same market path, so they are NOT independent. Every
confidence interval here therefore resamples whole trading days (a "day-block" bootstrap).
With few test days these intervals are still somewhat too narrow -- treat them as a lower
bound on the true uncertainty.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

EPS = 1e-3      # probability clip used for log-loss and for every probability the models emit


def clip_proba(p: np.ndarray) -> np.ndarray:
    return np.clip(np.asarray(p, dtype=np.float64), EPS, 1.0 - EPS)


def brier_score(y: np.ndarray, p: np.ndarray) -> float:
    y = np.asarray(y, dtype=np.float64)
    p = np.asarray(p, dtype=np.float64)
    return float(np.mean((p - y) ** 2)) if y.size else math.nan


def log_loss_score(y: np.ndarray, p: np.ndarray) -> float:
    y = np.asarray(y, dtype=np.float64)
    p = clip_proba(p)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))) if y.size else math.nan


def auc_score(y: np.ndarray, p: np.ndarray) -> float:
    """ROC AUC with average ranks for ties; NaN when only one class is present."""
    y = np.asarray(y).astype(bool)
    p = np.asarray(p, dtype=np.float64)
    n1 = int(y.sum())
    n0 = int(y.size - n1)
    if n1 == 0 or n0 == 0:
        return math.nan
    from scipy.stats import rankdata
    ranks = rankdata(p)
    return float((ranks[y].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def wilson_interval(k: float, n: float, conf: float = 0.95) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion ``k/n``."""
    if n <= 0:
        return (math.nan, math.nan)
    from scipy.stats import norm
    z = float(norm.ppf(0.5 + conf / 2.0))
    ph = k / n
    den = 1.0 + z * z / n
    centre = (ph + z * z / (2 * n)) / den
    half = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def reliability_table(p: np.ndarray, y: np.ndarray, n_bins: int = 5, r: np.ndarray | None = None,
                      conf: float = 0.95) -> pd.DataFrame:
    """Quantile-binned reliability table.

    Columns: ``bin, p_lo, p_hi, n, mean_pred, observed, wilson_lo, wilson_hi, within_wilson``
    (+ ``mean_r`` when realised R is supplied). Quantile bins are used because trade-quality
    probabilities cluster near the base rate, which would leave most equal-width bins empty.
    """
    p = np.asarray(p, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    cols = ["bin", "p_lo", "p_hi", "n", "mean_pred", "observed", "wilson_lo", "wilson_hi", "within_wilson"]
    if r is not None:
        cols.append("mean_r")
    if p.size == 0:
        return pd.DataFrame(columns=cols)
    edges = np.unique(np.quantile(p, np.linspace(0.0, 1.0, n_bins + 1)))
    which = np.searchsorted(edges[1:-1], p, side="right") if len(edges) > 2 else np.zeros(p.size, dtype=int)
    rows = []
    for b in np.unique(which):
        m = which == b
        n = int(m.sum())
        k = float(y[m].sum())
        lo, hi = wilson_interval(k, n, conf)
        mp = float(p[m].mean())
        row = {"bin": int(b), "p_lo": float(p[m].min()), "p_hi": float(p[m].max()), "n": n,
               "mean_pred": mp, "observed": k / n, "wilson_lo": lo, "wilson_hi": hi,
               "within_wilson": bool(lo <= mp <= hi)}
        if r is not None:
            row["mean_r"] = float(np.asarray(r, dtype=np.float64)[m].mean())
        rows.append(row)
    return pd.DataFrame(rows, columns=cols)


def expected_calibration_error(table: pd.DataFrame) -> float:
    if len(table) == 0:
        return math.nan
    n = table["n"].to_numpy(dtype=float)
    return float(np.sum(n * np.abs(table["observed"].to_numpy() - table["mean_pred"].to_numpy())) / n.sum())


# ----------------------------------------------------------------------------- bootstrap
def day_block_counts(day: np.ndarray, n_boot: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Bootstrap multiplicities for a day-block bootstrap.

    Returns ``(counts, inv)``: ``counts[b, j]`` = number of times unique day ``j`` was drawn in
    replicate ``b`` (each replicate draws as many days as exist, with replacement) and ``inv``
    maps each row to its unique-day index, so ``counts[:, inv]`` are per-row weights.
    """
    u, inv = np.unique(np.asarray(day), return_inverse=True)
    m = len(u)
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, m, size=(n_boot, m))
    flat = (draws + (np.arange(n_boot)[:, None] * m)).ravel()
    counts = np.bincount(flat, minlength=n_boot * m).reshape(n_boot, m).astype(np.float64)
    return counts, inv


def day_sums(values: np.ndarray, inv: np.ndarray, m: int) -> np.ndarray:
    return np.bincount(inv, weights=np.asarray(values, dtype=np.float64), minlength=m)


def percentile_ci(samples: np.ndarray, conf: float = 0.95) -> tuple[float, float]:
    s = np.asarray(samples, dtype=np.float64)
    s = s[np.isfinite(s)]
    if s.size < 20:
        return (math.nan, math.nan)
    a = (1.0 - conf) / 2.0
    lo, hi = np.quantile(s, [a, 1.0 - a])
    return (float(lo), float(hi))


def _auc_parts(y: np.ndarray, p: np.ndarray, W: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Weighted AUC numerator and denominator (concordant weight incl. half ties, P*N) for each
    row of the weight matrix ``W`` (shape: replicates x rows)."""
    order = np.argsort(p, kind="stable")
    ps, ys = p[order], y[order]
    Ws = W[:, order]
    starts = np.flatnonzero(np.r_[True, ps[1:] != ps[:-1]])
    pos = np.add.reduceat(Ws * ys, starts, axis=1)
    neg = np.add.reduceat(Ws * (1.0 - ys), starts, axis=1)
    below = np.cumsum(neg, axis=1) - neg
    return (pos * (below + 0.5 * neg)).sum(axis=1), pos.sum(axis=1) * neg.sum(axis=1)


def auc_within_groups(y: np.ndarray, p: np.ndarray, groups: np.ndarray) -> float:
    """Pair-weighted AUC using only (win, loss) pairs from the SAME group (fold). Unlike the
    pooled AUC it cannot be moved by level shifts of the forecasts between folds."""
    y = np.asarray(y, dtype=np.float64)
    p = np.asarray(p, dtype=np.float64)
    num = den = 0.0
    one = np.ones((1, 1))
    for g in np.unique(groups):
        m = groups == g
        a, b = _auc_parts(y[m], p[m], np.broadcast_to(one, (1, int(m.sum()))))
        num, den = num + float(a[0]), den + float(b[0])
    return num / den if den > 0 else math.nan


def bootstrap_auc(y: np.ndarray, p: np.ndarray, day: np.ndarray, n_boot: int = 1000, seed: int = 0,
                  conf: float = 0.95, groups: np.ndarray | None = None) -> tuple[float, float]:
    """Day-block bootstrap percentile CI for ROC AUC (ties handled exactly, fully vectorised).
    With ``groups`` the statistic is the within-group AUC of ``auc_within_groups``."""
    y = np.asarray(y).astype(np.float64)
    p = np.asarray(p, dtype=np.float64)
    if y.size == 0 or y.min() == y.max():
        return (math.nan, math.nan)
    counts, inv = day_block_counts(day, n_boot, seed)
    W = counts[:, inv]
    if groups is None:
        num, den = _auc_parts(y, p, W)
    else:
        num, den = np.zeros(n_boot), np.zeros(n_boot)
        for g in np.unique(groups):
            m = groups == g
            a, b = _auc_parts(y[m], p[m], W[:, m])
            num, den = num + a, den + b
    with np.errstate(invalid="ignore", divide="ignore"):
        auc = num / den
    return percentile_ci(auc, conf)


def bootstrap_ratio(num: np.ndarray, den: np.ndarray, counts: np.ndarray) -> np.ndarray:
    """Replicates of ``sum(num_d) / sum(den_d)`` over resampled days."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return (counts @ num) / (counts @ den)
