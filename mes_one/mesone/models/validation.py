"""Chronological validation of the trade-quality model: walk-forward probabilities, the
expected-R model, nested gate-threshold selection and out-of-fold permutation importance.

Everything reported here is OUT-OF-FOLD: every number is computed on rows the corresponding
model never saw, from days strictly after (walk-forward) its training days plus an embargo.
The default answer is "no detectable skill"; a positive verdict needs the day-block bootstrap
CI of the pooled AUC to exclude 0.5 AND a positive Brier skill score against the causal
(training-fold) base-rate forecast. NOTE: the 95% interval is per model. Trying several models
or feature sets and reporting the best one inflates the false-positive rate; that
multiple-testing correction belongs to the evaluation module (deflated statistics, PBO).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable, Sequence

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from .estimators import (DEFAULT_ALPHA_GRID, DEFAULT_C_GRID, MODEL_KINDS, CalibratedTradeModel, RidgeRModel,
                         fit_r_model, fit_trade_model, to_matrix)
from .metrics import (EPS, auc_score, auc_within_groups, bootstrap_auc, bootstrap_ratio, brier_score, day_block_counts, day_sums,
                      expected_calibration_error, log_loss_score, percentile_ci, reliability_table)
from .splits import DaySplit, purge_unresolved, purged_kfold_days, walk_forward_day_splits

NO_SKILL = "no detectable skill"
SKILL = "skill detected"


# ------------------------------------------------------------------------------ plumbing
def _check_inputs(X, y, r, day) -> tuple[np.ndarray, list[str], np.ndarray | None, np.ndarray | None, np.ndarray]:
    A, names = to_matrix(X)
    n = A.shape[0]
    if day is None:
        raise ValueError("day (trading-day label per row) is required: validation is chronological by day")
    day = np.asarray(day)
    yy = None if y is None else np.asarray(y).astype(np.int64)
    rr = None if r is None else np.asarray(r, dtype=np.float64)
    for name, v in (("y", yy), ("r", rr), ("day", day)):
        if v is not None and v.shape != (n,):
            raise ValueError(f"{name} must have shape ({n},), got {v.shape}")
    if yy is not None and np.any((yy != 0) & (yy != 1)):
        raise ValueError("y must be binary 0/1")
    if rr is not None and not np.all(np.isfinite(rr)):
        raise ValueError("r contains non-finite values")
    return A, names, yy, rr, day


def make_splits(day: np.ndarray, n_splits: int, embargo_days: int, min_train_days: int,
                splitter: str | Sequence[DaySplit] = "expanding") -> list[DaySplit]:
    if not isinstance(splitter, str):
        return list(splitter)
    if splitter == "expanding":
        return walk_forward_day_splits(day, n_splits, embargo_days, min_train_days)
    if splitter == "purged_kfold":
        return purged_kfold_days(day, n_splits, embargo_days)
    raise ValueError("splitter must be 'expanding', 'purged_kfold' or a list of DaySplit")


def _stats(y: np.ndarray, r: np.ndarray, mask: np.ndarray) -> dict[str, float]:
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "win_rate": math.nan, "total_r": 0.0, "mean_r": math.nan}
    return {"n": n, "win_rate": float(y[mask].mean()), "total_r": float(r[mask].sum()),
            "mean_r": float(r[mask].mean())}


# --------------------------------------------------------------------------- walk-forward
@dataclass
class WalkForwardResult:
    """Out-of-fold evaluation of one trade-quality model.

    ``oof_proba[i]`` is the calibrated P(net win) for input row ``i`` from the single fold whose
    test block contains it (NaN for rows never tested, e.g. the initial training window).
    """
    model: str
    oof_proba: np.ndarray               # float, aligned to input rows, NaN = never tested
    oof_baseline: np.ndarray            # training-fold base rate used as the causal reference forecast
    fold_id: np.ndarray                 # int, -1 = never tested
    tested: np.ndarray                  # bool
    folds: list[dict[str, Any]]         # per-fold metrics and fit info
    pooled: dict[str, Any]              # pooled OOF metrics incl. AUC CI and Brier skill
    reliability: pd.DataFrame           # quantile-binned reliability table (Wilson intervals)
    verdict: str                        # exactly "no detectable skill" or "skill detected"
    has_skill: bool
    verdict_detail: str
    feature_names: list[str]
    params: dict[str, Any]
    splits: list[DaySplit] = field(repr=False, default_factory=list)
    models: list[CalibratedTradeModel] | None = field(repr=False, default=None)

    def to_dict(self) -> dict[str, Any]:
        """JSON-serialisable summary (no arrays, no fitted models)."""
        return {"model": self.model, "verdict": self.verdict, "has_skill": self.has_skill,
                "verdict_detail": self.verdict_detail, "pooled": _jsonable(self.pooled),
                "folds": _jsonable(self.folds), "reliability": _jsonable(self.reliability.to_dict("records")),
                "feature_names": list(self.feature_names), "params": _jsonable(self.params),
                "n_rows": int(self.oof_proba.size), "n_tested": int(self.tested.sum())}


def _jsonable(o: Any) -> Any:
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return [_jsonable(v) for v in o.tolist()]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (float, np.floating)):
        f = float(o)
        return f if math.isfinite(f) else None
    return o


def walk_forward(X, y, r, day, model: str = "logit", n_splits: int = 5, embargo_days: int = 1,
                 min_train_days: int = 20, *, calibration: str = "sigmoid", calib_fraction: float = 0.25,
                 max_features: int | str | None = "auto", c_grid: Sequence[float] = DEFAULT_C_GRID,
                 inner_splits: int = 3, gbm_params: dict[str, Any] | None = None, refit_full: bool = False,
                 splitter: str | Sequence[DaySplit] = "expanding", label_end_day: np.ndarray | None = None,
                 n_bins: int = 5, n_boot: int = 1000, conf: float = 0.95, seed: int = 0,
                 return_models: bool = False, min_test_days_for_verdict: int = 10,
                 min_test_trades_for_verdict: int = 100) -> WalkForwardResult:
    """Chronological out-of-fold evaluation of a trade-quality model.

    Parameters
    ----------
    X, y, r, day : as returned by ``build_dataset`` (``r`` may be ``None``; it only adds the
        realised-R column to the reliability table). Row order is irrelevant: folds are defined by
        ``day`` labels only, all rows of a day stay together and nothing is shuffled.
    model : ``"baserate"`` | ``"logit"`` | ``"gbm"`` | ``"ensemble"``.
    n_splits, embargo_days, min_train_days : expanding-window walk-forward geometry, see
        ``walk_forward_day_splits``. ``splitter="purged_kfold"`` switches to ``purged_kfold_days``
        (``min_train_days`` is then ignored); a pre-built list of ``DaySplit`` is also accepted.
    label_end_day : optional exit trading day per row (``Dataset.label_end_day``); training rows
        whose outcome was not yet known at the start of the test block are purged.

    Per fold, ``fit_trade_model`` is called on the training rows only: imputation, screening,
    scaling, hyper-parameter choice and calibration are all fitted inside the training fold.
    """
    A, names, yy, rr, day = _check_inputs(X, y, r, day)
    if yy is None:
        raise ValueError("y is required")
    if model not in MODEL_KINDS:
        raise ValueError(f"model must be one of {MODEL_KINDS}, got {model!r}")
    splits = make_splits(day, n_splits, embargo_days, min_train_days, splitter)
    n = yy.size
    oof = np.full(n, np.nan)
    base = np.full(n, np.nan)
    fold_id = np.full(n, -1, dtype=np.int64)
    folds: list[dict[str, Any]] = []
    models: list[CalibratedTradeModel] = []
    for sp in splits:
        tr = purge_unresolved(sp, day, label_end_day)
        te = sp.test_idx
        if np.any(fold_id[te] >= 0):
            raise ValueError("splits overlap: a row would be tested twice")
        if tr.size == 0:
            raise ValueError(f"fold {sp.fold} has an empty training set")
        m = _fit_on(A, yy, day, tr, names, model, calibration, calib_fraction, embargo_days, max_features, c_grid,
                    inner_splits, gbm_params, refit_full, seed)
        p = m.predict_proba(A[te])
        b = float(yy[tr].mean())
        oof[te], base[te], fold_id[te] = p, b, sp.fold
        yt = yy[te]
        bs, bs_ref = brier_score(yt, p), brier_score(yt, np.full(te.size, b))
        folds.append({
            "fold": sp.fold, "n_train": int(tr.size), "n_test": int(te.size),
            "train_day_first": int(sp.train_days[0]), "train_day_last": int(sp.train_days[-1]),
            "test_day_first": int(sp.test_days[0]), "test_day_last": int(sp.test_days[-1]),
            "n_train_days": int(len(sp.train_days)), "n_test_days": int(len(sp.test_days)),
            "base_rate_train": b, "base_rate_test": float(yt.mean()) if te.size else math.nan,
            "brier": bs, "brier_baseline": bs_ref,
            "brier_skill": (1.0 - bs / bs_ref) if te.size and bs_ref > 0 else math.nan,
            "log_loss": log_loss_score(yt, p), "auc": auc_score(yt, p),
            "calibration": m.info.get("calibration"), "C": m.info.get("C"),
            "n_features_kept": m.info.get("n_features_kept"), "fallback": m.info.get("fallback"),
        })
        if return_models:
            models.append(m)

    tested = fold_id >= 0
    yt, pt, bt, dt = yy[tested], oof[tested], base[tested], day[tested]
    pooled: dict[str, Any] = {"n": int(tested.sum()), "n_days": int(len(np.unique(dt))), "n_folds": len(splits),
                              "conf": conf, "n_boot": n_boot}
    table = reliability_table(pt, yt, n_bins, None if rr is None else rr[tested], conf)
    if pt.size:
        auc = auc_score(yt, pt)
        lo, hi = bootstrap_auc(yt, pt, dt, n_boot, seed, conf)
        ft = fold_id[tested]
        wlo, whi = bootstrap_auc(yt, pt, dt, n_boot, seed, conf, groups=ft)
        bs, bs_ref = brier_score(yt, pt), brier_score(yt, bt)
        counts, inv = day_block_counts(dt, n_boot, seed + 1)
        mdays = counts.shape[1]
        se, se_ref = day_sums((pt - yt) ** 2, inv, mdays), day_sums((bt - yt) ** 2, inv, mdays)
        bss_lo, bss_hi = percentile_ci(1.0 - bootstrap_ratio(se, se_ref, counts), conf)
        pooled.update({
            "base_rate": float(yt.mean()), "auc": auc, "auc_ci_low": lo, "auc_ci_high": hi,
            "auc_fold_mean": float(np.nanmean([f["auc"] for f in folds])) if folds else math.nan,
            "auc_within_fold": auc_within_groups(yt, pt, ft),
            "auc_within_fold_ci_low": wlo, "auc_within_fold_ci_high": whi,
            "brier": bs, "brier_baseline": bs_ref, "brier_skill": (1.0 - bs / bs_ref) if bs_ref > 0 else math.nan,
            "brier_skill_ci_low": bss_lo, "brier_skill_ci_high": bss_hi,
            "log_loss": log_loss_score(yt, pt), "log_loss_baseline": log_loss_score(yt, bt),
            "ece": expected_calibration_error(table),
        })
    has_skill, detail = _verdict(pooled, min_test_days_for_verdict, min_test_trades_for_verdict)
    params = {"model": model, "n_splits": len(splits), "embargo_days": embargo_days,
              "min_train_days": min_train_days, "calibration": calibration, "calib_fraction": calib_fraction,
              "max_features": max_features, "c_grid": list(c_grid), "inner_splits": inner_splits,
              "gbm_params": gbm_params, "refit_full": refit_full,
              "splitter": splitter if isinstance(splitter, str) else "custom", "seed": seed}
    return WalkForwardResult(model, oof, base, fold_id, tested, folds, pooled, table,
                             SKILL if has_skill else NO_SKILL, has_skill, detail, names, params, splits,
                             models if return_models else None)


def _fit_on(A, yy, day, tr, names, model, calibration, calib_fraction, embargo_days, max_features, c_grid,
            inner_splits, gbm_params, refit_full, seed) -> CalibratedTradeModel:
    m = fit_trade_model(A[tr], yy[tr], day[tr], model, calibration=calibration, calib_fraction=calib_fraction,
                        embargo_days=embargo_days, max_features=max_features, c_grid=c_grid,
                        inner_splits=inner_splits, gbm_params=gbm_params, refit_full=refit_full, seed=seed)
    m.feature_names = list(names)
    return m


def _verdict(pooled: dict[str, Any], min_days: int, min_trades: int) -> tuple[bool, str]:
    n, nd = pooled.get("n", 0), pooled.get("n_days", 0)
    if n == 0:
        return False, "no out-of-fold predictions"
    auc, lo, hi, bss = pooled["auc"], pooled["auc_ci_low"], pooled["auc_ci_high"], pooled["brier_skill"]
    nums = (f"pooled OOF AUC {auc:.3f} (95% day-block CI {lo:.3f} to {hi:.3f}), Brier skill vs training "
            f"base rate {bss:+.4f}, {n} trades over {nd} test days")
    if n < min_trades or nd < min_days:
        return False, f"insufficient out-of-fold sample (need >= {min_trades} trades and >= {min_days} days): {nums}"
    ok = bool(np.isfinite(lo) and lo > 0.5 and np.isfinite(bss) and bss > 0.0)
    if ok:
        return True, f"AUC interval excludes 0.5 and Brier skill is positive: {nums}"
    why = []
    if not (np.isfinite(lo) and lo > 0.5):
        why.append("AUC interval includes 0.5")
    if not (np.isfinite(bss) and bss > 0.0):
        why.append("no Brier improvement over the base rate")
    return False, f"{' and '.join(why)}: {nums}"


# ------------------------------------------------------------------------ expected R model
@dataclass
class RWalkForwardResult:
    oof_pred: np.ndarray                # out-of-fold predicted R, NaN = never tested
    oof_baseline: np.ndarray            # training-fold mean R (causal reference)
    fold_id: np.ndarray
    tested: np.ndarray
    folds: list[dict[str, Any]]
    pooled: dict[str, Any]              # corr / spearman / r2_vs_train_mean (+ bootstrap CI of corr)
    terciles: dict[str, Any]            # top vs bottom predicted-R tercile: n, mean_r, total_r, diff + CI
    verdict: str
    has_skill: bool
    feature_names: list[str]
    params: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"verdict": self.verdict, "has_skill": self.has_skill, "pooled": _jsonable(self.pooled),
                "terciles": _jsonable(self.terciles), "folds": _jsonable(self.folds),
                "feature_names": list(self.feature_names), "params": _jsonable(self.params)}


def walk_forward_r(X, r, day, n_splits: int = 5, embargo_days: int = 1, min_train_days: int = 20, *,
                   alphas: Sequence[float] = DEFAULT_ALPHA_GRID, max_features: int | str | None = "auto",
                   inner_splits: int = 3, splitter: str | Sequence[DaySplit] = "expanding",
                   label_end_day: np.ndarray | None = None, n_boot: int = 1000, conf: float = 0.95,
                   seed: int = 0) -> RWalkForwardResult:
    """Ridge expected-R model evaluated in the same walk-forward frame as ``walk_forward``.

    Reports the out-of-fold correlation between predicted and realised R (with a day-block
    bootstrap CI) and whether the top predicted-R tercile actually out-earned the bottom
    tercile (difference in mean realised R, with n per tercile and a day-block bootstrap CI).
    Terciles are cut on the pooled out-of-fold predictions (an evaluation device only).
    """
    A, names, _, rr, day = _check_inputs(X, None, r, day)
    if rr is None:
        raise ValueError("r is required")
    splits = make_splits(day, n_splits, embargo_days, min_train_days, splitter)
    n = rr.size
    oof = np.full(n, np.nan)
    base = np.full(n, np.nan)
    fold_id = np.full(n, -1, dtype=np.int64)
    folds: list[dict[str, Any]] = []
    for sp in splits:
        tr, te = purge_unresolved(sp, day, label_end_day), sp.test_idx
        m = fit_r_model(A[tr], rr[tr], day[tr], alphas=alphas, embargo_days=embargo_days,
                        max_features=max_features, inner_splits=inner_splits)
        p = m.predict(A[te])
        oof[te], base[te], fold_id[te] = p, float(rr[tr].mean()), sp.fold
        folds.append({"fold": sp.fold, "n_train": int(tr.size), "n_test": int(te.size),
                      "alpha": m.info.get("alpha"), "n_features_kept": m.info.get("n_features_kept"),
                      "corr": _corr(p, rr[te]), "mse": float(np.mean((p - rr[te]) ** 2)) if te.size else math.nan,
                      "mse_baseline": float(np.mean((rr[tr].mean() - rr[te]) ** 2)) if te.size else math.nan})
    tested = fold_id >= 0
    pt, rt, bt, dt = oof[tested], rr[tested], base[tested], day[tested]
    pooled: dict[str, Any] = {"n": int(tested.sum()), "n_days": int(len(np.unique(dt))), "conf": conf}
    terc: dict[str, Any] = {"available": False}
    has_skill = False
    if pt.size >= 6:
        counts, inv = day_block_counts(dt, n_boot, seed)
        m = counts.shape[1]
        W = counts[:, inv]
        pooled["corr"] = _corr(pt, rt)
        pooled["corr_ci_low"], pooled["corr_ci_high"] = percentile_ci(_weighted_corr(W, pt, rt), conf)
        sp_ = spearmanr(pt, rt).statistic if np.ptp(pt) > 0 and np.ptp(rt) > 0 else math.nan
        pooled["spearman"] = float(sp_)
        mse, mse0 = float(np.mean((pt - rt) ** 2)), float(np.mean((bt - rt) ** 2))
        pooled.update(mse=mse, mse_baseline=mse0, r2_vs_train_mean=(1.0 - mse / mse0) if mse0 > 0 else math.nan)
        q1, q2 = np.quantile(pt, [1 / 3, 2 / 3])
        if q2 > q1:
            bot, top = pt <= q1, pt >= q2
            diff = float(rt[top].mean() - rt[bot].mean())
            num_t, den_t = day_sums(rt * top, inv, m), day_sums(top, inv, m)
            num_b, den_b = day_sums(rt * bot, inv, m), day_sums(bot, inv, m)
            reps = bootstrap_ratio(num_t, den_t, counts) - bootstrap_ratio(num_b, den_b, counts)
            lo, hi = percentile_ci(reps, conf)
            terc = {"available": True,
                    "top": {"n": int(top.sum()), "mean_r": float(rt[top].mean()), "total_r": float(rt[top].sum())},
                    "bottom": {"n": int(bot.sum()), "mean_r": float(rt[bot].mean()), "total_r": float(rt[bot].sum())},
                    "diff_mean_r": diff, "diff_ci_low": lo, "diff_ci_high": hi,
                    "top_beat_bottom": bool(diff > 0),
                    "distinguishable": bool(np.isfinite(lo) and lo > 0)}
            has_skill = bool(terc["distinguishable"] and pooled["corr"] > 0)
    params = {"n_splits": len(splits), "embargo_days": embargo_days, "min_train_days": min_train_days,
              "alphas": list(alphas), "max_features": max_features, "inner_splits": inner_splits, "seed": seed}
    return RWalkForwardResult(oof, base, fold_id, tested, folds, pooled, terc, SKILL if has_skill else NO_SKILL,
                              has_skill, names, params)


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    if a.size < 3 or np.ptp(a) == 0 or np.ptp(b) == 0:
        return math.nan
    return float(np.corrcoef(a, b)[0, 1])


def _weighted_corr(W: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    sw = W.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        ma, mb = (W @ a) / sw, (W @ b) / sw
        cov = (W @ (a * b)) / sw - ma * mb
        va = (W @ (a * a)) / sw - ma ** 2
        vb = (W @ (b * b)) / sw - mb ** 2
        return cov / np.sqrt(va * vb)


# -------------------------------------------------------------------------- nested gate
@dataclass
class GateResult:
    mask: np.ndarray                    # bool, aligned to input rows: True = out-of-sample AND kept by the gate
    tested: np.ndarray                  # bool: row belongs to an outer test fold
    score: np.ndarray                   # out-of-sample score (probability or predicted R), NaN = never tested
    thresholds: list[dict[str, Any]]    # per outer fold: chosen threshold and how it was chosen
    ungated: dict[str, float]           # n, win_rate, total_r, mean_r over all tested rows
    gated: dict[str, float]             # same over tested & kept rows
    keep_fraction: float
    diff_total_r: float                 # gated total R - ungated total R  (= minus the R of rejected trades)
    diff_total_r_ci: tuple[float, float]
    selection_r: float                  # gated total R - keep_fraction * ungated total R (vs a random gate)
    selection_r_ci: tuple[float, float]
    diff_mean_r: float
    diff_mean_r_ci: tuple[float, float]
    improvement_distinguishable: bool   # CI of diff_total_r lies above zero
    selection_distinguishable: bool     # CI of selection_r lies above zero
    verdict: str
    params: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        d = {k: getattr(self, k) for k in ("thresholds", "ungated", "gated", "keep_fraction", "diff_total_r",
                                           "diff_total_r_ci", "selection_r", "selection_r_ci", "diff_mean_r",
                                           "diff_mean_r_ci", "improvement_distinguishable",
                                           "selection_distinguishable", "verdict", "params")}
        d["n_rows"], d["n_tested"], d["n_kept"] = int(self.mask.size), int(self.tested.sum()), int(self.mask.sum())
        return _jsonable(d)


def choose_threshold(score: np.ndarray, r: np.ndarray, min_keep_fraction: float = 0.3,
                     step: float = 0.05) -> dict[str, Any]:
    """Threshold on ``score`` maximising total R of the kept trades, on a coarse quantile grid.

    Candidates are score quantiles ``0, step, 2*step, ...`` up to ``1 - min_keep_fraction`` (so at
    least ``min_keep_fraction`` of the trades is always kept); quantile 0 means "keep everything"
    (threshold ``-inf``). Ties go to the candidate that keeps MORE trades, so the gate only
    rejects when rejecting looked strictly better. The grid is deliberately coarse: an exhaustive
    search over every score value mostly fits noise in a few hundred trades.
    """
    score = np.asarray(score, dtype=np.float64)
    r = np.asarray(r, dtype=np.float64)
    best = {"threshold": -math.inf, "keep_quantile": 0.0, "total_r_kept": float(r.sum()),
            "total_r_all": float(r.sum()), "n": int(r.size), "n_kept": int(r.size)}
    if r.size == 0:
        return best
    need = math.ceil(min_keep_fraction * r.size)
    for q in np.arange(step, 1.0 - min_keep_fraction + 1e-9, step):
        t = float(np.quantile(score, q))
        kept = score >= t
        if int(kept.sum()) < need:
            continue
        tot = float(r[kept].sum())
        if tot > best["total_r_kept"] + 1e-12:
            best.update(threshold=t, keep_quantile=float(q), total_r_kept=tot, n_kept=int(kept.sum()))
    return best


def select_threshold_nested(X, y, r, day, model: str = "logit", n_splits: int = 5, embargo_days: int = 1,
                            min_train_days: int = 20, *, score: str = "proba", min_keep_fraction: float = 0.3,
                            inner_splits: int = 3, inner_min_train_days: int | None = None,
                            threshold_step: float = 0.05, splitter: str | Sequence[DaySplit] = "expanding",
                            label_end_day: np.ndarray | None = None, n_boot: int = 1000, conf: float = 0.95,
                            seed: int = 0, **model_kwargs: Any) -> GateResult:
    """Nested, leak-free selection of the gate threshold.

    For every OUTER fold:
      1. inside the outer TRAINING fold only, an inner chronological walk-forward produces
         out-of-fold scores for the later part of that training fold;
      2. the threshold maximising the total R of those inner out-of-fold trades (keeping at least
         ``min_keep_fraction`` of them) is chosen with ``choose_threshold``;
      3. a model fitted on the whole outer training fold scores the outer TEST fold, and the
         threshold from step 2 is applied to it. The test fold influences nothing.

    ``score="proba"`` thresholds the calibrated P(net win) of ``model``; ``score="ev"`` thresholds
    the ridge expected-R prediction (``model`` is then ignored). ``model_kwargs`` are forwarded
    to ``fit_trade_model`` / ``fit_r_model``.

    The result compares the ungated and gated out-of-sample books and gives day-block bootstrap
    CIs for (a) the DIFFERENCE in total R and (b) the *selection* effect -- gated total R minus
    what a random gate keeping the same fraction would be expected to earn. (b) matters because
    on a losing book ANY gate raises total R simply by trading less; only (b) shows ranking skill.
    """
    A, names, yy, rr, day = _check_inputs(X, y, r, day)
    if yy is None or rr is None:
        raise ValueError("y and r are required")
    if score not in ("proba", "ev"):
        raise ValueError("score must be 'proba' or 'ev'")
    if not (0.0 < min_keep_fraction <= 1.0):
        raise ValueError("min_keep_fraction must be in (0, 1]")

    def fit_score(tr: np.ndarray) -> Callable[[np.ndarray], np.ndarray]:
        if score == "proba":
            m = fit_trade_model(A[tr], yy[tr], day[tr], model, embargo_days=embargo_days, seed=seed, **model_kwargs)
            return m.predict_proba
        return fit_r_model(A[tr], rr[tr], day[tr], embargo_days=embargo_days, **model_kwargs).predict

    splits = make_splits(day, n_splits, embargo_days, min_train_days, splitter)
    n = yy.size
    sc = np.full(n, np.nan)
    tested = np.zeros(n, dtype=bool)
    mask = np.zeros(n, dtype=bool)
    thresholds: list[dict[str, Any]] = []
    for sp in splits:
        tr, te = purge_unresolved(sp, day, label_end_day), sp.test_idx
        ntd = len(np.unique(day[tr]))
        inner_scores = np.full(tr.size, np.nan)
        how = "inner_walk_forward"
        imt = inner_min_train_days if inner_min_train_days is not None else max(5, ntd // 2)
        inner = None
        for k in (inner_splits, 2, 1):
            try:
                inner = walk_forward_day_splits(day[tr], k, embargo_days, imt)
                break
            except ValueError:
                continue
        if inner is None:
            how = "keep_all_too_few_training_days"
        else:
            for isp in inner:
                itr, ite = purge_unresolved(isp, day[tr], None if label_end_day is None else label_end_day[tr]), isp.test_idx
                inner_scores[ite] = fit_score(tr[itr])(A[tr[ite]])
        have = np.isfinite(inner_scores)
        ch = choose_threshold(inner_scores[have], rr[tr][have], min_keep_fraction, threshold_step)
        s = fit_score(tr)(A[te])
        kept = s >= ch["threshold"]
        sc[te], tested[te], mask[te] = s, True, kept
        thresholds.append({"fold": sp.fold, "threshold": ch["threshold"], "keep_quantile": ch["keep_quantile"],
                           "how": how, "inner_n": ch["n"], "inner_n_kept": ch["n_kept"],
                           "inner_total_r_all": ch["total_r_all"], "inner_total_r_kept": ch["total_r_kept"],
                           "test_n": int(te.size), "test_n_kept": int(kept.sum()),
                           "test_total_r_all": float(rr[te].sum()), "test_total_r_kept": float(rr[te][kept].sum())})

    ung, gat = _stats(yy, rr, tested), _stats(yy, rr, mask)
    nt = int(tested.sum())
    keep_frac = gat["n"] / nt if nt else math.nan
    diff = gat["total_r"] - ung["total_r"]
    sel = gat["total_r"] - (keep_frac * ung["total_r"] if nt else 0.0)
    dmean = gat["mean_r"] - ung["mean_r"] if gat["n"] and nt else math.nan
    ci_d = ci_s = ci_m = (math.nan, math.nan)
    if nt:
        dt, rt, kt = day[tested], rr[tested], mask[tested].astype(np.float64)
        counts, inv = day_block_counts(dt, n_boot, seed)
        m = counts.shape[1]
        T, K = counts @ day_sums(rt, inv, m), counts @ day_sums(rt * kt, inv, m)
        N, NK = counts @ day_sums(np.ones(nt), inv, m), counts @ day_sums(kt, inv, m)
        with np.errstate(invalid="ignore", divide="ignore"):
            ci_d = percentile_ci(K - T, conf)
            ci_s = percentile_ci(K - (NK / N) * T, conf)
            ci_m = percentile_ci(K / NK - T / N, conf)
    imp = bool(np.isfinite(ci_d[0]) and ci_d[0] > 0)
    selok = bool(np.isfinite(ci_s[0]) and ci_s[0] > 0)
    if nt == 0:
        verdict = "no out-of-sample trades: gate not evaluated"
    elif gat["n"] == nt:
        verdict = "gate rejected nothing out-of-sample: improvement not distinguishable from zero"
    elif imp and selok:
        verdict = "gate improvement distinguishable from zero (total R and selection effect both above zero)"
    elif imp:
        verdict = ("total-R improvement distinguishable from zero, but only because a losing book was traded "
                   "less: selection effect not distinguishable from zero")
    elif np.isfinite(ci_d[1]) and ci_d[1] < 0:
        verdict = "gate harmful: the reduction in total R is distinguishable from zero"
    else:
        verdict = "gate improvement not distinguishable from zero"
    params = {"model": model, "score": score, "n_splits": len(splits), "embargo_days": embargo_days,
              "min_train_days": min_train_days, "min_keep_fraction": min_keep_fraction,
              "inner_splits": inner_splits, "threshold_step": threshold_step, "seed": seed,
              "model_kwargs": dict(model_kwargs)}
    return GateResult(mask, tested, sc, thresholds, ung, gat, float(keep_frac), float(diff), ci_d, float(sel), ci_s,
                      float(dmean), ci_m, imp, selok, verdict, params)


# ------------------------------------------------------------------ permutation importance
@dataclass
class ImportanceResult:
    table: pd.DataFrame        # feature, importance_mean, importance_std, importance_sem, frac_folds_positive, n_folds
    per_fold: pd.DataFrame     # index = fold, columns = features: mean loss increase when the feature is permuted
    stability: dict[str, Any]  # see feature_stability
    metric: str

    def to_dict(self) -> dict[str, Any]:
        return _jsonable({"metric": self.metric, "table": self.table.to_dict("records"),
                          "stability": {k: v for k, v in self.stability.items() if k != "matrix"}})


def feature_stability(per_fold: pd.DataFrame) -> dict[str, Any]:
    """Rank stability of feature importances across folds.

    Spearman rank correlation between every pair of folds' importance vectors. Returns
    ``mean_rank_corr``, ``min_rank_corr``, ``n_pairs`` (pairs with a defined correlation),
    ``top_feature`` / ``top1_agreement`` (share of folds whose most important feature is the
    overall most important one) and the full ``matrix``. A mean near 0 means the "important" features change from fold to fold --
    i.e. the importances are noise.
    """
    M = per_fold.to_numpy(dtype=np.float64)
    k = M.shape[0]
    mat = np.full((k, k), np.nan)
    vals = []
    for i in range(k):
        mat[i, i] = 1.0
        for j in range(i + 1, k):
            if M.shape[1] >= 3 and np.ptp(M[i]) > 0 and np.ptp(M[j]) > 0:
                c = float(spearmanr(M[i], M[j]).statistic)
                mat[i, j] = mat[j, i] = c
                vals.append(c)
    top = [int(np.argmax(M[i])) for i in range(k) if M.shape[1] and np.ptp(M[i]) > 0]
    overall = int(np.argmax(M.mean(axis=0))) if M.size else -1
    return {"mean_rank_corr": float(np.mean(vals)) if vals else math.nan,
            "min_rank_corr": float(np.min(vals)) if vals else math.nan,
            "n_pairs": len(vals), "n_folds": int(k),
            "top_feature": str(per_fold.columns[overall]) if overall >= 0 else None,
            "top1_agreement": float(np.mean([t == overall for t in top])) if top else math.nan,
            "matrix": pd.DataFrame(mat, index=per_fold.index, columns=per_fold.index)}


def permutation_importance_oof(X, y, day, model: str = "logit", n_splits: int = 5, embargo_days: int = 1,
                               min_train_days: int = 20, *, n_repeats: int = 5, metric: str = "brier",
                               splitter: str | Sequence[DaySplit] = "expanding",
                               label_end_day: np.ndarray | None = None, seed: int = 0,
                               **model_kwargs: Any) -> ImportanceResult:
    """Permutation importance measured ONLY on test folds.

    For each fold the model is fitted on the training fold; then, for each feature, its values
    are permuted among the TEST rows and the increase in the out-of-fold loss (``"brier"`` or
    ``"log_loss"``) is recorded (mean over ``n_repeats`` permutations). Positive = the model
    genuinely used that feature to predict unseen trades. Results are averaged across folds with
    their dispersion; ``stability`` is the rank correlation of the importances across folds.
    """
    A, names, yy, _, day = _check_inputs(X, y, None, day)
    if yy is None:
        raise ValueError("y is required")
    loss = {"brier": brier_score, "log_loss": log_loss_score}.get(metric)
    if loss is None:
        raise ValueError("metric must be 'brier' or 'log_loss'")
    splits = make_splits(day, n_splits, embargo_days, min_train_days, splitter)
    rng = np.random.default_rng(seed)
    rows = np.zeros((len(splits), A.shape[1]))
    for f, sp in enumerate(splits):
        tr, te = purge_unresolved(sp, day, label_end_day), sp.test_idx
        m = fit_trade_model(A[tr], yy[tr], day[tr], model, embargo_days=embargo_days, seed=seed, **model_kwargs)
        Xt, yt = A[te], yy[te]
        base = loss(yt, m.predict_proba(Xt))
        for j in range(A.shape[1]):
            acc = 0.0
            for _ in range(n_repeats):
                Xp = Xt.copy()
                Xp[:, j] = Xt[rng.permutation(te.size), j]
                acc += loss(yt, m.predict_proba(Xp)) - base
            rows[f, j] = acc / n_repeats
    per_fold = pd.DataFrame(rows, index=pd.Index([sp.fold for sp in splits], name="fold"), columns=names)
    k = len(splits)
    sd = rows.std(axis=0, ddof=1) if k > 1 else np.full(A.shape[1], np.nan)
    table = pd.DataFrame({"feature": names, "importance_mean": rows.mean(axis=0), "importance_std": sd,
                          "importance_sem": sd / math.sqrt(k), "frac_folds_positive": (rows > 0).mean(axis=0),
                          "n_folds": k})
    table = table.sort_values(["importance_mean", "feature"], ascending=[False, True], kind="stable").reset_index(drop=True)
    return ImportanceResult(table, per_fold, feature_stability(per_fold), metric)
