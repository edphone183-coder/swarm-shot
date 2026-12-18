"""Chronological, day-grouped, embargoed splitters (SYNTHETIC day labels)."""
import numpy as np
import pytest

from mesone.models import purged_kfold_days, walk_forward_day_splits
from mesone.models.splits import purge_unresolved


def _days(n_days: int, seed: int, shuffle: bool = True) -> np.ndarray:
    rng = np.random.default_rng(seed)
    labels = 20240000 + np.sort(rng.choice(np.arange(100, 900), size=n_days, replace=False))   # gaps, unequal spacing
    day = np.repeat(labels, rng.integers(1, 40, size=n_days))
    return rng.permutation(day) if shuffle else day


@pytest.mark.parametrize("n_days,n_splits,embargo,min_train,seed", [
    (60, 5, 1, 20, 0), (60, 4, 2, 25, 1), (45, 3, 0, 10, 2), (33, 6, 3, 12, 3), (26, 5, 1, 20, 4)])
def test_walk_forward_splits_are_chronological_grouped_and_embargoed(n_days, n_splits, embargo, min_train, seed):
    day = _days(n_days, seed)
    u = np.unique(day)
    pos = {d: i for i, d in enumerate(u)}
    splits = walk_forward_day_splits(day, n_splits, embargo, min_train)
    assert len(splits) == n_splits
    tested_days: list[int] = []
    prev_train = -1
    for sp in splits:
        # chronological with an exact whole-day embargo
        assert sp.train_days.max() < sp.test_days.min()
        assert pos[sp.test_days.min()] - pos[sp.train_days.max()] - 1 == embargo == len(sp.embargo_days)
        assert len(sp.train_days) >= min_train
        # expanding window, contiguous test block
        assert np.array_equal(sp.train_days, u[: len(sp.train_days)]) and len(sp.train_days) > prev_train
        prev_train = len(sp.train_days)
        assert np.array_equal(sp.test_days, u[pos[sp.test_days[0]]: pos[sp.test_days[-1]] + 1])
        # day-grouped: every row of a day is on exactly one side (or in the embargo)
        assert np.array_equal(np.sort(sp.train_idx), np.flatnonzero(np.isin(day, sp.train_days)))
        assert np.array_equal(np.sort(sp.test_idx), np.flatnonzero(np.isin(day, sp.test_days)))
        assert not set(sp.train_days) & set(sp.test_days) and not set(sp.embargo_days) & set(sp.train_days)
        assert not np.intersect1d(sp.train_idx, sp.test_idx).size
        tested_days += list(sp.test_days)
    # every day after the initial window (+ embargo) is tested exactly once, in order
    assert tested_days == list(u[min_train + embargo:])


def test_walk_forward_splits_do_not_depend_on_row_order():
    day = _days(50, 9, shuffle=False)
    perm = np.random.default_rng(1).permutation(day.size)
    a = walk_forward_day_splits(day, 5, 1, 20)
    b = walk_forward_day_splits(day[perm], 5, 1, 20)
    for sa, sb in zip(a, b):
        assert np.array_equal(sa.train_days, sb.train_days) and np.array_equal(sa.test_days, sb.test_days)
        assert np.array_equal(np.sort(perm[sb.test_idx]), sa.test_idx)


def test_walk_forward_refuses_when_there_are_too_few_days():
    day = _days(22, 0)
    with pytest.raises(ValueError, match="not enough trading days"):
        walk_forward_day_splits(day, n_splits=5, embargo_days=1, min_train_days=20)
    with pytest.raises(ValueError):
        walk_forward_day_splits(np.array([20240101.5, 20240102.0]), 1, 0, 1)
    assert len(walk_forward_day_splits(_days(26, 0), 5, 1, 20)) == 5


@pytest.mark.parametrize("n_days,n_splits,embargo,seed", [(60, 5, 1, 0), (60, 6, 3, 1), (31, 4, 2, 2), (40, 8, 0, 3)])
def test_purged_kfold_no_training_day_within_embargo_of_a_test_day(n_days, n_splits, embargo, seed):
    day = _days(n_days, seed)
    u = np.unique(day)
    pos = {d: i for i, d in enumerate(u)}
    splits = purged_kfold_days(day, n_splits, embargo)
    seen: list[int] = []
    for sp in splits:
        tr = np.array([pos[d] for d in sp.train_days])
        te = np.array([pos[d] for d in sp.test_days])
        gap = np.abs(tr[:, None] - te[None, :]).min()
        assert gap > embargo                                  # strictly outside the embargo on BOTH sides
        assert not np.intersect1d(sp.train_idx, sp.test_idx).size
        assert np.array_equal(np.sort(sp.test_idx), np.flatnonzero(np.isin(day, sp.test_days)))
        assert set(sp.train_days) | set(sp.test_days) | set(sp.embargo_days) == set(u)
        seen += list(sp.test_days)
    assert sorted(seen) == list(u)                            # each day is a test day exactly once


def test_purge_unresolved_drops_training_trades_still_open_at_test_start():
    day = np.repeat(np.arange(20240101, 20240111), 3)
    end = day.copy()
    sp = walk_forward_day_splits(day, n_splits=2, embargo_days=0, min_train_days=6)[0]
    assert np.array_equal(purge_unresolved(sp, day, None), sp.train_idx)
    assert np.array_equal(purge_unresolved(sp, day, end), sp.train_idx)
    last = sp.train_idx[-1]
    end[last] = sp.test_days[0]                               # this trade exits on the first test day
    kept = purge_unresolved(sp, day, end)
    assert last not in kept and kept.size == sp.train_idx.size - 1
