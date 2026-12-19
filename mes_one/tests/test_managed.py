import numpy as np

from mesone.daily import managed, swing
from tests.test_daily_swing import bars


def test_no_options_equals_the_main_rule():
    for seed in (11, 14, 21):
        b = bars(n=900, seed=seed, drift=0.0006)
        a = [(t.entered, t.exited, round(t.net_usd, 6), t.reason) for t in swing.simulate(b, "C_calm")]
        m = [(t.entered, t.exited, round(t.net_usd, 6), t.reason) for t in managed.simulate(b, "C_calm")]
        assert a == m and len(a) > 3


def test_breakeven_never_loses_more_after_the_move():
    b = bars(n=1500, seed=5, drift=0.0006)
    for t in managed.simulate(b, "C_calm", breakeven=True):
        if t.reason == "breakeven":
            assert t.net_usd >= -1e-9
        assert t.net_usd >= -t.risk_usd - 1e-6 or t.reason == "stop_gap"


def test_quality_filter_uses_only_finished_past_trades():
    b = bars(n=1500, seed=6, drift=0.0005)
    full = managed.quality_skip(b)
    from mesone.daily.data import DailyBars
    k = 1100
    cut = DailyBars(b.name, b.date[:k], b.o[:k], b.h[:k], b.l[:k], b.c[:k], b.usd_per_point, b.tick)
    part = managed.quality_skip(cut)
    assert np.array_equal(full[:k], part)
