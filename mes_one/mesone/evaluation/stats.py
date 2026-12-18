"""Statistical tools for honest strategy evaluation.

Every function states its formula, its assumptions and its limitations. None of them can
turn a small or re-used sample into strong evidence; they only quantify how weak it is.

References
----------
* Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. JASA 22.
* Politis, D. N. & Romano, J. P. (1994). The stationary bootstrap. JASA 89.
* White, H. (2000). A reality check for data snooping. Econometrica 68.
* Bailey, D. H. & Lopez de Prado, M. (2012). The Sharpe ratio efficient frontier. J. of Risk 15.
* Bailey, D. H. & Lopez de Prado, M. (2014). The deflated Sharpe ratio. J. of Portfolio Management 40.
* Bailey, Borwein, Lopez de Prado & Zhu (2017). The probability of backtest overfitting. J. Comp. Finance 20.
"""
from __future__ import annotations

import itertools
import math
from typing import Any, Callable, Sequence

import numpy as np
from scipy import stats as _sps

EULER_MASCHERONI = 0.5772156649015329

__all__ = [
    "wilson_interval", "stationary_bootstrap_indices", "stationary_bootstrap_ci",
    "probabilistic_sharpe", "expected_max_sharpe", "deflated_sharpe", "min_track_record_length",
    "pbo_cscv", "reality_check", "binomial_test_winrate", "two_proportion_test",
    "required_sample_size", "required_sample_size_two_sample", "expected_max_tstat",
]


# --------------------------------------------------------------------------- proportions
def wilson_interval(wins: int, n: int, confidence: float = 0.95) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion.

    Formula (z = two-sided normal quantile, p = wins / n)::

        centre = (p + z^2 / 2n) / (1 + z^2 / n)
        half   = z * sqrt(p (1 - p) / n + z^2 / 4n^2) / (1 + z^2 / n)

    Assumptions: the ``n`` outcomes are independent draws with one common win probability.
    Limitations: trades from overlapping signals, the same regime, or a re-used data set are
    NOT independent, so the true uncertainty is wider than this interval.
    ``n == 0`` returns the uninformative interval ``(0.0, 1.0)``.
    """
    if isinstance(wins, bool) or isinstance(n, bool):
        raise ValueError("wins and n must be integers, not bool")
    if n < 0 or wins < 0 or wins > n:
        raise ValueError(f"need 0 <= wins <= n, got wins={wins}, n={n}")
    if not (0.0 < confidence < 1.0):
        raise ValueError("confidence must be in (0, 1)")
    if n == 0:
        return 0.0, 1.0
    z = float(_sps.norm.ppf(0.5 + confidence / 2.0))
    p = wins / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / denom
    lo = 0.0 if wins == 0 else max(0.0, centre - half)        # exact at the boundaries (no float residue)
    hi = 1.0 if wins == n else min(1.0, centre + half)
    return lo, hi


def binomial_test_winrate(wins: int, n: int, p0: float, alternative: str = "two-sided") -> dict[str, Any]:
    """Exact binomial test of H0: win probability == ``p0``.

    Returns the exact p-value (``scipy.stats.binomtest``) and the normal-approximation
    z-score ``(p_hat - p0) / sqrt(p0 (1 - p0) / n)``.
    Assumptions: independent trades with a constant win probability. A significant result says
    the win RATE differs from ``p0``; it says nothing about profitability without the payoff.
    """
    if n <= 0 or wins < 0 or wins > n:
        raise ValueError(f"need n > 0 and 0 <= wins <= n, got wins={wins}, n={n}")
    if not (0.0 < p0 < 1.0):
        raise ValueError("p0 must be in (0, 1)")
    res = _sps.binomtest(int(wins), int(n), float(p0), alternative=alternative)
    z = (wins / n - p0) / math.sqrt(p0 * (1.0 - p0) / n)
    return {"wins": int(wins), "n": int(n), "p0": float(p0), "observed": wins / n,
            "p_value": float(res.pvalue), "z": float(z), "alternative": alternative}


def two_proportion_test(wins1: int, n1: int, wins2: int, n2: int) -> dict[str, Any]:
    """Pooled two-proportion z-test of H0: p1 == p2 (two-sided).

    ``z = (p1 - p2) / sqrt(p (1 - p) (1/n1 + 1/n2))`` with pooled ``p = (w1 + w2) / (n1 + n2)``.
    Assumptions: the two samples are INDEPENDENT. Two model versions run on the same sessions
    share most of their trades, which violates this; the test then says little either way and
    a paired comparison on the differing trades would be needed.
    """
    for w, n in ((wins1, n1), (wins2, n2)):
        if n <= 0 or w < 0 or w > n:
            raise ValueError("need n > 0 and 0 <= wins <= n")
    p1, p2 = wins1 / n1, wins2 / n2
    pooled = (wins1 + wins2) / (n1 + n2)
    se = math.sqrt(pooled * (1.0 - pooled) * (1.0 / n1 + 1.0 / n2))
    if se == 0.0:
        return {"p1": p1, "p2": p2, "difference": p2 - p1, "se": 0.0, "z": None, "p_value": None,
                "n1": n1, "n2": n2}
    z = (p2 - p1) / se
    return {"p1": p1, "p2": p2, "difference": p2 - p1, "se": se, "z": z,
            "p_value": float(2.0 * _sps.norm.sf(abs(z))), "n1": int(n1), "n2": int(n2)}


def required_sample_size(p0: float, p1: float, alpha: float = 0.05, power: float = 0.80,
                         two_sided: bool = True) -> int:
    """Independent trades needed for a one-sample test to tell win rate ``p1`` from ``p0``.

    Normal approximation::

        n = ((z_a * sqrt(p0 (1 - p0)) + z_b * sqrt(p1 (1 - p1))) / (p1 - p0))^2

    with ``z_a = Phi^-1(1 - alpha/2)`` (two-sided) or ``Phi^-1(1 - alpha)``, ``z_b = Phi^-1(power)``.
    Assumptions: independent trades, constant win probability. Dependent or re-used trades need more.
    """
    for name, v in (("p0", p0), ("p1", p1), ("alpha", alpha), ("power", power)):
        if not (0.0 < v < 1.0):
            raise ValueError(f"{name} must be in (0, 1)")
    if p0 == p1:
        raise ValueError("p0 and p1 are identical: no sample size can separate them")
    za = float(_sps.norm.ppf(1.0 - alpha / 2.0 if two_sided else 1.0 - alpha))
    zb = float(_sps.norm.ppf(power))
    num = za * math.sqrt(p0 * (1.0 - p0)) + zb * math.sqrt(p1 * (1.0 - p1))
    return int(math.ceil((num / (p1 - p0)) ** 2))


def required_sample_size_two_sample(p1: float, p2: float, alpha: float = 0.05, power: float = 0.80) -> int:
    """Independent trades needed PER SYSTEM to tell two systems' win rates apart (two-sided).

    ``n = (z_a sqrt(2 pbar (1 - pbar)) + z_b sqrt(p1 (1 - p1) + p2 (1 - p2)))^2 / (p1 - p2)^2``,
    ``pbar = (p1 + p2) / 2``. Assumes two independent samples of equal size.
    """
    for name, v in (("p1", p1), ("p2", p2), ("alpha", alpha), ("power", power)):
        if not (0.0 < v < 1.0):
            raise ValueError(f"{name} must be in (0, 1)")
    if p1 == p2:
        raise ValueError("p1 and p2 are identical")
    za = float(_sps.norm.ppf(1.0 - alpha / 2.0))
    zb = float(_sps.norm.ppf(power))
    pbar = 0.5 * (p1 + p2)
    num = za * math.sqrt(2.0 * pbar * (1.0 - pbar)) + zb * math.sqrt(p1 * (1.0 - p1) + p2 * (1.0 - p2))
    return int(math.ceil(num * num / (p1 - p2) ** 2))


# --------------------------------------------------------------------------- bootstrap
def stationary_bootstrap_indices(n: int, n_boot: int, mean_block: float,
                                 rng: np.random.Generator) -> np.ndarray:
    """Index matrix ``[n_boot, n]`` for the Politis-Romano stationary bootstrap (vectorised).

    Each resample starts at a uniformly random position; at every following step it restarts at
    a new uniformly random position with probability ``p = 1 / mean_block`` and otherwise takes
    the next observation (wrapping around the end). Block lengths are therefore geometric with
    mean ``mean_block``; ``mean_block == 1`` is the ordinary i.i.d. bootstrap.
    """
    if n < 1 or n_boot < 1:
        raise ValueError("n and n_boot must be >= 1")
    if not (mean_block >= 1.0):
        raise ValueError("mean_block must be >= 1")
    p = 1.0 / float(mean_block)
    restart = rng.random((n_boot, n)) < p
    restart[:, 0] = True
    starts = rng.integers(0, n, size=(n_boot, n))
    pos = np.arange(n, dtype=np.int64)
    last = np.maximum.accumulate(np.where(restart, pos[None, :], 0), axis=1)   # position of the last restart
    base = np.take_along_axis(starts, last, axis=1)
    return (base + (pos[None, :] - last)) % n


def stationary_bootstrap_ci(daily_values: Sequence[float], stat_fn: Callable[..., Any] = np.mean,
                            n_boot: int = 2000, mean_block: float = 5.0, seed: int = 0,
                            confidence: float = 0.95, vectorized: bool = False) -> dict[str, Any]:
    """Percentile confidence interval for ``stat_fn`` using the stationary bootstrap.

    ``daily_values`` should be one value per TRADING DAY (zero-trade days included), in time
    order. Resampling days in geometric blocks keeps day-to-day dependence of typical length
    ``mean_block``. ``stat_fn`` maps a 1-D array to a float; with ``vectorized=True`` it is
    called once as ``stat_fn(samples, axis=1)`` on the ``[n_boot, n]`` matrix.

    Limitations: (1) a percentile interval is first-order accurate only and under-covers for
    small ``n`` or heavy tails; (2) the bootstrap only re-arranges the days that were observed;
    it cannot represent market regimes missing from the sample; (3) it does not correct for
    selection among many strategies (see ``reality_check`` / ``deflated_sharpe``).
    """
    x = np.asarray(daily_values, dtype=np.float64).ravel()
    n = x.size
    if n < 2:
        return {"estimate": None, "lo": None, "hi": None, "se": None, "n": int(n), "n_boot": 0,
                "mean_block": float(mean_block), "confidence": confidence, "method": "stationary_bootstrap_percentile",
                "reason": "need at least 2 observations"}
    if not np.all(np.isfinite(x)):
        raise ValueError("daily_values contains NaN or inf")
    rng = np.random.default_rng(seed)
    out = np.empty(n_boot, dtype=np.float64)
    chunk = max(1, min(n_boot, 4_000_000 // n))
    done = 0
    while done < n_boot:
        b = min(chunk, n_boot - done)
        samples = x[stationary_bootstrap_indices(n, b, mean_block, rng)]
        if vectorized or stat_fn is np.mean:
            out[done:done + b] = np.asarray(stat_fn(samples, axis=1), dtype=np.float64)
        else:
            out[done:done + b] = [float(stat_fn(row)) for row in samples]
        done += b
    a = (1.0 - confidence) / 2.0
    finite = out[np.isfinite(out)]
    if finite.size == 0:
        lo = hi = se = None
    else:
        lo, hi = (float(v) for v in np.quantile(finite, [a, 1.0 - a]))
        se = float(finite.std(ddof=1)) if finite.size > 1 else None
    est = float(stat_fn(x))
    return {"estimate": est if math.isfinite(est) else None, "lo": lo, "hi": hi, "se": se, "n": int(n),
            "n_boot": int(n_boot), "n_boot_finite": int(finite.size), "mean_block": float(mean_block),
            "confidence": confidence, "method": "stationary_bootstrap_percentile"}


# --------------------------------------------------------------------------- Sharpe inference
def _sr_denominator(sr: float, skew: float, kurt: float) -> float:
    v = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr * sr
    if not (v > 0.0):
        raise ValueError("invalid moments: 1 - skew*SR + (kurt-1)/4*SR^2 must be > 0")
    return math.sqrt(v)


def probabilistic_sharpe(sr: float, n: int, skew: float = 0.0, kurt: float = 3.0,
                         sr_benchmark: float = 0.0) -> float:
    """Probabilistic Sharpe Ratio (Bailey & Lopez de Prado 2012).

    ``PSR(SR*) = Phi( (SR - SR*) * sqrt(n - 1) / sqrt(1 - g3*SR + (g4 - 1)/4 * SR^2) )``

    * ``sr`` and ``sr_benchmark`` are NON-annualised, per observation (per day if ``n`` counts days);
    * ``skew`` = g3, ``kurt`` = g4 is the ordinary (non-excess) kurtosis, 3 for a normal.

    PSR is the probability, under asymptotic normality of the Sharpe estimator, that the true
    Sharpe exceeds ``sr_benchmark``. Assumptions: stationary, serially uncorrelated returns;
    ``n`` large enough for the asymptotics. It does NOT account for multiple testing.
    """
    if n < 2:
        raise ValueError("n must be >= 2")
    for name, v in (("sr", sr), ("skew", skew), ("kurt", kurt), ("sr_benchmark", sr_benchmark)):
        if not math.isfinite(v):
            raise ValueError(f"{name} must be finite")
    return float(_sps.norm.cdf((sr - sr_benchmark) * math.sqrt(n - 1) / _sr_denominator(sr, skew, kurt)))


def expected_max_tstat(n_trials: float) -> float:
    """Expected maximum of ``n_trials`` independent standard normals (the best t-stat found by luck).

    Approximation used by Bailey & Lopez de Prado (2014), g = Euler-Mascheroni constant::

        E[max_N] ~= (1 - g) * Phi^-1(1 - 1/N) + g * Phi^-1(1 - 1/(N e))

    Accurate to a few percent for N >= 5; returns 0 for N == 1. Assumes INDEPENDENT trials;
    correlated variants of one idea behave like fewer effective trials, but undisclosed
    parameter choices behave like more.
    """
    if not (n_trials >= 1):
        raise ValueError("n_trials must be >= 1")
    if n_trials == 1:
        return 0.0
    g = EULER_MASCHERONI
    return float((1.0 - g) * _sps.norm.ppf(1.0 - 1.0 / n_trials) + g * _sps.norm.ppf(1.0 - 1.0 / (n_trials * math.e)))


def expected_max_sharpe(n_trials: float, var_trials_sr: float) -> float:
    """Expected maximum Sharpe among ``n_trials`` zero-edge strategies: ``sqrt(V) * E[max_N]``.

    ``var_trials_sr`` is the cross-sectional variance of the trials' (per-observation) Sharpe
    estimates. If it is unknown, ``1 / (n - 1)`` (the sampling variance of a zero-true-Sharpe
    estimate from ``n`` observations) is the natural null value.
    """
    if not (var_trials_sr >= 0.0) or not math.isfinite(var_trials_sr):
        raise ValueError("var_trials_sr must be finite and >= 0")
    return math.sqrt(var_trials_sr) * expected_max_tstat(n_trials)


def deflated_sharpe(sr: float, n: int, skew: float, kurt: float, n_trials: float,
                    var_trials_sr: float) -> float:
    """Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014).

    ``DSR = PSR(SR0)`` with ``SR0 = sqrt(V) * ((1 - g) Phi^-1(1 - 1/N) + g Phi^-1(1 - 1/(N e)))``,
    the Sharpe the BEST of ``N`` zero-edge trials is expected to show by luck alone.
    DSR is the probability that the true Sharpe is positive after that selection haircut.

    Limitations: ``N`` must count every configuration that was tried (usually unknown and
    under-reported); trials are assumed independent; a high DSR cannot detect look-ahead or
    unrealistic fills in the backtest itself.
    """
    return probabilistic_sharpe(sr, n, skew, kurt, expected_max_sharpe(n_trials, var_trials_sr))


def min_track_record_length(sr: float, skew: float = 0.0, kurt: float = 3.0, sr_benchmark: float = 0.0,
                            confidence: float = 0.95) -> float | None:
    """Minimum Track Record Length (Bailey & Lopez de Prado 2012), in observations.

    ``MinTRL = 1 + (1 - g3*SR + (g4 - 1)/4 * SR^2) * (z_conf / (SR - SR*))^2``

    The number of observations needed for PSR(SR*) to reach ``confidence`` if the observed
    per-observation Sharpe ``sr`` persisted. Returns ``None`` when ``sr <= sr_benchmark``
    (no track record length can then establish out-performance).
    """
    if not (0.0 < confidence < 1.0):
        raise ValueError("confidence must be in (0, 1)")
    if sr <= sr_benchmark:
        return None
    z = float(_sps.norm.ppf(confidence))
    return 1.0 + _sr_denominator(sr, skew, kurt) ** 2 * (z / (sr - sr_benchmark)) ** 2


# --------------------------------------------------------------------------- overfitting
def pbo_cscv(perf_matrix: np.ndarray, n_blocks: int = 10, metric: str = "sharpe") -> dict[str, Any]:
    """Probability of Backtest Overfitting by combinatorially symmetric cross-validation.

    ``perf_matrix`` is ``[T observations x N strategies]`` of per-period P&L (rows aligned in time,
    one column per configuration that was TRIED, including the discarded ones).

    Procedure (Bailey, Borwein, Lopez de Prado & Zhu 2017):
      1. cut the rows into ``S = n_blocks`` (even) contiguous blocks of equal length
         (the last ``T mod S`` rows are dropped);
      2. for each of the ``C(S, S/2)`` ways to pick half the blocks as in-sample (IS), the rest
         is out-of-sample (OOS);
      3. find the IS-best strategy ``n*``, compute its OOS relative rank
         ``w = rank / (N + 1)`` (rank N = best) and the logit ``lambda = ln(w / (1 - w))``;
      4. ``PBO = P(lambda <= 0)``: how often the IS winner lands in the bottom half OOS
         (a logit of exactly 0 counts one half).
    ``metric`` is ``"sharpe"`` (mean / sample std, zero-variance -> 0) or ``"mean"``.

    Interpretation: ~0.5 means selecting the IS winner is no better than picking at random;
    near 0 means IS ranking carries over. Limitations: it judges the SELECTION PROCESS over the
    supplied columns only; leaving out discarded trials makes PBO look better than it is, and
    all blocks come from the same history, so it is not a substitute for unseen data.
    """
    m = np.asarray(perf_matrix, dtype=np.float64)
    if m.ndim != 2:
        raise ValueError("perf_matrix must be 2-D [T x N]")
    if not np.all(np.isfinite(m)):
        raise ValueError("perf_matrix contains NaN or inf")
    t, n = m.shape
    s = int(n_blocks)
    if s < 2 or s % 2:
        raise ValueError("n_blocks must be an even integer >= 2")
    if n < 2:
        raise ValueError("need at least 2 strategies")
    blk = t // s
    if blk < 2:
        raise ValueError("need at least 2 rows per block")
    if metric not in ("sharpe", "mean"):
        raise ValueError("metric must be 'sharpe' or 'mean'")
    used = blk * s
    blocks = m[:used].reshape(s, blk, n)
    bsum = blocks.sum(axis=1)
    bsq = (blocks * blocks).sum(axis=1)
    combos = np.array(list(itertools.combinations(range(s), s // 2)), dtype=np.int64)
    sel = np.zeros((len(combos), s), dtype=np.float64)
    sel[np.arange(len(combos))[:, None], combos] = 1.0
    n_half = blk * (s // 2)

    def perf(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        sm = mask @ bsum
        mean = sm / n_half
        if metric == "mean":
            return mean, mean
        var = np.maximum((mask @ bsq - n_half * mean * mean) / (n_half - 1), 0.0)
        sd = np.sqrt(var)
        with np.errstate(divide="ignore", invalid="ignore"):
            sh = np.where(sd > 1e-12 * (1.0 + np.abs(mean)), mean / sd, 0.0)
        return sh, mean

    is_perf, _ = perf(sel)
    oos_perf, oos_mean = perf(1.0 - sel)
    rows = np.arange(len(combos))
    best = np.argmax(is_perf, axis=1)
    oos_best = oos_perf[rows, best]
    below = (oos_perf < oos_best[:, None]).sum(axis=1)
    ties = (oos_perf == oos_best[:, None]).sum(axis=1) - 1
    rank = below + 0.5 * ties + 1.0                      # 1 = worst ... N = best (average rank on ties)
    w = rank / (n + 1.0)
    logits = np.log(w / (1.0 - w))
    pbo = float(np.mean(logits < 0) + 0.5 * np.mean(logits == 0))
    is_best = is_perf[rows, best]
    slope = None
    if len(rows) > 2 and np.ptp(is_best) > 0:
        slope = float(np.polyfit(is_best, oos_best, 1)[0])
    return {
        "pbo": pbo, "logits": [float(v) for v in logits], "n_combinations": int(len(combos)),
        "n_strategies": int(n), "n_blocks": s, "rows_per_block": int(blk), "rows_used": int(used),
        "rows_dropped": int(t - used), "metric": metric,
        "median_logit": float(np.median(logits)),
        "prob_oos_loss": float(np.mean(oos_mean[rows, best] < 0)),
        "performance_degradation_slope": slope,
        "is_best_counts": [int(c) for c in np.bincount(best, minlength=n)],
    }


def reality_check(candidate_minus_benchmark: np.ndarray, n_boot: int = 2000, mean_block: float = 5.0,
                  seed: int = 0) -> dict[str, Any]:
    """White's (2000) Reality Check for data snooping, with the stationary bootstrap.

    Input ``[T x K]``: per-period performance of each of ``K`` candidate rules MINUS the
    benchmark (a 1-D input is treated as K = 1). H0: no candidate beats the benchmark,
    ``max_k E[f_k] <= 0``.

    Statistic ``V = max_k sqrt(T) * fbar_k``. Bootstrap ``V*_b = max_k sqrt(T) * (fbar*_{k,b} - fbar_k)``
    (re-centred at the sample means, the least-favourable null). The p-value is
    ``(1 + #{V*_b >= V}) / (n_boot + 1)`` (the +1 keeps it valid and never exactly 0).

    Limitations: ALL rules that were tried must be columns -- omitting the losers invalidates
    the test; it is conservative when many candidates are clearly bad (Hansen 2005 SPA is
    sharper); block length is a judgement call; and like every bootstrap it reuses one history.
    """
    f = np.asarray(candidate_minus_benchmark, dtype=np.float64)
    if f.ndim == 1:
        f = f[:, None]
    if f.ndim != 2:
        raise ValueError("input must be [T x K]")
    if not np.all(np.isfinite(f)):
        raise ValueError("input contains NaN or inf")
    t, k = f.shape
    if t < 2:
        raise ValueError("need at least 2 rows")
    rng = np.random.default_rng(seed)
    fbar = f.mean(axis=0)
    root_t = math.sqrt(t)
    v = float(root_t * fbar.max())
    vstar = np.empty(n_boot, dtype=np.float64)
    chunk = max(1, min(n_boot, 8_000_000 // (t * k)))
    done = 0
    while done < n_boot:
        b = min(chunk, n_boot - done)
        idx = stationary_bootstrap_indices(t, b, mean_block, rng)
        means = f[idx].mean(axis=1)                       # [b, K]
        vstar[done:done + b] = root_t * (means - fbar[None, :]).max(axis=1)
        done += b
    p = (1.0 + float(np.sum(vstar >= v))) / (n_boot + 1.0)
    return {"p_value": float(p), "statistic": v, "best_index": int(np.argmax(fbar)),
            "best_mean": float(fbar.max()), "n_obs": int(t), "n_candidates": int(k),
            "n_boot": int(n_boot), "mean_block": float(mean_block),
            "bootstrap_95pct_critical_value": float(np.quantile(vstar, 0.95))}
