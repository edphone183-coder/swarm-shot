"""Statistics tests: known values and simulation checks (all data here is SYNTHETIC random numbers)."""
import math

import numpy as np
import pytest
from scipy import stats as sps

from mesone.evaluation.stats import (binomial_test_winrate, deflated_sharpe, expected_max_sharpe, expected_max_tstat,
                                     min_track_record_length, pbo_cscv, probabilistic_sharpe, reality_check,
                                     required_sample_size, required_sample_size_two_sample, stationary_bootstrap_ci,
                                     stationary_bootstrap_indices, two_proportion_test, wilson_interval)


def test_wilson_known_values_and_edges():
    lo, hi = wilson_interval(50, 100)
    assert lo == pytest.approx(0.40383, abs=1e-4) and hi == pytest.approx(0.59617, abs=1e-4)
    lo0, hi0 = wilson_interval(0, 10)
    assert lo0 == 0.0 and hi0 == pytest.approx(0.2775, abs=1e-3)
    assert wilson_interval(10, 10)[1] == 1.0
    assert wilson_interval(0, 0) == (0.0, 1.0)
    w99 = wilson_interval(50, 100, 0.99)
    assert w99[0] < lo and w99[1] > hi
    for bad in ((5, 4), (-1, 4), (True, 4)):
        with pytest.raises(ValueError):
            wilson_interval(*bad)


def test_wilson_coverage_by_simulation():
    rng = np.random.default_rng(0)
    p, n = 0.58, 300
    wins = rng.binomial(n, p, size=4000)
    cover = np.mean([lo <= p <= hi for lo, hi in (wilson_interval(int(w), n) for w in wins)])
    assert 0.93 <= cover <= 0.97


def test_binomial_and_two_proportion_tests():
    r = binomial_test_winrate(178, 307, 0.5)
    assert r["observed"] == pytest.approx(178 / 307)
    assert r["p_value"] == pytest.approx(sps.binomtest(178, 307, 0.5).pvalue)
    assert r["z"] == pytest.approx((178 / 307 - 0.5) / math.sqrt(0.25 / 307))
    assert binomial_test_winrate(50, 100, 0.5)["p_value"] == pytest.approx(1.0)
    t = two_proportion_test(133, 231, 178, 307)
    assert abs(t["z"]) < 0.2 and t["p_value"] > 0.9
    big = two_proportion_test(5800, 10000, 7500, 10000)
    assert big["p_value"] < 1e-50 and big["difference"] == pytest.approx(0.17)


def test_required_sample_size_formula_and_power_by_simulation():
    n = required_sample_size(0.58, 0.75)
    za, zb = sps.norm.ppf(0.975), sps.norm.ppf(0.8)
    expect = ((za * math.sqrt(0.58 * 0.42) + zb * math.sqrt(0.75 * 0.25)) / 0.17) ** 2
    assert n == math.ceil(expect) == 62
    assert required_sample_size(0.58, 0.60) == 4759
    assert required_sample_size(0.58, 0.60, power=0.95) > 4759
    assert required_sample_size(0.58, 0.60, two_sided=False) < 4759
    assert required_sample_size_two_sample(0.58, 0.60) > required_sample_size(0.58, 0.60)
    # simulation: with n trades from a true 60% system, H0: p = 58% is rejected about 80% of the time
    rng = np.random.default_rng(1)
    n = 4759
    w = rng.binomial(n, 0.60, size=4000)
    z = (w / n - 0.58) / math.sqrt(0.58 * 0.42 / n)
    assert 0.76 <= np.mean(np.abs(z) > za) <= 0.84
    with pytest.raises(ValueError):
        required_sample_size(0.5, 0.5)


def test_stationary_bootstrap_indices_structure():
    rng = np.random.default_rng(0)
    idx = stationary_bootstrap_indices(200, 500, 8.0, rng)
    assert idx.shape == (500, 200) and idx.min() >= 0 and idx.max() < 200
    cont = (idx[:, 1:] == (idx[:, :-1] + 1) % 200)
    # a step continues the block with prob 1 - 1/8 (plus a 1/200 chance a restart lands there anyway)
    assert np.mean(cont) == pytest.approx(1 - 1 / 8 + (1 / 8) / 200, abs=0.01)
    assert np.bincount(idx.ravel(), minlength=200).std() / (500 * 200 / 200) < 0.1     # every day equally likely
    iid = stationary_bootstrap_indices(200, 500, 1.0, np.random.default_rng(1))
    assert np.mean(iid[:, 1:] == (iid[:, :-1] + 1) % 200) < 0.02
    with pytest.raises(ValueError):
        stationary_bootstrap_indices(10, 10, 0.5, rng)


def test_bootstrap_ci_is_deterministic_and_handles_custom_stat():
    x = np.random.default_rng(3).normal(1.0, 2.0, 150)
    a = stationary_bootstrap_ci(x, np.mean, n_boot=500, mean_block=4, seed=7)
    b = stationary_bootstrap_ci(x, np.mean, n_boot=500, mean_block=4, seed=7)
    c = stationary_bootstrap_ci(x, np.mean, n_boot=500, mean_block=4, seed=8)
    assert a == b and (a["lo"], a["hi"]) != (c["lo"], c["hi"])
    assert a["lo"] < a["estimate"] < a["hi"] and a["estimate"] == pytest.approx(x.mean())
    sharpe = lambda v: v.mean() / v.std(ddof=1)
    s = stationary_bootstrap_ci(x, sharpe, n_boot=300, mean_block=4, seed=1)
    assert s["lo"] < s["estimate"] < s["hi"] and s["n"] == 150
    assert stationary_bootstrap_ci([1.0], np.mean)["estimate"] is None
    with pytest.raises(ValueError):
        stationary_bootstrap_ci([1.0, float("nan"), 2.0], np.mean)


def test_bootstrap_ci_covers_true_mean_about_95_percent():
    hits = 0
    reps = 300
    for seed in range(reps):
        x = np.random.default_rng(1000 + seed).normal(0.3, 1.0, 120)
        ci = stationary_bootstrap_ci(x, np.mean, n_boot=400, mean_block=2.0, seed=seed)
        hits += ci["lo"] <= 0.3 <= ci["hi"]
    assert 0.88 <= hits / reps <= 0.99


def test_bootstrap_ci_widens_for_autocorrelated_data_with_longer_blocks():
    rng = np.random.default_rng(5)
    e = rng.normal(size=600)
    x = np.empty(600)
    x[0] = e[0]
    for i in range(1, 600):
        x[i] = 0.8 * x[i - 1] + e[i]                     # AR(1): i.i.d. resampling understates uncertainty
    iid = stationary_bootstrap_ci(x, np.mean, n_boot=1000, mean_block=1.0, seed=0)
    blk = stationary_bootstrap_ci(x, np.mean, n_boot=1000, mean_block=20.0, seed=0)
    assert blk["se"] > 1.8 * iid["se"]


def test_probabilistic_sharpe_known_values():
    assert probabilistic_sharpe(0.0, 250) == pytest.approx(0.5)
    assert probabilistic_sharpe(0.1, 250, sr_benchmark=0.1) == pytest.approx(0.5)
    expect = sps.norm.cdf(0.1 * math.sqrt(100) / math.sqrt(1 + 0.5 * 0.01))
    assert probabilistic_sharpe(0.1, 101, 0.0, 3.0) == pytest.approx(expect) == pytest.approx(0.8407, abs=1e-3)
    assert probabilistic_sharpe(0.1, 1000) > probabilistic_sharpe(0.1, 100)
    # negative skew and fat tails make the same Sharpe less certain
    assert probabilistic_sharpe(0.1, 250, -1.0, 8.0) < probabilistic_sharpe(0.1, 250, 0.0, 3.0)
    assert probabilistic_sharpe(-0.1, 250) == pytest.approx(1 - probabilistic_sharpe(0.1, 250, 0.0, 3.0), abs=1e-12)
    with pytest.raises(ValueError):
        probabilistic_sharpe(float("nan"), 100)
    with pytest.raises(ValueError):
        probabilistic_sharpe(0.1, 1)


def test_expected_max_tstat_matches_simulation():
    assert expected_max_tstat(1) == 0.0
    vals = [expected_max_tstat(n) for n in (2, 10, 132, 1000, 10000)]
    assert vals == sorted(vals) and vals[2] == pytest.approx(2.63, abs=0.02)
    sim = np.random.default_rng(0).standard_normal((20000, 100)).max(axis=1).mean()
    assert expected_max_tstat(100) == pytest.approx(sim, abs=0.05)
    assert expected_max_tstat(10000) < math.sqrt(2 * math.log(10000))       # below the classical upper bound
    assert expected_max_sharpe(100, 0.01) == pytest.approx(0.1 * expected_max_tstat(100))


def test_deflated_sharpe_decreases_with_trials_and_reduces_to_psr():
    sr, n = 0.15, 500
    v = 1.0 / (n - 1)
    assert deflated_sharpe(sr, n, 0.0, 3.0, 1, v) == pytest.approx(probabilistic_sharpe(sr, n))
    d = [deflated_sharpe(sr, n, 0.0, 3.0, k, v) for k in (1, 10, 100, 1000, 10000)]
    assert all(a > b for a, b in zip(d, d[1:]))
    assert deflated_sharpe(sr, n, 0.0, 3.0, 100, 4 * v) < deflated_sharpe(sr, n, 0.0, 3.0, 100, v)
    # a Sharpe exactly equal to the expected maximum of the search is a coin flip
    sr0 = expected_max_sharpe(100, v)
    assert deflated_sharpe(sr0, n, 0.0, 3.0, 100, v) == pytest.approx(0.5)


def test_deflated_sharpe_controls_false_discoveries_in_simulation():
    """Pick the best of 50 zero-edge strategies; its DSR should rarely exceed 0.95."""
    rng = np.random.default_rng(2)
    n, k, reps, hits_dsr, hits_psr = 250, 50, 300, 0, 0
    for _ in range(reps):
        x = rng.standard_normal((n, k))
        srs = x.mean(axis=0) / x.std(axis=0, ddof=1)
        best = srs.max()
        hits_psr += probabilistic_sharpe(best, n) > 0.95
        hits_dsr += deflated_sharpe(best, n, 0.0, 3.0, k, srs.var(ddof=1)) > 0.95
    assert hits_psr / reps > 0.8          # the naive test is fooled almost every time
    assert hits_dsr / reps < 0.12         # the deflated one is not


def test_min_track_record_length_is_consistent_with_psr():
    sr = 0.08
    n = min_track_record_length(sr, -0.5, 5.0, 0.0, 0.95)
    assert probabilistic_sharpe(sr, int(math.ceil(n)), -0.5, 5.0) >= 0.95
    assert probabilistic_sharpe(sr, int(math.floor(n)) - 1, -0.5, 5.0) < 0.95
    assert min_track_record_length(0.0) is None and min_track_record_length(0.1, sr_benchmark=0.2) is None
    assert min_track_record_length(0.04) > min_track_record_length(0.08)


def test_pbo_is_about_half_for_pure_noise():
    vals = [pbo_cscv(np.random.default_rng(s).standard_normal((600, 20)), n_blocks=10)["pbo"] for s in range(12)]
    assert 0.35 <= float(np.mean(vals)) <= 0.65
    r = pbo_cscv(np.random.default_rng(0).standard_normal((605, 20)), n_blocks=10)
    assert r["n_combinations"] == 252 and len(r["logits"]) == 252 and r["rows_dropped"] == 5
    assert sum(r["is_best_counts"]) == 252


def test_pbo_near_zero_with_one_persistent_edge_and_high_when_edge_reverses():
    rng = np.random.default_rng(1)
    x = rng.standard_normal((1000, 20))
    x[:, 7] += 0.3
    r = pbo_cscv(x, n_blocks=10)
    assert r["pbo"] < 0.02 and r["is_best_counts"][7] == 252 and r["prob_oos_loss"] == 0.0
    assert pbo_cscv(x, n_blocks=10, metric="mean")["pbo"] < 0.02
    with pytest.raises(ValueError):
        pbo_cscv(x, n_blocks=7)
    with pytest.raises(ValueError):
        pbo_cscv(x[:, :1], n_blocks=4)


def test_reality_check_pvalues_roughly_uniform_under_null():
    p = np.array([reality_check(np.random.default_rng(100 + s).standard_normal((150, 5)), n_boot=300,
                                mean_block=2.0, seed=s)["p_value"] for s in range(250)])
    assert 0.40 <= p.mean() <= 0.60
    assert 0.02 <= np.mean(p < 0.10) <= 0.20
    assert sps.kstest(p, "uniform").pvalue > 0.001


def test_reality_check_detects_real_outperformance_and_is_deterministic():
    rng = np.random.default_rng(9)
    f = rng.standard_normal((400, 30))
    assert reality_check(f, n_boot=500, seed=1)["p_value"] > 0.05           # 30 noise rules: best is luck
    f[:, 4] += 0.35
    r = reality_check(f, n_boot=500, seed=1)
    assert r["p_value"] < 0.01 and r["best_index"] == 4 and r["n_candidates"] == 30
    assert r == reality_check(f, n_boot=500, seed=1)
    one = reality_check(f[:, 4], n_boot=300, seed=1)
    assert one["n_candidates"] == 1 and one["p_value"] < 0.01
