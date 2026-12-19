import math

import numpy as np
import pandas as pd

from mesone.autoresearch import engine as E, indicators as I, search as R
from mesone.autoresearch.series import Series, _weekly_context


def rand_series(n=900, seed=1, intraday=False):
    rs = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rs.normal(0.0002, 0.01, n)))
    o = np.r_[c[0], c[:-1]] * (1 + rs.normal(0, 0.002, n))
    h = np.maximum(o, c) * (1 + rs.uniform(0, 0.006, n))
    l = np.minimum(o, c) * (1 - rs.uniform(0, 0.006, n))
    t = pd.date_range("2005-01-03", periods=n, freq="B").to_numpy("datetime64[D]")
    last = (np.arange(n) % 7 == 6) if intraday else None
    return Series("T_1d", t, o, h, l, c, rs.uniform(1e5, 2e5, n), 50.0, 0.01, max_hold=10,
                  intraday=intraday, last_of_day=last)


def cut(s, k):
    return Series(s.name, s.t[:k], s.o[:k], s.h[:k], s.l[:k], s.c[:k], s.v[:k], s.usd_per_point, s.tick, s.max_hold,
                  s.min_stop, s.intraday, None if s.last_of_day is None else s.last_of_day[:k])


def test_indicators_use_only_past_bars():
    s = rand_series()
    full, part = I.compute(s), I.compute(cut(s, 600))
    assert len(full) >= 30
    for k in part:
        np.testing.assert_allclose(full[k][:600], part[k], equal_nan=True, rtol=1e-9, atol=1e-12, err_msg=k)


def test_weekly_context_is_known_only_after_the_week_ends():
    d = pd.bdate_range("2020-01-06", periods=400)
    c = np.linspace(100, 200, 400)
    ctx = _weekly_context(d.to_numpy("datetime64[D]"), c)
    c2 = c.copy(); c2[-1] = 1e6                      # change the last day: earlier context must not move
    ctx2 = _weekly_context(d.to_numpy("datetime64[D]"), c2)
    np.testing.assert_allclose(ctx["wk_rsi14"][:-1], ctx2["wk_rsi14"][:-1], equal_nan=True)
    # a Friday's value is the PREVIOUS week's, not the week just ending
    fri = np.flatnonzero(d.dayofweek == 4)[30]
    c3 = c.copy(); c3[fri] = 1e6
    np.testing.assert_allclose(_weekly_context(d.to_numpy("datetime64[D]"), c3)["wk_dist_sma40"][:fri + 1],
                               ctx["wk_dist_sma40"][:fri + 1], equal_nan=True)


def test_bracket_is_3_to_1_and_intraday_never_holds_overnight():
    s = rand_series(intraday=True)
    oc = E.outcomes(s)
    dist = E.usual_range(s)
    days = np.cumsum(np.r_[0, s.last_of_day[:-1]])
    for side in (1, -1):
        for i in np.flatnonzero(oc.exit_idx[side] >= 0)[:300]:
            assert days[oc.exit_idx[side][i]] == days[i + 1]
            assert not s.last_of_day[i]
        i = int(np.flatnonzero(oc.exit_idx[side] >= 0)[0])
        r = E.bracket(s, i, side, dist[i])
        assert r[4] > 0


def test_taken_trades_do_not_overlap_and_stay_in_their_part():
    s = rand_series(n=1500, seed=4)
    oc = E.outcomes(s)
    a, b = E.part_bounds(len(s))
    mask = np.ones(len(s), bool)
    for part, (lo, hi) in enumerate(((0, a), (a, b), (b, len(s)))):
        idx = E.take(mask, 1, oc, part)
        ex = oc.exit_idx[1][idx]
        assert len(idx) > 10 and idx.min() >= lo and ex.max() < hi
        assert np.all(idx[1:] >= ex[:-1])


def test_quintiles_come_from_the_search_part_only():
    s = rand_series(n=1000, seed=5)
    f = I.compute(s)
    f2 = {k: v.copy() for k, v in f.items()}
    a, _ = E.part_bounds(1000)
    f2["rsi14"][a:] = 99.0                                 # later data cannot move the band edges
    lab, lab2 = R.Lab("T_1d", f, E.outcomes(s)), R.Lab("T_1d", f2, E.outcomes(s))
    assert np.array_equal(lab.bins["rsi14"][:a], lab2.bins["rsi14"][:a])


def test_mutations_stay_valid_and_the_loop_is_repeatable():
    s = rand_series(n=1200, seed=6)
    lab = R.Lab("T_1d", I.compute(s), E.outcomes(s))
    rng, mem = np.random.default_rng(0), R.Memory()
    r = (1, frozenset({("rsi14", 0, 0)}))
    for _ in range(300):
        r = R.mutate(r, lab, mem, rng)
        assert 1 <= len(r[1]) <= R.MAX_CONDITIONS
        assert len({k for k, _, _ in r[1]}) == len(r[1])
        assert all(0 <= lo <= hi <= 4 for _, lo, hi in r[1])
    a = R.run(lab, log=lambda *_: None); b = R.run(R.Lab("T_1d", I.compute(s), E.outcomes(s)), log=lambda *_: None)
    assert a["top"] == b["top"] and a["rules_tried"] == b["rules_tried"]


def test_failure_memory_lowers_the_weight_of_failing_indicators():
    m = R.Memory()
    for _ in range(20):
        m.record((1, frozenset({("bad", 0, 0)})), False)
        m.record((1, frozenset({("good", 0, 0)})), True)
    assert m.weight("bad") < 0.1 < 0.9 < m.weight("good")


def test_patterns_and_conditions_use_only_past_bars():
    from mesone.autoresearch import patterns as PT
    s = rand_series(n=700, seed=8)
    a, b = cut(s, 500), s
    for fn in (PT.candles, PT.chart_patterns):
        fa, fb = fn(a), fn(b)
        for k in fa:
            assert np.array_equal(fa[k][0], fb[k][0][:500]), k
    ca, cb = PT.conditions(a, I.compute(a)), PT.conditions(b, I.compute(b))
    for k in ca:
        assert np.array_equal(ca[k], cb[k][:500]), k


def test_candle_definitions():
    from mesone.autoresearch import patterns as PT
    o = np.array([10.0] * 22 + [12.0, 10.5]); c = np.array([10.0] * 22 + [11.0, 12.5])
    h = np.maximum(o, c) + 0.1; l = np.minimum(o, c) - 0.1
    t = pd.date_range("2020-01-01", periods=len(c), freq="B").to_numpy("datetime64[D]")
    s = Series("T_1d", t, o, h, l, c, np.ones(len(c)), 50.0, 0.01, max_hold=10)
    p = PT.candles(s)
    assert p["bull_engulfing"][0][-1] and not p["bear_engulfing"][0][-1]
    assert p["outside_bar"][0][-1] and p["breakout_20"][0][-1]


def test_stop_placements():
    s = rand_series(n=400, seed=9)
    rng_d = E.stop_distances(s, "range")
    st = E.stop_distances(s, "structure")
    i = 100
    assert abs(st[1][i] - (s.c[i] - s.l[i - 2:i + 1].min() + s.tick)) < 1e-12
    assert abs(st[-1][i] - (s.h[i - 2:i + 1].max() - s.c[i] + s.tick)) < 1e-12
    assert np.allclose(E.outcomes(s).net[1], E.outcomes(s, stop="range").net[1], equal_nan=True)
    w = E.stop_distances(s, "wide")[1]
    assert np.nanmedian(w) > np.nanmedian(rng_d[1])


def test_win_often_target_is_a_third_of_the_stop():
    s = rand_series(n=300, seed=10)
    d = E.usual_range(s)
    i = 100
    r3 = E.bracket(s, i, 1, d[i])
    rw = E.bracket(s, i, 1, d[i], shape="win_often")
    assert r3[4] == rw[4]                                      # same stop, same risk
    oc = E.outcomes(s, shape="win_often")
    w = np.nanmean(oc.net[1] > 0)
    assert w > np.nanmean(E.outcomes(s).net[1] > 0)


def test_walkforward_predictions_ignore_the_future():
    from mesone.autoresearch import generalize as G
    s = rand_series(n=2600, seed=12)
    s.t = pd.bdate_range("2003-01-01", periods=2600).to_numpy("datetime64[D]")
    full = G.walkforward([G.Market(s)])["T_1d"]
    k = 2000
    c = cut(s, k)
    part = G.walkforward([G.Market(c)])["T_1d"]
    yk = pd.DatetimeIndex(s.t[:k]).year
    keep = yk < yk[-1]                       # whole years before the cut are predicted identically
    for side in (1, -1):
        np.testing.assert_allclose(full[side][:k][keep], part[side][keep], equal_nan=True)
    assert np.isfinite(full[1]).sum() > 100
