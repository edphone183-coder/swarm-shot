"""build_dataset: labels, determinism, column hygiene and the outcome-leak guards (SYNTHETIC data)."""
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from mesone.core.timeutil import trading_day
from mesone.models import (Dataset, align_features, build_dataset, dataset_hash, forbidden_reason)
from tests.test_models_helpers import base_trades, dataset, with_features


def test_labels_and_alignment_follow_the_trades():
    trades = with_features(base_trades(cost_cents=700), 1)
    ds = build_dataset(trades)
    X, y, r, day, ts = ds                                   # unpacks as the documented 5-tuple
    assert isinstance(ds, Dataset) and isinstance(X, pd.DataFrame)
    n = len(trades)
    assert X.shape[0] == y.size == r.size == day.size == ts.size == n and n > 1000
    assert np.array_equal(y, np.array([t.net_pnl_cents > 0 for t in trades], dtype=np.int8))
    assert np.allclose(r, [t.realised_r for t in trades])
    assert np.array_equal(ts, [t.entry_ts for t in trades])
    assert np.array_equal(day, trading_day(ts)) and len(np.unique(day)) == 60
    assert np.array_equal(X["side"], [t.signal.side for t in trades])
    assert np.array_equal(X["plan_risk_ticks"], [t.plan.risk_ticks for t in trades])
    assert np.array_equal(X["strategy__trend"], [float(t.signal.strategy == "trend") for t in trades])
    assert np.array_equal(X["strategy__trend"] + X["strategy__fade"], np.ones(n))
    assert np.all(ds.label_end_day >= day)
    assert 0.05 < y.mean() < 0.6 and r.mean() < 0          # costs make the synthetic book lose


def test_columns_sorted_float_and_deterministic():
    trades = with_features(base_trades(), 2)
    a, b = build_dataset(trades), build_dataset(list(trades))
    assert list(a.X.columns) == sorted(a.X.columns)
    assert all(dt == np.float64 for dt in a.X.dtypes) and isinstance(a.X.index, pd.RangeIndex)
    pd.testing.assert_frame_equal(a.X, b.X)
    assert a.hash == b.hash == dataset_hash(*a)
    # feature-dict insertion order must not matter
    rev = [replace(t, signal=replace(t.signal, features=dict(reversed(list(t.signal.features.items())))))
           for t in trades]
    assert build_dataset(rev).hash == a.hash


def test_constant_allnan_and_non_numeric_columns_are_dropped_and_recorded():
    base = list(base_trades()[:200])
    trades = []
    for i, t in enumerate(base):
        f = {"good": float(i % 7), "const": 3.0, "nothing": None, "text": "abc", "flag": bool(i % 2),
             "sometimes": (float(i) if i % 3 else None), "inf_is_nan": (float("inf") if i == 0 else float(i % 5))}
        trades.append(replace(t, signal=replace(t.signal, features=f)))
    ds = build_dataset(trades)
    assert ds.dropped["const"] == "constant" and ds.dropped["nothing"] == "all_nan"
    assert ds.dropped["text"] == "non_numeric"
    assert ds.X.attrs["dropped"] == ds.dropped
    for gone in ("const", "nothing", "text"):
        assert gone not in ds.X.columns
    assert set(ds.X["flag"].unique()) == {0.0, 1.0}
    assert ds.X["sometimes"].isna().sum() == sum(1 for i in range(200) if i % 3 == 0)
    assert np.isnan(ds.X["inf_is_nan"].iloc[0]) and np.isfinite(ds.X["inf_is_nan"].iloc[1:]).all()
    assert not build_dataset(trades, drop_constant=False).dropped.get("const")


@pytest.mark.parametrize("name", ["pnl", "mfe", "mae", "exit", "win", "realised", "net_pnl_cents", "MFE_ticks",
                                  "mae_ticks", "exitReason", "exit_reason", "is_win", "realised_r", "realized_r",
                                  "trade_outcome", "bars_held", "pnlTicks"])
def test_outcome_named_features_are_refused(name):
    assert forbidden_reason(name) is not None
    trades = with_features(base_trades()[:50], 0, extra={name: 1.0})
    with pytest.raises(ValueError, match="outcome-derived"):
        build_dataset(trades)
    ds = build_dataset(trades, on_forbidden="drop")
    assert name not in ds.X.columns and ds.dropped[name].startswith("forbidden")


@pytest.mark.parametrize("name", ["vol_window_20", "rewind_count", "maestro", "atr_14", "dist_to_vwap_ticks",
                                  "twin_bar", "minutes_since_open"])
def test_innocent_names_are_not_refused(name):
    assert forbidden_reason(name) is None


def test_features_cannot_see_the_outcome_fields_of_a_trade():
    """X must be a function of the signal and the plan only: rewriting every outcome field of
    every trade must leave X untouched (while y and r do change)."""
    trades = with_features(base_trades(), 3)
    a = build_dataset(trades)
    rng = np.random.default_rng(0)
    twisted = [replace(t, exit_reason="target", exit_ticks=t.exit_ticks + 99, pnl_ticks=-t.pnl_ticks,
                       gross_pnl_cents=-t.gross_pnl_cents, net_pnl_cents=int(rng.integers(-5000, 5000)),
                       mfe_ticks=int(rng.integers(0, 99)), mae_ticks=int(rng.integers(0, 99)),
                       bars_held=int(rng.integers(1, 99)), ambiguous_same_bar=not t.ambiguous_same_bar,
                       exit_idx=t.exit_idx + 1) for t in trades]
    b = build_dataset(twisted)
    pd.testing.assert_frame_equal(a.X, b.X)
    assert not np.array_equal(a.y, b.y) and not np.allclose(a.r, b.r)
    assert all(forbidden_reason(c) is None for c in a.X.columns)
    # and with pure-noise features nothing in X is more than weakly related to the outcome
    corr = [abs(np.corrcoef(a.X[c], a.y)[0, 1]) for c in a.X.columns]
    assert max(corr) < 0.15


def test_builtin_names_cannot_be_shadowed_by_features():
    trades = with_features(base_trades()[:100], 0, extra={"side": 123.0, "strategy__zzz": 1.0})
    ds = build_dataset(trades)
    assert ds.dropped["side"] == "shadowed_by_builtin" and "strategy__zzz" not in ds.X.columns
    assert set(ds.X["side"].unique()) <= {1.0, -1.0}


def test_dataset_hash_changes_with_any_value_and_empty_input_raises():
    ds = dataset(0, 0.0)
    X2 = ds.X.copy()
    X2.iloc[5, 0] += 1e-9
    assert dataset_hash(X2, ds.y, ds.r, ds.day, ds.ts) != ds.hash
    y2 = ds.y.copy()
    y2[0] = 1 - y2[0]
    assert dataset_hash(ds.X, y2, ds.r, ds.day, ds.ts) != ds.hash
    assert dataset_hash(ds.X.rename(columns={"noise_0": "other"}), ds.y, ds.r, ds.day, ds.ts) != ds.hash
    with pytest.raises(ValueError):
        build_dataset([])


def test_align_features_reindexes_to_a_trained_feature_list():
    ds = dataset(0, 0.0)
    wanted = ["noise_1", "strategy__breakout", "brand_new", "side"]
    out = align_features(ds.X, wanted)
    assert list(out.columns) == wanted
    assert (out["strategy__breakout"] == 0.0).all() and out["brand_new"].isna().all()
    assert np.array_equal(out["noise_1"], ds.X["noise_1"])
