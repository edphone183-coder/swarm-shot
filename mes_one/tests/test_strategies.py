"""Strategies: causality, textbook firing fixtures (with near-misses and long/short symmetry),
signal rules, null-market sanity.

Synthetic bars are SYNTHETIC (engineering tests only). Real-file tests assert structural rules
only; no performance figure is computed or checked on real data.
"""
from __future__ import annotations

import json
import math

import numpy as np
import pytest

from mesone.core.instruments import get_instrument
from mesone.core.simulator import run_backtest
from mesone.core.types import Bars, ExecConfig, Signal
from mesone.features import compute_features
from mesone.strategies import COMMON, STRATEGIES, all_signals
from tests.test_features import concat, mk, real_bars, synth, synth_feats

MES = get_instrument("MES")
NAMES = ["trend_retest", "retest_plain", "orb", "vwap_reversion", "failed_breakout", "trend_pullback"]
COOLDOWN = {"trend_retest": 5, "retest_plain": 5, "orb": 1, "vwap_reversion": 10, "failed_breakout": 5,
            "trend_pullback": 10}


def mirror(b: Bars, pivot: int = 20000) -> Bars:
    """Reflect prices about ``pivot`` (a 100-point multiple): every long setup becomes a short one."""
    return Bars(b.symbol, b.ts, 2 * pivot - b.o, 2 * pivot - b.l, 2 * pivot - b.h, 2 * pivot - b.c, b.v, b.bar_seconds)


def run(name: str, b: Bars, feats=None) -> list[Signal]:
    return STRATEGIES[name](b, compute_features(b) if feats is None else feats)


def _same(a: Signal, b: Signal) -> bool:
    core = lambda s: (s.decision_idx, s.side, s.strategy, s.stop_ticks, s.level_ticks, s.target_hint_ticks,
                      s.max_reward_ticks, s.expiry_bars)
    return (core(a) == core(b) and a.features.keys() == b.features.keys()
            and all(math.isclose(a.features[k], b.features[k], rel_tol=1e-9, abs_tol=1e-9) for k in a.features))


def _check_rules(bars, feats, sigs):
    et = feats["et_minute"].to_numpy()
    last: dict[str, int] = {}
    for s in sigs:
        i = s.decision_idx
        risk = s.side * (int(bars.c[i]) - s.stop_ticks)
        assert COMMON.min_risk_ticks <= risk <= COMMON.max_risk_ticks, (s.strategy, i, risk)
        assert 575 <= et[i] + 1 <= 930 and feats["is_rth"].iloc[i] == 1          # decision time 09:35-15:30 ET
        assert s.expiry_bars == 3 and s.max_reward_ticks is not None and s.max_reward_ticks >= 0
        assert s.max_reward_ticks == math.floor(1.5 * feats["mins_remaining_expected_range"].iloc[i])
        if s.target_hint_ticks is not None:
            assert s.side * (s.target_hint_ticks - int(bars.c[i])) > 0
        f = json.loads(json.dumps(s.features))                                   # JSON-serialisable
        assert all(isinstance(x, (int, float)) and math.isfinite(x) for x in f.values())
        assert "_nan_count" in f and f["risk_ticks_at_decision"] == risk
        assert set(feats.columns) <= set(f)
        assert i - last.get(s.strategy, -10**9) >= COOLDOWN[s.strategy], "cooldown / one per bar"
        last[s.strategy] = i


# ----------------------------------------------------------------------------- registry
def test_registry_and_all_signals():
    assert list(STRATEGIES) == NAMES
    b, f = synth(8, 1), synth_feats(8, 1)
    sigs = all_signals(b, f)
    assert [s.decision_idx for s in sigs] == sorted(s.decision_idx for s in sigs)
    assert {s.strategy for s in sigs} == set(NAMES)
    only = all_signals(b, f, ["orb"])
    assert only and {s.strategy for s in only} == {"orb"}
    with pytest.raises(KeyError):
        all_signals(b, f, ["nope"])
    with pytest.raises(ValueError):
        all_signals(b, f.iloc[:-1])


# ----------------------------------------------------------------------------- causality
@pytest.mark.parametrize("rth_only", [False, True])
def test_strategy_signals_are_prefix_invariant(rth_only):
    b = synth(12, 5, True) if rth_only else synth(8, 1)
    full = all_signals(b, compute_features(b))
    assert len(full) > 100
    rng = np.random.default_rng(3)
    for n in sorted(set(int(x) for x in rng.integers(len(b) // 4, len(b), size=8)) | {len(b) - 1}):
        sub = b.slice(0, n)
        part = all_signals(sub, compute_features(sub))
        want = [s for s in full if s.decision_idx < n]          # every decision the prefix can see
        assert len(part) == len(want), f"prefix {n}: {len(part)} signals vs {len(want)}"
        assert all(_same(a, w) for a, w in zip(part, want)), f"signals differ for prefix {n}"


def test_strategy_signals_are_prefix_invariant_dense():
    """Many consecutive cuts through one RTH morning (catches intermittent leaks)."""
    b = synth(3, 9).slice(1380 + 800, 1380 + 800 + 700)          # ~07:20 to ~19:00 ET of day 2
    full = all_signals(b, compute_features(b))
    assert len(full) >= 10
    for n in range(160, 520, 3):
        sub = b.slice(0, n)
        part = all_signals(sub, compute_features(sub))
        want = [s for s in full if s.decision_idx < n]
        assert len(part) == len(want) and all(_same(a, w) for a, w in zip(part, want)), f"prefix {n}"


def test_strategy_signals_are_prefix_invariant_on_real_file():
    b = real_bars()
    full = all_signals(b, compute_features(b))
    for n in (9001, 31337, 60000):
        sub = b.slice(0, n)
        part = all_signals(sub, compute_features(sub))
        want = [s for s in full if s.decision_idx < n]
        assert len(part) == len(want) and all(_same(a, w) for a, w in zip(part, want))


# ----------------------------------------------------------------------------- signal rules
def test_every_signal_obeys_the_rules_on_synthetic():
    for b, f in ((synth(60, 1), synth_feats(60, 1)), (synth(12, 5, True), synth_feats(12, 5, True))):
        sigs = all_signals(b, f)
        assert len(sigs) > 200
        _check_rules(b, f, sigs)
    b, f = synth(60, 1), synth_feats(60, 1)
    orb = STRATEGIES["orb"](b, f)
    assert len({(s.decision_idx // 1380, s.side) for s in orb}) == len(orb), "orb: one per direction per day"
    assert all(f["et_minute"].iloc[s.decision_idx] >= 600 for s in orb), "orb: never before 10:00 ET"


def test_every_signal_obeys_the_rules_on_real_file():
    b = real_bars()
    f = compute_features(b)
    sigs = all_signals(b, f)
    _check_rules(b, f, sigs)
    assert {s.strategy for s in sigs} == set(NAMES)


def test_signals_are_mirror_symmetric_on_synthetic():
    """Reflecting prices must flip every side and reflect every stop: no long/short asymmetry."""
    b = synth(8, 1)
    a = all_signals(b, compute_features(b))
    m = all_signals(mirror(b), compute_features(mirror(b)))
    key = lambda s: (s.decision_idx, s.strategy)
    assert [(key(s), s.side, s.stop_ticks) for s in a] == [(key(s), -s.side, 40000 - s.stop_ticks) for s in m]


# ----------------------------------------------------------------------------- textbook fixtures
def _retest_bars(touch=True, bull_body=True, up_trend=True):
    rows = [(20000, 20004, 19996, 20000)] * 40                        # 08:30..09:09 flat
    p, step = 20000, (1 if up_trend else -1)
    for _ in range(30):                                               # 09:10..09:39 drift
        rows.append((p, p + 8, p - 8, p + step)); p += step
    R = max(r[1] for r in rows[-15:])                                 # resistance of the 15 level bars
    rows += [(p, R + 10, p - 1, R + 9),                               # b1: breakout close
             (R + 9, R + 12, R + 5, R + 7),                           # b2
             (R + 7, R + 8, (R - 2) if touch else (R + 3), R + 4),    # b3: retest touches R (or misses)
             (R + 5, R + 7, R + 2, R + 4),                            # b4: bearish, cannot trigger early
             (R + 5, R + 14, R + 4, R + 12) if bull_body else (R + 12, R + 14, R + 4, R + 5)]   # b5 = decision
    rows += [(rows[-1][3], rows[-1][3] + 1, rows[-1][3] - 1, rows[-1][3])] * 8
    return mk(rows), R


def test_trend_retest_and_plain_fire_on_the_textbook_pattern():
    b, R = _retest_bars()
    f = compute_features(b)
    for name in ("trend_retest", "retest_plain"):
        (s,) = run(name, b, f)
        assert (s.decision_idx, s.side, s.level_ticks) == (74, 1, R)
        assert s.stop_ticks == math.floor((R - 2) - 0.25 * f["atr14"].iloc[74])   # retest low - 0.25 ATR
        assert s.features["retest_depth_atr"] > 0 and s.features["breakout_strength_atr"] > 0
        (m,) = run(name, mirror(b))
        assert (m.decision_idx, m.side, m.stop_ticks, m.level_ticks) == (74, -1, 40000 - s.stop_ticks, 40000 - R)
        assert run(name, _retest_bars(touch=False)[0]) == [], "no retest of the level -> no signal"
        assert run(name, _retest_bars(bull_body=False)[0]) == [], "5th bar without a directional body"
    # prior 30-minute trend DOWN: the plain version still fires, the trend-confirmed one must not
    b, _ = _retest_bars(up_trend=False)
    assert run("trend_retest", b) == [] and len(run("retest_plain", b)) == 1


def _orb_bars(breakout=True, or_half=10):
    rows = [(20000, 20003, 19997, 20000)] * 60                        # 08:30..09:29
    for k in range(30):                                               # 09:30..09:59 opening range
        rows.append((20000, 20000 + or_half, 19996, 20002) if k % 2 == 0 else (20002, 20004, 20000 - or_half, 20000))
    rows += [(20000, 20005, 19996, 20002)] * 5                        # 10:00..10:04 inside
    top = 20000 + or_half
    if breakout:
        rows += [(20002, top + 7, 20000, top + 6)]                    # 10:05 first close above the range
        rows += [(top + 6, top + 10, top + 3, top + 8)] * 10          # further closes beyond: no re-entry
    else:
        rows += [(20002, top + 8, 20000, top)]                        # pierces but closes AT the high
        rows += [(top, top + 1, top - 6, top - 4)] * 10
    return mk(rows)


def test_orb_fires_once_on_first_close_beyond_the_opening_range():
    b = _orb_bars()
    f = compute_features(b)
    (s,) = run("orb", b, f)
    assert (s.decision_idx, s.side, s.level_ticks) == (95, 1, 20010)
    assert s.stop_ticks == 20000 and s.features["stop_is_or_midpoint"] == 1.0   # midpoint is further than 1 ATR
    (m,) = run("orb", mirror(b))
    assert (m.decision_idx, m.side, m.stop_ticks, m.level_ticks) == (95, -1, 20000, 19990)
    assert run("orb", _orb_bars(breakout=False)) == [], "a wick through the range is not a close beyond it"
    assert run("orb", _orb_bars(or_half=200)) == [], "midpoint stop further than 80 ticks -> no signal"


def _vwap_bars(reject=True):
    A = 20200
    rows = [(A, A + 4, A - 4, A)] * 60                                # premarket
    rows += [(A, A + 4, A - 4, A, 5000)] * 30                         # 09:30..09:59 heavy volume anchors VWAP
    p = A
    for _ in range(10):                                               # slide 100 ticks
        rows.append((p, p + 2, p - 12, p - 10)); p -= 10
    for k in range(40):                                               # chop: no net progress (low efficiency)
        rows.append((p, p + 7, p - 1, p + 6) if k % 2 == 0 else (p + 6, p + 7, p - 1, p))
    rows.append((p - 6, p + 2, p - 20, p) if reject else (p, p + 2, p - 20, p - 18))   # hammer / closes on its low
    rows += [(p, p + 3, p - 3, p)] * 5
    return mk(rows), A, p


def test_vwap_reversion_fires_on_a_rejection_far_below_vwap():
    b, A, p = _vwap_bars()
    f = compute_features(b)
    (s,) = run("vwap_reversion", b, f)
    i = s.decision_idx
    assert (i, s.side) == (140, 1) and f["rth_vwap_dev_atr"].iloc[i] <= -2.5 and f["eff30"].iloc[i] <= 0.25
    assert s.stop_ticks == math.floor((p - 20) - 0.25 * f["atr14"].iloc[i])          # rejection low - 0.25 ATR
    assert s.target_hint_ticks is not None and abs(s.target_hint_ticks - A) <= 5     # target = VWAP
    (m,) = run("vwap_reversion", mirror(b))
    assert (m.decision_idx, m.side, m.stop_ticks, m.target_hint_ticks) == (
        140, -1, 40000 - s.stop_ticks, 40000 - s.target_hint_ticks)
    assert run("vwap_reversion", _vwap_bars(reject=False)[0]) == [], "no rejection candle"
    f2 = f.copy(); f2.loc[i, "eff30"] = 0.9                           # trending tape: no fade
    assert run("vwap_reversion", b, f2) == []
    f2 = f.copy(); f2.loc[i, "rth_vwap_dev_atr"] = -2.0               # not stretched enough
    assert run("vwap_reversion", b, f2) == []


def _sweep_bars(spike=3, close_back_after=0, close_inside=True):
    rows = [(20000, 20004, 19996, 20000)] * 65                        # 08:30..09:34
    p = 20000
    for _ in range(10):
        rows.append((p, p + 6, p - 2, p + 5)); p += 5
    rows.append((p, p + 8, p - 1, p + 2)); L = p + 8; p += 2          # the swing high
    for _ in range(4):
        rows.append((p, p + 1, p - 8, p - 7)); p -= 7
    rows += [(p, p + 3, p - 3, p)] * 14                               # base: confirms the k=10 pivot
    for _ in range(4):
        rows.append((p, p + 6, p - 1, p + 5)); p += 5
    if close_back_after == 0:                                         # sweep and close back in ONE bar
        p2 = (L - 3) if close_inside else (L + 1)
        rows.append((p, L + spike, p - 1, p2)); p = p2
    else:                                                             # sweep, hold above, close back later
        rows.append((p, L + spike, p - 1, L + 1)); p = L + 1
        rows += [(p, p + 1, L, p)] * (close_back_after - 1)
        rows.append((p, p + 1, L - 5, L - 4)); p = L - 4
    rows += [(p, p + 2, p - 2, p)] * 6
    return mk(rows), L


def test_failed_breakout_fires_on_a_swept_swing_high():
    b, L = _sweep_bars()
    f = compute_features(b)
    (s,) = run("failed_breakout", b, f)
    assert (s.decision_idx, s.side, s.level_ticks) == (98, -1, L) and s.features["level_kind"] == 3.0
    assert s.stop_ticks == math.ceil((L + 3) + 0.25 * f["atr14"].iloc[98])           # sweep high + 0.25 ATR
    (m,) = run("failed_breakout", mirror(b))
    assert (m.decision_idx, m.side, m.stop_ticks) == (98, 1, 40000 - s.stop_ticks)
    (late,) = run("failed_breakout", _sweep_bars(close_back_after=3)[0])
    assert late.decision_idx == 101 and late.features["bars_since_sweep"] == 3.0
    assert run("failed_breakout", _sweep_bars(spike=0)[0]) == [], "touching the level is not a sweep"
    assert run("failed_breakout", _sweep_bars(close_inside=False)[0]) == [], "accepted above: no failure"
    assert run("failed_breakout", _sweep_bars(close_back_after=4)[0]) == [], "closed back too late (> 3 bars)"


def test_failed_breakout_uses_prior_day_and_overnight_levels():
    d1 = [(20080, 20083, 20077, 20080)] * 390                         # day 1 RTH, high 20100 printed once
    d1[100] = (20080, 20100, 20077, 20080)
    pre = [(20085, 20088, 20082, 20085)] * 68                         # day 2 from 08:30: overnight high 20088
    after = [(20086, 20088, 20084, 20086)] * 5
    pdh = concat(mk(d1, start="2024-01-09 09:30"),
                 mk(pre + [(20085, 20103, 20084, 20090)] + after, start="2024-01-10 08:30"))
    (s,) = run("failed_breakout", pdh)
    assert (s.decision_idx, s.side, s.level_ticks) == (390 + 68, -1, 20100) and s.features["level_kind"] == 1.0
    onh = concat(mk(d1, start="2024-01-09 09:30"),
                 mk(pre + [(20085, 20092, 20084, 20086)] + after, start="2024-01-10 08:30"))
    (s,) = run("failed_breakout", onh)
    assert (s.decision_idx, s.side, s.level_ticks) == (390 + 68, -1, 20088) and s.features["level_kind"] == 2.0


def _pullback_bars(trigger_up=True):
    rows = [(20000, 20003, 19997, 20000)] * 60                        # 08:00..08:59
    p = 20000
    for _ in range(60):                                               # 09:00..09:59 steady advance
        rows.append((p, p + 4, p - 2, p + 2)); p += 2
    for _ in range(4):                                                # pullback into the 20-EMA
        rows.append((p, p + 1, p - 5, p - 4)); p -= 4
    low = p - 1
    rows.append((p, p + 7, p - 1, p + 6) if trigger_up else (p, p + 1, p - 4, p - 3))
    rows += [(rows[-1][3], rows[-1][3] + 1, rows[-1][3] - 1, rows[-1][3])] * 3
    return mk(rows, start="2024-01-09 08:00"), low


def test_trend_pullback_fires_on_a_with_trend_close_at_the_ema():
    b, low = _pullback_bars()
    f = compute_features(b)
    (s,) = run("trend_pullback", b, f)
    i = s.decision_idx
    assert (i, s.side) == (124, 1) and f["htf15_trend"].iloc[i] > 0 and f["trend30"].iloc[i] > 0
    assert s.stop_ticks == math.floor(low - 0.25 * f["atr14"].iloc[i])               # pullback low - 0.25 ATR
    (m,) = run("trend_pullback", mirror(b))
    assert (m.decision_idx, m.side, m.stop_ticks) == (124, -1, 40000 - s.stop_ticks)
    assert run("trend_pullback", _pullback_bars(trigger_up=False)[0]) == [], "no with-trend trigger bar"
    f2 = f.copy(); f2["htf15_trend"] = -1.0                           # higher timeframe disagrees
    assert run("trend_pullback", b, f2) == []
    f2 = f.copy(); f2["eff30"] = 0.1                                  # inefficient tape: not a trend
    assert run("trend_pullback", b, f2) == []


# ----------------------------------------------------------------------------- null market
CFG0 = ExecConfig(round_trip_cost_cents=0, target_fill_through_ticks=0)


@pytest.mark.parametrize("seed", [1, 2])
@pytest.mark.parametrize("name", NAMES)
def test_null_market_gives_no_edge(name, seed):
    """SYNTHETIC driftless martingale, zero costs: mean P&L must be indistinguishable from zero.
    A strategy that 'wins' here would be using information it cannot have."""
    b, f = synth(60, seed), synth_feats(60, seed)
    res = run_backtest(b, STRATEGIES[name](b, f), CFG0, MES)
    r = np.array([t.pnl_ticks for t in res.trades], dtype=float)
    assert len(r) >= 50, f"{name}: only {len(r)} trades, the check would be meaningless"
    assert abs(r.mean()) < 4 * r.std(ddof=1) / math.sqrt(len(r))


def test_null_market_check_has_power_against_a_leaky_strategy():
    """The same check must FAIL for a deliberately leaky rule (side taken from a FUTURE close)."""
    b, f = synth(60, 1), synth_feats(60, 1)
    et = f["et_minute"].to_numpy()
    sigs = []
    for i in range(0, len(b) - 30, 25):
        fut = int(np.sign(b.c[i + 20] - b.c[i]))                      # LOOK-AHEAD on purpose (test only)
        if fut != 0 and 575 <= et[i] <= 900:
            sigs.append(Signal(i, fut, "LEAKY_TEST_ONLY", int(b.c[i]) - fut * 12))
    res = run_backtest(b, sigs, CFG0, MES)
    r = np.array([t.pnl_ticks for t in res.trades], dtype=float)
    assert len(r) >= 50 and r.mean() > 4 * r.std(ddof=1) / math.sqrt(len(r))
