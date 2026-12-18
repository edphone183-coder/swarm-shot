"""Small, heavily regularised estimators for trade quality, with leak-free calibration.

Design notes (why everything here is deliberately modest)
---------------------------------------------------------
The real dataset is a few hundred to a few thousand candidate trades from ~60 trading days.
Trades inside a day are strongly dependent, so the effective sample is far smaller than the
row count. Consequently:

* ``baserate``  the honest baseline: predicts the training win rate for everyone.
* ``logit``     L2 logistic regression on median-imputed, standardised, clipped features. ``C`` is
                picked from a small fixed grid by inner CHRONOLOGICAL cross-validation on the
                training data, with the one-standard-error rule towards MORE regularisation.
* ``gbm``       ``HistGradientBoostingClassifier`` with FIXED conservative settings (no tuning:
                with this little data a tuning loop mostly fits noise). ``max_depth=3`` allows
                at most 3-way interactions; ``min_samples_leaf=40`` means no leaf is supported by
                fewer than 40 trades; ``max_iter=60`` with ``learning_rate=0.05`` is a short,
                slow ensemble; ``l2_regularization=1.0`` shrinks leaf values; ``max_bins=32``
                coarsens split points. ``early_stopping=False`` because sklearn's early stopping
                carves out a RANDOM validation subset, which mixes trades of the same day into
                both sides (dependence leak) and is not chronological.
* ``ensemble``  mean of the logit and gbm raw probabilities, then calibrated.

All preprocessing lives inside an sklearn ``Pipeline`` and is fitted only on the rows passed to
``fit`` (i.e. the training fold). Calibration is fitted on the chronologically LAST slice of
the training data, which the classifier itself never saw (Platt/sigmoid by default; isotonic
only when that slice has >= 500 rows).
"""
from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .metrics import EPS, clip_proba
from .splits import walk_forward_day_splits

MODEL_KINDS: tuple[str, ...] = ("baserate", "logit", "gbm", "ensemble")
DEFAULT_C_GRID: tuple[float, ...] = (0.01, 0.03, 0.1, 0.3, 1.0)
DEFAULT_ALPHA_GRID: tuple[float, ...] = (1.0, 10.0, 100.0, 1000.0)
DEFAULT_GBM_PARAMS: dict[str, Any] = dict(max_depth=3, max_iter=60, learning_rate=0.05, min_samples_leaf=40,
                                          l2_regularization=1.0, max_bins=32, early_stopping=False)
ISOTONIC_MIN_SAMPLES = 500
MIN_CALIBRATION_SAMPLES = 20
MIN_FIT_SAMPLES = 10
CLIP_SD = 5.0


# ------------------------------------------------------------------------- transformers
class ScreenFeatures(TransformerMixin, BaseEstimator):
    """Training-fold feature screen.

    Always removes columns with zero variance in the training fold. When ``max_features`` is an
    integer, additionally keeps only the ``max_features`` columns with the largest absolute
    Pearson correlation with the target *in the training fold* (ties broken by column order).
    If nothing survives, a single all-zero column is emitted so that the downstream model
    degenerates to an intercept instead of failing.
    """

    def __init__(self, max_features: int | None = None):
        self.max_features = max_features

    def fit(self, X, y=None):
        X = np.asarray(X, dtype=np.float64)
        sd = X.std(axis=0)
        keep = sd > 1e-12
        self.scores_ = np.zeros(X.shape[1])
        if y is not None:
            yc = np.asarray(y, dtype=np.float64)
            yc = yc - yc.mean()
            ysd = math.sqrt(float(yc @ yc))
            if ysd > 0:
                Xc = X - X.mean(axis=0)
                with np.errstate(invalid="ignore", divide="ignore"):
                    corr = (Xc.T @ yc) / (np.sqrt((Xc ** 2).sum(axis=0)) * ysd)
                self.scores_ = np.where(keep, np.abs(np.nan_to_num(corr)), 0.0)
        k = self.max_features
        if k is not None and y is not None and int(keep.sum()) > int(k):
            order = np.argsort(-self.scores_, kind="stable")
            chosen = np.zeros_like(keep)
            chosen[order[: max(1, int(k))]] = True
            keep = keep & chosen
        self.support_ = keep
        self.n_features_in_ = X.shape[1]
        return self

    def transform(self, X):
        X = np.asarray(X, dtype=np.float64)
        if not self.support_.any():
            return np.zeros((X.shape[0], 1))
        return X[:, self.support_]


class Clip(TransformerMixin, BaseEstimator):
    """Clip standardised features to +-``limit`` training standard deviations (outlier guard)."""

    def __init__(self, limit: float = CLIP_SD):
        self.limit = limit

    def fit(self, X, y=None):
        self.n_features_in_ = np.asarray(X).shape[1]
        return self

    def transform(self, X):
        return np.clip(np.asarray(X, dtype=np.float64), -self.limit, self.limit)


def _pre_steps(max_features: int | None, scale: bool) -> list[tuple[str, Any]]:
    steps: list[tuple[str, Any]] = [
        ("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("screen", ScreenFeatures(max_features)),
    ]
    if scale:
        steps += [("scale", StandardScaler()), ("clip", Clip(CLIP_SD))]
    return steps


def _logreg(C: float) -> LogisticRegression:
    """L2 logistic regression with inverse regularisation strength ``C``. scikit-learn 1.10
    renamed the parameter to ``alpha = 1 / C`` (``C`` is deprecated there); this project keeps
    the conventional ``C`` in its own API and converts here."""
    return LogisticRegression(alpha=1.0 / float(C), l1_ratio=0.0, max_iter=500)


def make_logit_pipeline(C: float, max_features: int | None) -> Pipeline:
    return Pipeline(_pre_steps(max_features, True) + [("clf", _logreg(C))])


def make_gbm_pipeline(max_features: int | None, gbm_params: dict[str, Any] | None, seed: int) -> Pipeline:
    params = dict(DEFAULT_GBM_PARAMS)
    params.update(gbm_params or {})
    params.setdefault("random_state", seed)
    return Pipeline(_pre_steps(max_features, False) + [("clf", HistGradientBoostingClassifier(**params))])


def make_ridge_pipeline(alpha: float, max_features: int | None) -> Pipeline:
    return Pipeline(_pre_steps(max_features, True) + [("reg", Ridge(alpha=alpha))])


def resolve_max_features(max_features: int | str | None, n_features: int, y: np.ndarray | None,
                         n_rows: int) -> int | None:
    """``"auto"`` = events-per-variable rule: at most one feature per 10 minority-class rows
    (classification) or per 20 rows (regression), never fewer than 2. ``None`` disables the
    supervised screen (zero-variance columns are still removed)."""
    if max_features is None:
        return None
    if isinstance(max_features, str):
        if max_features != "auto":
            raise ValueError("max_features must be an int, None or 'auto'")
        if y is not None:
            pos = int(np.sum(np.asarray(y) == 1))
            budget = min(pos, n_rows - pos) // 10
        else:
            budget = n_rows // 20
        return int(min(n_features, max(2, budget)))
    k = int(max_features)
    if k < 1:
        raise ValueError("max_features must be >= 1")
    return min(k, n_features)


# -------------------------------------------------------------------------- calibrators
class ConstantCalibrator:
    """Maps every score to one probability (used when a calibrator cannot be estimated)."""
    method = "constant"

    def __init__(self, p: float):
        self.p = float(p)

    def predict(self, raw: np.ndarray) -> np.ndarray:
        return np.full(np.asarray(raw).shape[0], self.p)


class PlattCalibrator:
    """Sigmoid (Platt) calibration ``p = sigmoid(a * logit(raw) + b)``.

    Fitted with Platt's smoothed targets ((N+ + 1)/(N+ + 2) and 1/(N- + 2)), which keeps the fit
    finite on small or separable calibration sets. The slope is constrained to ``0 <= a <= 10``:
    a small calibration slice is never allowed to INVERT the model; if the slice says the scores
    are useless the slope collapses to 0 and the output is the calibration-slice base rate.
    """
    method = "sigmoid"

    def __init__(self) -> None:
        self.a = 1.0
        self.b = 0.0

    @staticmethod
    def _z(raw: np.ndarray) -> np.ndarray:
        q = np.clip(np.asarray(raw, dtype=np.float64), 1e-6, 1 - 1e-6)
        return np.log(q / (1 - q))

    def fit(self, raw: np.ndarray, y: np.ndarray) -> "PlattCalibrator":
        z = self._z(raw)
        y = np.asarray(y, dtype=np.float64)
        n1 = float(y.sum())
        n0 = float(y.size - n1)
        t = np.where(y > 0.5, (n1 + 1.0) / (n1 + 2.0), 1.0 / (n0 + 2.0))

        def nll(theta: np.ndarray) -> tuple[float, np.ndarray]:
            f = theta[0] * z + theta[1]
            loss = np.sum(np.logaddexp(0.0, f) - t * f)
            g = 1.0 / (1.0 + np.exp(-f)) - t
            return float(loss), np.array([float(g @ z), float(g.sum())])

        prior = (n1 + 1.0) / (y.size + 2.0)
        best = None
        for a0 in (1.0, 0.0):
            res = minimize(nll, x0=np.array([a0, math.log(prior / (1 - prior)) if a0 == 0.0 else 0.0]),
                           jac=True, method="L-BFGS-B", bounds=[(0.0, 10.0), (-20.0, 20.0)])
            if best is None or res.fun < best.fun:
                best = res
        self.a, self.b = float(best.x[0]), float(best.x[1])
        return self

    def predict(self, raw: np.ndarray) -> np.ndarray:
        f = self.a * self._z(raw) + self.b
        return 1.0 / (1.0 + np.exp(-f))


class IsotonicCalibrator:
    method = "isotonic"

    def __init__(self) -> None:
        self.iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")

    def fit(self, raw: np.ndarray, y: np.ndarray) -> "IsotonicCalibrator":
        self.iso.fit(np.asarray(raw, dtype=np.float64), np.asarray(y, dtype=np.float64))
        return self

    def predict(self, raw: np.ndarray) -> np.ndarray:
        return self.iso.predict(np.asarray(raw, dtype=np.float64))


def fit_calibrator(raw: np.ndarray, y: np.ndarray, method: str, fallback_p: float):
    """Fit the requested calibrator, degrading honestly on thin data.

    ``method``: ``"sigmoid"`` | ``"isotonic"`` | ``"auto"``. Isotonic is used only with at least
    ``ISOTONIC_MIN_SAMPLES`` calibration rows (otherwise sigmoid). With fewer than
    ``MIN_CALIBRATION_SAMPLES`` rows or a single class the result is a constant = ``fallback_p``.
    """
    if method not in ("sigmoid", "isotonic", "auto"):
        raise ValueError("calibration must be 'sigmoid', 'isotonic' or 'auto'")
    y = np.asarray(y)
    if y.size < MIN_CALIBRATION_SAMPLES or y.min() == y.max():
        return ConstantCalibrator(fallback_p)
    if method in ("isotonic", "auto") and y.size >= ISOTONIC_MIN_SAMPLES:
        return IsotonicCalibrator().fit(raw, y)
    return PlattCalibrator().fit(raw, y)


# ------------------------------------------------------------------------------- helpers
def to_matrix(X, feature_names: Sequence[str] | None = None) -> tuple[np.ndarray, list[str]]:
    """Coerce a DataFrame/array to float64 and return it with its feature names.

    When ``feature_names`` is given and ``X`` is a DataFrame the columns are selected BY NAME in
    that order (missing columns raise ``KeyError``; extras are ignored).
    """
    if isinstance(X, pd.DataFrame):
        if feature_names is not None:
            missing = [c for c in feature_names if c not in X.columns]
            if missing:
                raise KeyError(f"X is missing model features: {missing}")
            X = X[list(feature_names)]
        names = [str(c) for c in X.columns]
        return np.ascontiguousarray(X.to_numpy(dtype=np.float64)), names
    A = np.asarray(X, dtype=np.float64)
    if A.ndim != 2:
        raise ValueError("X must be 2-D")
    if feature_names is not None:
        if A.shape[1] != len(feature_names):
            raise ValueError(f"X has {A.shape[1]} columns, model expects {len(feature_names)}")
        return A, list(feature_names)
    return A, [f"x{j}" for j in range(A.shape[1])]


def _inner_splits(day: np.ndarray, inner_splits: int, embargo_days: int):
    """Chronological inner splits of a training set, degrading (fewer splits, then no embargo)
    when there are too few days. Returns ``[]`` when no split at all is possible."""
    nd = len(np.unique(day))
    for k, e in ((inner_splits, embargo_days), (2, embargo_days), (1, embargo_days), (1, 0)):
        if k < 1:
            continue
        mt = max(2, nd // 2)
        try:
            return walk_forward_day_splits(day, n_splits=k, embargo_days=e, min_train_days=mt)
        except ValueError:
            continue
    return []


def _one_se_choice(losses: np.ndarray, prefer_first: bool = True) -> int:
    """``losses``: (n_samples, n_candidates) per-sample losses, candidates ordered from the MOST
    regularised (index 0) to the least. Returns the most regularised candidate whose mean loss
    is within one standard error of the best mean (one-SE rule)."""
    mean = losses.mean(axis=0)
    best = int(np.argmin(mean))
    se = float(losses[:, best].std(ddof=1) / math.sqrt(losses.shape[0])) if losses.shape[0] > 1 else 0.0
    ok = np.flatnonzero(mean <= mean[best] + se)
    return int(ok[0]) if prefer_first else best


def select_logit_C(X: np.ndarray, y: np.ndarray, day: np.ndarray, c_grid: Sequence[float],
                   inner_splits: int, embargo_days: int, max_features: int | str | None) -> tuple[float, str]:
    """Pick ``C`` by inner chronological CV on (X, y); returns ``(C, how)``."""
    grid = sorted(float(c) for c in c_grid)          # ascending C = most regularised first
    if len(grid) == 1:
        return grid[0], "fixed"
    rows = []
    for sp in _inner_splits(day, inner_splits, embargo_days):
        ytr, yte = y[sp.train_idx], y[sp.test_idx]
        if ytr.size < MIN_FIT_SAMPLES or ytr.min() == ytr.max() or yte.size == 0:
            continue
        k = resolve_max_features(max_features, X.shape[1], ytr, ytr.size)
        pre = Pipeline(_pre_steps(k, True)).fit(X[sp.train_idx], ytr)
        Ztr, Zte = pre.transform(X[sp.train_idx]), pre.transform(X[sp.test_idx])
        fold = np.empty((yte.size, len(grid)))
        for j, C in enumerate(grid):
            p = clip_proba(_logreg(C).fit(Ztr, ytr).predict_proba(Zte)[:, 1])
            fold[:, j] = -(yte * np.log(p) + (1 - yte) * np.log(1 - p))
        rows.append(fold)
    if not rows:
        return grid[0], "fallback_strongest_regularisation"
    return grid[_one_se_choice(np.vstack(rows))], "inner_cv_one_se"


# --------------------------------------------------------------------------- trade model
class CalibratedTradeModel:
    """Fitted trade-quality model: preprocessing + classifier(s) + calibrator.

    ``predict_proba(X)`` returns a 1-D array of calibrated P(net win), clipped to
    ``[0.001, 0.999]``. ``X`` may be a DataFrame (columns matched by name against
    ``feature_names``) or an array with the columns in ``feature_names`` order.
    """

    def __init__(self, kind: str, feature_names: list[str], members: dict[str, Pipeline], calibrator,
                 base_rate: float, info: dict[str, Any]):
        self.kind = kind
        self.feature_names = list(feature_names)
        self.members_ = members
        self.calibrator_ = calibrator
        self.base_rate_ = float(base_rate)
        self.info = info

    def predict_raw(self, X) -> np.ndarray:
        A, _ = to_matrix(X, self.feature_names)
        if not self.members_:
            return np.full(A.shape[0], self.base_rate_)
        return np.mean([m.predict_proba(A)[:, 1] for m in self.members_.values()], axis=0)

    def predict_proba(self, X) -> np.ndarray:
        raw = self.predict_raw(X)
        return clip_proba(self.calibrator_.predict(raw))

    def __repr__(self) -> str:
        return (f"CalibratedTradeModel(kind={self.kind!r}, n_features={len(self.feature_names)}, "
                f"calibration={self.info.get('calibration')!r}, n_train={self.info.get('n_train')})")


def _constant_model(kind: str, names: list[str], base: float, info: dict[str, Any], why: str) -> CalibratedTradeModel:
    info = dict(info, calibration="constant", fallback=why)
    return CalibratedTradeModel(kind, names, {}, ConstantCalibrator(base), base, info)


def fit_trade_model(X, y, day, model: str = "logit", *, calibration: str = "sigmoid",
                    calib_fraction: float = 0.25, embargo_days: int = 1,
                    max_features: int | str | None = "auto", c_grid: Sequence[float] = DEFAULT_C_GRID,
                    inner_splits: int = 3, gbm_params: dict[str, Any] | None = None,
                    refit_full: bool = False, seed: int = 0) -> CalibratedTradeModel:
    """Fit one calibrated trade-quality model on a training set (never looks at anything else).

    The training days are split chronologically into a *proper training* part (first
    ``1 - calib_fraction`` of the days), an embargo of ``embargo_days`` days, and a *calibration*
    part (the last ``calib_fraction`` of the days). Hyper-parameters and the classifier are fitted
    on the proper part only; the calibrator on the calibration part only. With
    ``refit_full=True`` the classifier is then refitted on all training rows with the chosen
    hyper-parameters while keeping the calibrator (uses more data, slightly less clean).

    Degrades to a constant base-rate forecast (recorded in ``model.info['fallback']``) when
    there are too few days/rows or only one class to learn from -- it never raises for thin data.
    """
    if model not in MODEL_KINDS:
        raise ValueError(f"model must be one of {MODEL_KINDS}, got {model!r}")
    A, names = to_matrix(X)
    y = np.asarray(y).astype(np.int64)
    day = np.asarray(day)
    if not (A.shape[0] == y.size == day.size):
        raise ValueError("X, y and day must have the same number of rows")
    if y.size == 0:
        raise ValueError("cannot fit on an empty training set")
    if np.any((y != 0) & (y != 1)):
        raise ValueError("y must be binary 0/1")
    base = float(np.clip(y.mean(), EPS, 1 - EPS))
    u = np.unique(day)
    info: dict[str, Any] = {"model": model, "n_train": int(y.size), "n_train_days": int(len(u)),
                            "train_day_first": int(u[0]), "train_day_last": int(u[-1]),
                            "base_rate": float(y.mean()), "calibration": None}
    if model == "baserate":
        info["calibration"] = "none"
        return CalibratedTradeModel(model, names, {}, ConstantCalibrator(base), base, info)
    if A.shape[1] == 0:
        return _constant_model(model, names, base, info, "no_features")

    nd = len(u)
    n_cal = max(1, int(round(calib_fraction * nd)))
    gap = embargo_days
    if nd - n_cal - gap < 2:
        gap = 0
    n_prop = nd - n_cal - gap
    if n_prop < 2:
        return _constant_model(model, names, base, info, "too_few_training_days")
    prop = np.flatnonzero(day <= u[n_prop - 1])
    cal = np.flatnonzero(day >= u[n_prop + gap])
    yp = y[prop]
    info.update(n_proper=int(prop.size), n_calibration=int(cal.size), calibration_embargo_days=int(gap),
                proper_day_last=int(u[n_prop - 1]), calibration_day_first=int(u[n_prop + gap]))
    if prop.size < MIN_FIT_SAMPLES or yp.min() == yp.max():
        return _constant_model(model, names, base, info, "too_few_rows_or_single_class")

    k = resolve_max_features(max_features, A.shape[1], yp, yp.size)
    info["max_features"] = k
    members: dict[str, Pipeline] = {}
    if model in ("logit", "ensemble"):
        C, how = select_logit_C(A[prop], yp, day[prop], c_grid, inner_splits, embargo_days, max_features)
        info.update(C=C, C_selection=how)
        members["logit"] = make_logit_pipeline(C, k).fit(A[prop], yp)
    if model in ("gbm", "ensemble"):
        members["gbm"] = make_gbm_pipeline(k, gbm_params, seed).fit(A[prop], yp)
    raw_cal = np.mean([m.predict_proba(A[cal])[:, 1] for m in members.values()], axis=0)
    calibrator = fit_calibrator(raw_cal, y[cal], calibration, base)
    info["calibration"] = calibrator.method
    if isinstance(calibrator, PlattCalibrator):
        info.update(platt_a=calibrator.a, platt_b=calibrator.b)
    if refit_full:
        k_full = resolve_max_features(max_features, A.shape[1], y, y.size)
        for name in list(members):
            members[name] = (make_logit_pipeline(info["C"], k_full) if name == "logit"
                             else make_gbm_pipeline(k_full, gbm_params, seed)).fit(A, y)
        info["refit_full"] = True
    first = next(iter(members.values()))
    info["n_features_kept"] = int(first.named_steps["screen"].support_.sum())
    return CalibratedTradeModel(model, names, members, calibrator, base, info)


# ------------------------------------------------------------------------ expected-R model
class RidgeRModel:
    """Ridge regression of realised R on features (``predict`` returns expected R per trade)."""

    def __init__(self, feature_names: list[str], pipeline: Pipeline | None, mean_r: float, info: dict[str, Any]):
        self.feature_names = list(feature_names)
        self.pipeline_ = pipeline
        self.mean_r_ = float(mean_r)
        self.info = info

    def predict(self, X) -> np.ndarray:
        A, _ = to_matrix(X, self.feature_names)
        if self.pipeline_ is None:
            return np.full(A.shape[0], self.mean_r_)
        return self.pipeline_.predict(A)


def fit_r_model(X, r, day, *, alphas: Sequence[float] = DEFAULT_ALPHA_GRID, embargo_days: int = 1,
                max_features: int | str | None = "auto", inner_splits: int = 3) -> RidgeRModel:
    """Ridge expected-R model; ``alpha`` chosen by inner chronological CV (one-SE rule towards
    MORE shrinkage). Falls back to the training mean of R when the data are too thin."""
    A, names = to_matrix(X)
    r = np.asarray(r, dtype=np.float64)
    day = np.asarray(day)
    if r.size == 0:
        raise ValueError("cannot fit on an empty training set")
    mean_r = float(r.mean())
    u = np.unique(day)
    info: dict[str, Any] = {"n_train": int(r.size), "n_train_days": int(len(u)), "mean_r": mean_r,
                            "train_day_first": int(u[0]), "train_day_last": int(u[-1])}
    if A.shape[1] == 0 or r.size < MIN_FIT_SAMPLES or float(r.std()) == 0.0:
        info["fallback"] = "too_few_rows_or_constant_target"
        return RidgeRModel(names, None, mean_r, info)
    grid = sorted((float(a) for a in alphas), reverse=True)       # most regularised first
    alpha, how = grid[0], "fallback_strongest_regularisation"
    if len(grid) == 1:
        how = "fixed"
    else:
        rows = []
        for sp in _inner_splits(day, inner_splits, embargo_days):
            rtr, rte = r[sp.train_idx], r[sp.test_idx]
            if rtr.size < MIN_FIT_SAMPLES or rte.size == 0:
                continue
            k = resolve_max_features(max_features, A.shape[1], None, rtr.size)
            pre = Pipeline(_pre_steps(k, True)).fit(A[sp.train_idx], rtr)
            Ztr, Zte = pre.transform(A[sp.train_idx]), pre.transform(A[sp.test_idx])
            fold = np.empty((rte.size, len(grid)))
            for j, a in enumerate(grid):
                fold[:, j] = (Ridge(alpha=a).fit(Ztr, rtr).predict(Zte) - rte) ** 2
            rows.append(fold)
        if rows:
            alpha, how = grid[_one_se_choice(np.vstack(rows))], "inner_cv_one_se"
    k = resolve_max_features(max_features, A.shape[1], None, r.size)
    pipe = make_ridge_pipeline(alpha, k).fit(A, r)
    info.update(alpha=alpha, alpha_selection=how, max_features=k,
                n_features_kept=int(pipe.named_steps["screen"].support_.sum()))
    return RidgeRModel(names, pipe, mean_r, info)
