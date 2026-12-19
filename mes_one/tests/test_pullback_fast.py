"""The one-pass feature path must give exactly the same paper ledger as recomputing on rows 0..j every day."""
import copy

import numpy as np
import pandas as pd

from mesone.daily.data import DailyBars
from mesone.daily.pullback import features
from mesone.paper import pullback_engine as P


def _hist(n=900, seed=7):
    rng = np.random.default_rng(seed)
    c = 4000 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, n)))
    o = c * (1 + rng.normal(0, 0.003, n)); h = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.004, n))); l = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.004, n)))
    q = lambda x: np.round(np.round(x / 0.25) * 0.25, 10)
    d = pd.bdate_range("2019-01-01", periods=n).strftime("%Y-%m-%d")
    return pd.DataFrame({"date": d, "o": q(o), "h": q(np.maximum.reduce([h, o, c])), "l": q(np.minimum.reduce([l, o, c])), "c": q(c)})


def test_features_on_full_history_equal_features_on_each_prefix():
    h = _hist()
    full = features(DailyBars("MES", h.date.to_numpy("datetime64[D]"), *(h[k].to_numpy(float) for k in "ohlc"), 5.0, 0.25))
    for j in (5, 99, 150, 400, 899):
        u = h.iloc[: j + 1]
        pre = features(DailyBars("MES", u.date.to_numpy("datetime64[D]"), *(u[k].to_numpy(float) for k in "ohlc"), 5.0, 0.25))
        pd.testing.assert_series_equal(full.iloc[j], pre.iloc[-1], check_names=False)


def test_fast_and_reference_ledgers_are_identical_including_incremental_days():
    h = _hist()
    a = P.new_state("MES", "ES=F", 5.0, 0.25, h.date.iat[300], stop_ranges=1.5); b = copy.deepcopy(a)
    for cut in (500, 501, 700, len(h)):                                 # day-by-day style calls, as on paper
        P.step(a, h.iloc[:cut], fast=True); P.step(b, h.iloc[:cut], fast=False)
    assert a == b and len(a["trades"]) > 0
