import numpy as np
import pandas as pd

from mesone.daily.data import DailyBars
from mesone.daily import patterns as P


def mk(c, o=None, h=None, l=None):
    c = np.asarray(c, float)
    o = c.copy() if o is None else np.asarray(o, float)
    h = np.maximum(o, c) + 0.5 if h is None else np.asarray(h, float)
    l = np.minimum(o, c) - 0.5 if l is None else np.asarray(l, float)
    return DailyBars("T", pd.date_range("2001-01-01", periods=len(c), freq="B").to_numpy(), o, h, l, c, 50.0, 0.01)


def test_detects_head_and_shoulders():
    tp = [(0, "max", 100.0), (5, "min", 95.0), (10, "max", 105.0), (15, "min", 95.5), (20, "max", 100.5)]
    assert ("head_shoulders", 20) in P.detect(tp)
    inv = [(0, "min", 100.0), (5, "max", 105.0), (10, "min", 95.0), (15, "max", 105.5), (20, "min", 100.4)]
    assert ("inverse_head_shoulders", 20) in P.detect(inv)


def test_double_bottom_needs_gap_and_similar_lows():
    tp = [(0, "min", 100.0), (10, "max", 110.0), (25, "min", 100.8)]
    assert ("double_bottom", 25) in P.detect(tp)
    assert not [x for x in P.detect([(0, "min", 100.0), (10, "max", 110.0), (15, "min", 100.0)]) if x[0] == "double_bottom"]


def test_long_bracket_is_3_to_1_after_costs_with_time_exit():
    b = mk([100.0] * 60)                        # usual range 1.0, nothing ever hits
    x, px, why, net, risk, stop, target, fill = P.bracket(b, 25, 1, P.usual_range(b)[25])
    assert stop == 99.0 and fill == 100.0 and risk == 57.0
    assert (target - fill) * 50 - 7 >= 3 * risk and (target - 0.01 - fill) * 50 - 7 < 3 * risk
    assert why == "time_exit" and x == 26 + P.MAX_HOLD - 1


def test_short_bracket_hits_stop_on_rally():
    c = [100.0] * 30 + [100.0, 103.0, 106.0]
    b = mk(c)
    x, px, why, net, risk, *_ = P.bracket(b, 29, -1, P.usual_range(b)[29])
    assert why in ("stop", "stop_gap") and net < 0


def test_lookalike_uses_only_finished_trades():
    rs = np.random.default_rng(3)
    c = 100 * np.exp(np.cumsum(rs.normal(0.0003, 0.01, 900)))
    o = np.r_[c[0], c[:-1]]
    b = mk(c, o=o, h=np.maximum(o, c) * 1.004, l=np.minimum(o, c) * 0.996)
    full = P.lookalike_signals(b)
    cut = mk(c[:700], o=o[:700], h=np.maximum(o, c)[:700] * 1.004, l=np.minimum(o, c)[:700] * 0.996)
    part = P.lookalike_signals(cut)
    assert {k: v for k, v in full.items() if k < 699} == {k: v for k, v in part.items() if k < 699}


def test_pattern_signals_do_not_look_ahead():
    rs = np.random.default_rng(5)
    c = 100 * np.exp(np.cumsum(rs.normal(0, 0.012, 600)))
    o = np.r_[c[0], c[:-1]]
    b = mk(c, o=o)
    full = P.pattern_signals(b)
    part = P.pattern_signals(mk(c[:400], o=o[:400]))
    assert {k: v for k, v in full.items() if k < 400} == part
