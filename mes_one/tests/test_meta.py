"""Learning layer (cycle 030): no look-ahead, fail closed, can only skip entries, learns from paper trades once."""
import numpy as np
import pandas as pd

from mesone.paper import meta, pullback_engine as pe
from tests.test_daily_swing import bars


def _hist(n=900, seed=21):
    b = bars(n=n, seed=seed, drift=0.0005)
    return pd.DataFrame({"date": [str(d) for d in b.date], "o": b.o, "h": b.h, "l": b.l, "c": b.c})


def _vix(h):
    rng = np.random.default_rng(3)
    return pd.Series(15 + rng.random(len(h)) * 10, index=h.date)


def test_features_use_no_future_rows():
    h = _hist(); v = _vix(h)
    full = meta.feature_frame(h, v)
    part = meta.feature_frame(h.iloc[:600], v)
    a, b = full.iloc[:600].to_numpy(float), part.to_numpy(float)
    assert np.allclose(np.nan_to_num(a, nan=-9), np.nan_to_num(b, nan=-9))


def test_filter_that_keeps_everything_changes_nothing():
    h = _hist()
    base = pe.new_state("T", "T", 80.0, 0.01, h.date.iat[0], stop_ranges=1.5); pe.step(base, h, use_rolls=False)
    kept = pe.new_state("T", "T", 80.0, 0.01, h.date.iat[0], stop_ranges=1.5)
    pe.step(kept, h, use_rolls=False, entry_filter=lambda m, u, d: (True, {}))
    assert base["trades"] == kept["trades"] and len(kept["signals"]) == len(base["trades"]) + (1 if base["position"] else 0) + (1 if base["pending_entry"] else 0)


def test_filter_only_skips_and_never_changes_stops():
    h = _hist()
    base = pe.new_state("T", "T", 80.0, 0.01, h.date.iat[0], stop_ranges=1.5); pe.step(base, h, use_rolls=False)
    every_other = iter([True, False] * 1000)
    f = pe.new_state("T", "T", 80.0, 0.01, h.date.iat[0], stop_ranges=1.5)
    pe.step(f, h, use_rolls=False, entry_filter=lambda m, u, d: (next(every_other), {"why": "test"}))
    by_decided = {t["decided"]: t for t in base["trades"]}
    assert 0 < len(f["trades"]) < len(base["trades"])
    for t in f["trades"]:                       # a kept trade is exactly the unfiltered trade with the same decision
        if t["decided"] in by_decided:
            assert t["stop"] == by_decided[t["decided"]]["stop"] and t["net_usd"] == by_decided[t["decided"]]["net_usd"]


def test_fail_closed_without_training_data(tmp_path):
    h = _hist(); v = _vix(h)
    flt = meta.make_filter(tmp_path, v)
    keep, info = flt("T", h, h.date.iat[-1])
    assert keep is False and "unavailable" in info["why"]


def test_layer_trains_and_paper_rows_are_added_once(tmp_path):
    rng = np.random.default_rng(0)
    n = 300
    tr = pd.DataFrame({"market": "X", "decided": [f"2020-{1 + i % 12:02d}-{1 + i % 27:02d}#{i}" for i in range(n)],
                       "exit_date": "2021-06-01", "r": rng.normal(0.1, 1, n), "net_usd": 0.0})
    for k in meta.FEATS:
        tr[k] = rng.normal(size=n)
    tr.to_csv(tmp_path / meta.TRAINING, index=False)
    lay = meta.Layer(tmp_path, 2022)
    assert lay.n_train == n and 0 < lay.breakeven < 1 and 0 <= lay.prob(np.zeros(len(meta.FEATS))) <= 1
    h = _hist(); v = _vix(h)
    st = {"trades": [{"decided": h.date.iat[700], "exit_date": h.date.iat[705], "net_usd": 50.0, "risk_usd": 100.0}]}
    assert meta.record_paper_rows(tmp_path, "T", st, h, v) == 1
    assert meta.record_paper_rows(tmp_path, "T", st, h, v) == 0
