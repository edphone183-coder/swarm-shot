"""The adaptive learner on SYNTHETIC candidate tables: it must learn a planted pattern, find
nothing in noise, never use the future, and obey its own bookkeeping."""
import numpy as np
import pytest

from mesone.learning import AdaptiveLearner, CandidateTable, LearnerConfig

COST_R = 0.15          # costs as a share of risk, charged on every synthetic trade


def make_table(n_days=320, per_day=24, edge=0.0, seed=0, d=6) -> CandidateTable:
    """Two shapes: a 1:1 shape and a win-often shape (no-skill chances 0.5 and 0.75).

    ``edge`` > 0 plants a real pattern: feature 0 shifts the win chance of both shapes."""
    rng = np.random.default_rng(seed)
    n = n_days * per_day
    day = np.repeat(20200101 + np.arange(n_days), per_day)
    didx = np.arange(n) * 10
    X = rng.normal(size=(n, d))
    X[rng.random((n, d)) < 0.02] = np.nan
    strat = rng.integers(0, 2, size=n)
    pns = np.tile(np.array([0.5, 0.75]), (n, 1))
    gross_rr = (1 - pns) / pns                               # fair odds before costs
    z = np.log(pns / (1 - pns)) + edge * np.nan_to_num(X[:, [0]])
    p_true = 1 / (1 + np.exp(-z))
    win = rng.random((n, 2)) < p_true
    planned = (gross_rr - COST_R) / (1 + COST_R)
    r = np.where(win, planned, -1.0)
    valid = np.ones((n, 2), dtype=bool)
    exit_idx = didx[:, None] + np.array([3, 3])
    return CandidateTable(day=day, decision_idx=didx, strategy=strat, strategies=["a", "b"], geometries=["even", "often"],
                          X=X, feature_names=[f"f{i}" for i in range(d)], valid=valid, y=win.astype(float), r=r,
                          net_cents=r * 1000.0, pre_ticks=np.where(win, gross_rr, -1.0) * 20.0, planned_rr=planned,
                          p_noskill=pns, exit_idx=exit_idx)


def _taken_stats(t, res):
    r = t.r[res.taken_row, res.taken_geom]
    y = t.y[res.taken_row, res.taken_geom]
    return len(r), (float(y.mean()) if len(r) else float("nan")), (float(r.mean()) if len(r) else float("nan"))


def test_learns_a_planted_pattern():
    t = make_table(edge=1.2, seed=1)
    res = AdaptiveLearner(t, LearnerConfig(policy="profit_first")).run()
    n, win_rate, mean_r = _taken_stats(t, res)
    assert n > 300
    assert mean_r > 0.05                                  # profitable after costs
    all_r = float(np.nanmean(t.r))
    assert mean_r > all_r + 0.15                          # and far better than taking everything
    assert res.top_weights["even"][0][0] == "f0"          # it found the feature that matters


def test_finds_nothing_in_noise():
    t = make_table(edge=0.0, seed=2)
    res = AdaptiveLearner(t, LearnerConfig(policy="profit_first")).run()
    n, win_rate, mean_r = _taken_stats(t, res)
    total = int(t.valid[:, 0].sum())
    assert n < 0.25 * total                               # mostly it declines to trade
    if n >= 50:
        assert mean_r < 0.05                              # and what it trades is not profitable


def test_win_rate_first_policy_wins_often_but_pays_for_it():
    t = make_table(edge=0.0, seed=3)
    res = AdaptiveLearner(t, LearnerConfig(policy="win_rate_first", bench_below=-9.0)).run()
    n, win_rate, mean_r = _taken_stats(t, res)
    assert n > 300 and 0.68 < win_rate < 0.82             # the win-often shape, about 75%
    assert mean_r < 0                                     # no skill: it loses its costs
    assert float((res.taken_geom == 1).mean()) > 0.9       # almost always the win-often shape


def test_never_uses_the_future():
    """Scrambling every outcome after day K must not change a single decision up to day K."""
    t = make_table(edge=0.6, seed=4)
    base = AdaptiveLearner(t, LearnerConfig()).run()
    days = np.unique(t.day)
    cut = days[200]
    later = t.day > cut
    rng = np.random.default_rng(99)
    t2 = make_table(edge=0.6, seed=4)
    perm = rng.permutation(np.flatnonzero(later))
    for name in ("y", "r", "net_cents", "pre_ticks"):
        getattr(t2, name)[later] = getattr(t2, name)[perm]
    other = AdaptiveLearner(t2, LearnerConfig()).run()
    keep_a = t.day[base.taken_row] <= cut
    keep_b = t2.day[other.taken_row] <= cut
    assert np.array_equal(base.taken_row[keep_a], other.taken_row[keep_b])
    assert np.array_equal(base.taken_geom[keep_a], other.taken_geom[keep_b])
    assert np.allclose(base.taken_p[keep_a], other.taken_p[keep_b])


def test_burn_in_one_position_and_scolding_books():
    t = make_table(edge=0.8, seed=5)
    cfg = LearnerConfig(burn_in_days=60, scold_factor=2.0)
    res = AdaptiveLearner(t, cfg).run()
    days = np.unique(t.day)
    assert t.day[res.taken_row].min() >= days[60]                           # nothing during burn-in
    exits = t.exit_idx[res.taken_row, res.taken_geom]
    assert np.all(t.decision_idx[res.taken_row][1:] > exits[:-1])           # one position at a time
    r = t.r[res.taken_row, res.taken_geom]
    assert res.praise_count == int((r > 0).sum()) and res.scold_count == int((r <= 0).sum())
    assert res.praise_total_r == pytest.approx(float(r[r > 0].sum()))
    assert res.scold_total_r == pytest.approx(2.0 * float(r[r <= 0].sum()))


def test_a_losing_arm_is_benched():
    t = make_table(edge=0.0, seed=6)
    res = AdaptiveLearner(t, LearnerConfig(policy="win_rate_first", bench_below=-0.05, arm_min_trades=30)).run()
    assert any(e["event"] == "benched" for e in res.bench_events)


def test_config_validation():
    with pytest.raises(ValueError):
        LearnerConfig(policy="yolo")
    with pytest.raises(ValueError):
        LearnerConfig(scold_factor=0.5)


def test_cycle_runner_end_to_end_on_synthetic_market():
    """Plumbing check of the cycle 003 runner on a synthetic (no-edge) market: every table is
    filled, the chosen trades re-simulate to the same result and the independent auditor passes."""
    from mesone.core.synthetic import make_bars
    from mesone.pipeline.context import build_context
    from mesone.pipeline.run_adaptive import run_context

    ctx = build_context(make_bars(days=75, seed=7))
    out = run_context("synthetic", ctx, "synthetic martingale — not market evidence")
    assert out["evaluated_days"] > 0
    assert len(out["frontier"]) == 6 and len(out["benchmarks"]) == 6 and len(out["runs"]) == 5
    for a in out["audit"].values():
        assert a["failed"] == 0 and a["mismatch_with_table"] == 0
    for ev in out["benchmarks"].values():
        if ev["trades"]:
            assert 0.0 <= ev["win_rate"] <= 1.0


def test_multi_day_mode_matches_intraday_when_trades_end_the_same_day():
    """With every trade over before the next day, deferring the lesson to the next morning changes nothing."""
    t = make_table(n_days=200, edge=0.6, seed=4)
    a = AdaptiveLearner(t, LearnerConfig()).run()
    b = AdaptiveLearner(t, LearnerConfig(multi_day=True)).run()
    assert np.array_equal(a.taken_row, b.taken_row) and np.array_equal(a.taken_geom, b.taken_geom)
    assert (a.praise_count, a.scold_count) >= (b.praise_count, b.scold_count)   # the last day's lessons stay pending


def test_multi_day_mode_never_overlaps_and_never_learns_early():
    """Trades that last several days: one position at a time, and a result cannot be used before the trade ends."""
    import dataclasses
    t = make_table(n_days=200, per_day=2, edge=0.6, seed=6)
    long_exit = t.exit_idx + 40                                  # every trade now lasts about twenty days
    t = dataclasses.replace(t, exit_idx=long_exit)
    cfg = LearnerConfig(multi_day=True, burn_in_days=20)
    res = AdaptiveLearner(t, cfg).run()
    assert len(res.taken_row) > 3
    ex = t.exit_idx[res.taken_row, res.taken_geom]
    assert (t.decision_idx[res.taken_row][1:] > ex[:-1]).all()
    old = AdaptiveLearner(t, LearnerConfig(burn_in_days=20)).run()
    assert len(old.taken_row) > len(res.taken_row), "the intraday mode would have stacked positions on this table"
    # flip the outcomes of the final 30 candidates: decisions taken before those trades end must not change
    k = len(t) - 30
    y2, r2 = t.y.copy(), t.r.copy()
    y2[k:] = 1 - y2[k:]; r2[k:] = -r2[k:]
    res2 = AdaptiveLearner(dataclasses.replace(t, y=y2, r=r2), cfg).run()
    horizon = int(t.exit_idx[k:].min())
    early = t.decision_idx[res.taken_row] <= horizon
    early2 = t.decision_idx[res2.taken_row] <= horizon
    assert np.array_equal(res.taken_row[early], res2.taken_row[early2])
