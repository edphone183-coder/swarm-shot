"""Daily swing simulator: conservative fills, past-only decisions, one position at a time."""
import numpy as np

from mesone.daily.data import DailyBars
from mesone.daily.swing import VARIANTS, simulate, summary


def bars(n=600, seed=0, drift=0.0004):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(drift, 0.012, n)))
    o = np.concatenate([[100.0], c[:-1] * np.exp(rng.normal(0, 0.003, n - 1))])
    h = np.maximum(o, c) * np.exp(np.abs(rng.normal(0, 0.006, n)))
    l = np.minimum(o, c) * np.exp(-np.abs(rng.normal(0, 0.006, n)))
    d = np.arange(np.datetime64("2001-01-01"), np.datetime64("2001-01-01") + n)
    return DailyBars("T", d, o, h, l, c, usd_per_point=80.0, tick=0.01)


def test_trades_never_overlap_and_respect_the_bracket():
    b = bars()
    for v in VARIANTS:
        tr = simulate(b, v)
        for a, z in zip(tr, tr[1:]):
            assert z.decided >= a.exited
        for t in tr:
            assert t.entered == t.decided + 1
            assert t.stop < t.entry < t.target
            if t.reason == "target":
                assert abs((t.net_usd + 7) / (t.entry - t.stop) / 80 - 0) > 0 and t.r > 2.9
            if t.reason.startswith("stop"):
                assert t.exit <= t.stop + 1e-9


def test_both_touched_counts_as_stop():
    b = bars(n=300, seed=3)
    tr = simulate(b, "A_baseline")
    for t in tr:
        j = t.exited
        if b.l[j] <= t.stop and b.h[j] >= t.target and j > t.entered or (j == t.entered and b.l[j] <= t.stop):
            assert t.reason.startswith("stop")


def test_decisions_do_not_depend_on_later_prices():
    b = bars(n=700, seed=5)
    tr = simulate(b, "D_pullback_calm")
    k = 500
    cut = DailyBars("T", b.date[:k], b.o[:k], b.h[:k], b.l[:k], b.c[:k], 80.0, 0.01)
    early = [(t.decided, t.stop) for t in simulate(cut, "D_pullback_calm")]
    full = [(t.decided, t.stop) for t in tr if t.exited < k]
    assert full == early[:len(full)]
    s = summary(b, tr, 0, len(b.c))
    assert s["trades"] == len(tr)
