import numpy as np
import pandas as pd

from mesone.daily.data import DailyBars
from mesone.daily.pullback import features, rsi, simulate


def bars(c, h=None, l=None, o=None):
    c = np.asarray(c, float)
    o = c.copy() if o is None else np.asarray(o, float)
    h = c + 1 if h is None else np.asarray(h, float)
    l = c - 1 if l is None else np.asarray(l, float)
    d = pd.date_range("2001-01-01", periods=len(c), freq="B").to_numpy()
    return DailyBars("T", d, o, h, l, c, 50.0, 0.01)


def test_rsi_extremes():
    assert rsi(pd.Series([1.0, 2, 3, 4])).iloc[-1] == 100.0
    assert rsi(pd.Series([4.0, 3, 2, 1])).iloc[-1] == 0.0


def test_no_lookahead_in_features():
    c = list(np.linspace(100, 200, 260))
    full = features(bars(c + [150.0, 300.0]))
    cut = features(bars(c + [150.0]))
    pd.testing.assert_frame_equal(full.iloc[:len(c) + 1], cut)


def test_dip_in_uptrend_enters_next_open_and_exits_on_bounce():
    c = list(np.linspace(100, 200, 250)) + [195.0, 190.0, 192.0, 199.0]
    tr = simulate(bars(c), cost_usd=7.0)
    t = tr[0]
    assert t.decided == 250 and t.entered == 251          # first close below RSI(2) 10; fill at the next open
    assert t.reason == "bounce_exit" and t.exited == 253  # first close above its 5-day average
    assert abs(t.net_usd - ((199.0 - 190.0) * 50 - 7)) < 1e-9


def test_stop_and_gap_through_stop():
    c = list(np.linspace(100, 200, 250)) + [195.0, 190.0, 150.0]
    o = list(c); o[-1] = 150.0
    tr = simulate(bars(c, o=o))
    assert tr[0].reason == "stop_gap" and tr[0].exit == 150.0
