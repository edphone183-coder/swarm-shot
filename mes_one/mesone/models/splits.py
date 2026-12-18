"""Chronological, day-grouped train/test splitters.

Every splitter works on *trading-day labels* (one label per row). All rows of a trading day
always stay together and rows are never shuffled. ``embargo_days`` counts whole OBSERVED
trading days (days that have at least one row). A day with no candidate trade is not in the
dataset, so an embargo of ``k`` observed days is never shorter than ``k`` calendar sessions.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class DaySplit:
    fold: int
    train_days: np.ndarray      # sorted day labels used for training
    test_days: np.ndarray       # sorted day labels predicted
    embargo_days: np.ndarray    # day labels dropped between train and test (in neither set)
    train_idx: np.ndarray       # row indices (ascending)
    test_idx: np.ndarray


def _unique_days(day: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    d = np.asarray(day)
    if d.ndim != 1 or d.size == 0:
        raise ValueError("day must be a non-empty 1-D array")
    if not np.issubdtype(d.dtype, np.integer):
        if np.any(~np.isfinite(d.astype(float))) or np.any(d != np.floor(d)):
            raise ValueError("day labels must be integers (YYYYMMDD)")
        d = d.astype(np.int64)
    return np.unique(d, return_inverse=True)


def walk_forward_day_splits(day: np.ndarray, n_splits: int = 5, embargo_days: int = 1,
                            min_train_days: int = 20) -> list[DaySplit]:
    """Expanding-window walk-forward splits by trading day.

    The first ``min_train_days`` days are the initial training window. The remaining days
    (after the embargo) are cut into ``n_splits`` contiguous test blocks. Fold ``k`` trains on
    every day strictly before ``first_test_day(k) - embargo_days`` (in observed-day order).
    Raises ``ValueError`` when there are not enough days -- it never silently weakens the rules.
    """
    if n_splits < 1 or embargo_days < 0 or min_train_days < 1:
        raise ValueError("need n_splits >= 1, embargo_days >= 0, min_train_days >= 1")
    u, inv = _unique_days(day)
    m = len(u)
    first_test = min_train_days + embargo_days
    if m - first_test < n_splits:
        raise ValueError(
            f"not enough trading days for walk-forward: {m} days, need at least "
            f"min_train_days({min_train_days}) + embargo_days({embargo_days}) + n_splits({n_splits})")
    out: list[DaySplit] = []
    for k, blk in enumerate(np.array_split(np.arange(first_test, m), n_splits)):
        s = int(blk[0])
        tr = np.arange(0, s - embargo_days)
        emb = np.arange(s - embargo_days, s)
        out.append(DaySplit(k, u[tr], u[blk], u[emb],
                            np.flatnonzero(inv < s - embargo_days),
                            np.flatnonzero((inv >= s) & (inv <= int(blk[-1])))))
    return out


def purged_kfold_days(day: np.ndarray, n_splits: int = 5, embargo_days: int = 1) -> list[DaySplit]:
    """Purged K-fold by trading day (alternative splitter for very small samples).

    Days are cut into ``n_splits`` contiguous blocks; each block is the test set once and the
    training set is every day that is MORE than ``embargo_days`` observed days away from the
    test block on either side. NOTE: unlike walk-forward, training folds here contain days
    *after* the test block. That is acceptable for estimating whether a relationship exists,
    but it is not a simulation of live deployment and tends to be mildly optimistic under
    non-stationarity. Prefer ``walk_forward_day_splits`` for anything presented as performance.
    """
    if n_splits < 2 or embargo_days < 0:
        raise ValueError("need n_splits >= 2 and embargo_days >= 0")
    u, inv = _unique_days(day)
    m = len(u)
    if m < n_splits:
        raise ValueError(f"not enough trading days for purged k-fold: {m} days, n_splits={n_splits}")
    out: list[DaySplit] = []
    pos = np.arange(m)
    for k, blk in enumerate(np.array_split(pos, n_splits)):
        a, b = int(blk[0]), int(blk[-1])
        is_test = (pos >= a) & (pos <= b)
        near = (pos >= a - embargo_days) & (pos <= b + embargo_days)
        is_train = ~near
        if not is_train.any():
            raise ValueError("purged k-fold left an empty training set; reduce embargo_days or n_splits")
        out.append(DaySplit(k, u[is_train], u[is_test], u[near & ~is_test],
                            np.flatnonzero(is_train[inv]), np.flatnonzero(is_test[inv])))
    return out


def purge_unresolved(split: DaySplit, day: np.ndarray, label_end_day: np.ndarray | None) -> np.ndarray:
    """Training rows of ``split`` whose label was already resolved when the test block starts.

    For walk-forward splits this drops training trades that exited on/after the first test day
    (possible only when ``embargo_days == 0`` or a trade is held across several days).
    For purged k-fold it additionally drops later-dated training rows that overlap nothing
    (no-op) -- only rows dated before the test block can overlap it.
    """
    if label_end_day is None:
        return split.train_idx
    day = np.asarray(day)
    end = np.asarray(label_end_day)
    first_test = split.test_days[0]
    tr = split.train_idx
    overlaps = (day[tr] < first_test) & (end[tr] >= first_test)
    return tr[~overlaps]
