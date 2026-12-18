"""Drift and model-health monitoring: population-stability index per feature and a rolling
Brier monitor.

PSI on small windows is biased upwards: even with NO drift its expected value is roughly
``(bins - 1) * (1/n_ref + 1/n_recent)``. The table therefore reports that noise floor next to
every PSI and only flags a feature when the PSI clears both the conventional threshold
(0.10 moderate / 0.25 major) AND twice the noise floor.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

PSI_MODERATE = 0.10
PSI_MAJOR = 0.25


def _effective_bins(n_ref: int, n_rec: int, n_bins: int) -> int:
    return int(max(2, min(n_bins, min(n_ref, n_rec) // 10)))


def psi(reference: np.ndarray, recent: np.ndarray, n_bins: int = 10) -> float:
    """Population stability index of ``recent`` against ``reference``.

    Bin edges are quantiles of the finite reference values (so the reference is ~uniform over
    bins); NaN gets its own bin, so a change in missingness also registers. Proportions use
    add-half smoothing, which keeps the index finite for empty bins. The number of bins shrinks
    automatically when either sample has fewer than ``10 * n_bins`` rows.
    """
    ref = np.asarray(reference, dtype=np.float64).ravel()
    rec = np.asarray(recent, dtype=np.float64).ravel()
    if ref.size == 0 or rec.size == 0:
        return math.nan
    b = _effective_bins(ref.size, rec.size, n_bins)
    fin = ref[np.isfinite(ref)]
    inner = np.unique(np.quantile(fin, np.linspace(0, 1, b + 1)[1:-1])) if fin.size else np.array([])

    def hist(v: np.ndarray) -> np.ndarray:
        nan = ~np.isfinite(v)
        idx = np.searchsorted(inner, v[~nan], side="right")
        h = np.bincount(idx, minlength=len(inner) + 1).astype(np.float64)
        return np.r_[h, float(nan.sum())]

    hr, hc = hist(ref), hist(rec)
    use = (hr + hc) > 0
    hr, hc = hr[use], hc[use]
    k = hr.size
    p = (hr + 0.5) / (hr.sum() + 0.5 * k)
    q = (hc + 0.5) / (hc.sum() + 0.5 * k)
    return float(np.sum((q - p) * np.log(q / p)))


def psi_noise_floor(n_ref: int, n_rec: int, n_bins: int = 10) -> float:
    """Approximate expected PSI when there is NO drift (pure sampling noise)."""
    if n_ref <= 0 or n_rec <= 0:
        return math.nan
    return (_effective_bins(n_ref, n_rec, n_bins) - 1) * (1.0 / n_ref + 1.0 / n_rec)


def feature_psi(X_ref: pd.DataFrame, X_recent: pd.DataFrame, n_bins: int = 10) -> pd.DataFrame:
    """PSI per feature. Columns: ``feature, psi, noise_floor, n_ref, n_recent, status`` with
    status ``stable`` / ``moderate`` / ``major`` / ``missing_in_recent``; sorted by PSI descending."""
    rows = []
    floor = psi_noise_floor(len(X_ref), len(X_recent), n_bins)
    for c in X_ref.columns:
        if c not in X_recent.columns:
            rows.append({"feature": str(c), "psi": math.nan, "noise_floor": floor, "n_ref": len(X_ref),
                         "n_recent": len(X_recent), "status": "missing_in_recent"})
            continue
        v = psi(X_ref[c].to_numpy(dtype=np.float64), X_recent[c].to_numpy(dtype=np.float64), n_bins)
        status = "stable"
        if np.isfinite(v) and v > 2.0 * floor:
            status = "major" if v >= PSI_MAJOR else ("moderate" if v >= PSI_MODERATE else "stable")
        rows.append({"feature": str(c), "psi": v, "noise_floor": floor, "n_ref": len(X_ref),
                     "n_recent": len(X_recent), "status": status})
    out = pd.DataFrame(rows, columns=["feature", "psi", "noise_floor", "n_ref", "n_recent", "status"])
    return out.sort_values(["psi", "feature"], ascending=[False, True], kind="stable",
                           na_position="last").reset_index(drop=True)


def rolling_brier(proba: np.ndarray, y: np.ndarray, day: np.ndarray, window_days: int = 10,
                  baseline: float | np.ndarray | None = None) -> pd.DataFrame:
    """Rolling (trailing ``window_days`` observed days) Brier score of ``proba``.

    ``baseline`` is the reference forecast (a constant such as the training base rate, or one
    value per row). Columns: ``day, n, brier_day, n_window, brier_roll, baseline_roll, skill_roll``
    where ``skill_roll = 1 - brier_roll / baseline_roll`` (NaN without a baseline). Rows whose
    window is not yet full have NaN rolling values.
    """
    p = np.asarray(proba, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    day = np.asarray(day)
    ok = np.isfinite(p)
    p, y, day = p[ok], y[ok], day[ok]
    cols = ["day", "n", "brier_day", "n_window", "brier_roll", "baseline_roll", "skill_roll"]
    if p.size == 0:
        return pd.DataFrame(columns=cols)
    u, inv = np.unique(day, return_inverse=True)
    n = np.bincount(inv, minlength=len(u)).astype(np.float64)
    se = np.bincount(inv, weights=(p - y) ** 2, minlength=len(u))
    df = pd.DataFrame({"day": u, "n": n.astype(int), "brier_day": se / n})
    nw = pd.Series(n).rolling(window_days).sum()
    df["n_window"] = nw
    df["brier_roll"] = pd.Series(se).rolling(window_days).sum() / nw
    if baseline is None:
        df["baseline_roll"] = np.nan
    else:
        b = np.broadcast_to(np.asarray(baseline, dtype=np.float64), ok.shape)[ok] if np.ndim(baseline) else \
            np.full(p.size, float(baseline))
        se_b = np.bincount(inv, weights=(b - y) ** 2, minlength=len(u))
        df["baseline_roll"] = pd.Series(se_b).rolling(window_days).sum() / nw
    with np.errstate(invalid="ignore", divide="ignore"):
        df["skill_roll"] = 1.0 - df["brier_roll"] / df["baseline_roll"]
    return df[cols]


def model_health(X_ref: pd.DataFrame, X_recent: pd.DataFrame, proba: np.ndarray | None = None,
                 y: np.ndarray | None = None, day: np.ndarray | None = None, *,
                 baseline: float | np.ndarray | None = None, reference_brier: float | None = None,
                 window_days: int = 10, min_window_trades: int = 30, n_bins: int = 10,
                 tolerance_se: float = 2.0) -> dict[str, Any]:
    """Combined health report.

    * Feature drift: ``feature_psi(X_ref, X_recent)``; ``major`` features raise an alert,
      ``moderate`` ones a warning.
    * Forecast quality (only when ``proba``, ``y`` and ``day`` of already-resolved recent trades
      are given): the latest full rolling window is flagged as deteriorated when
        - its Brier score is worse than the baseline forecast's (``baseline``; rolling skill < 0), or
        - it exceeds ``reference_brier`` (e.g. the walk-forward pooled Brier) by more than
          ``tolerance_se`` standard errors of the window mean.

    Returns ``{"status": "ok"|"warn"|"alert", "reasons": [...], "psi": DataFrame,
    "drifted_features": [...], "brier": DataFrame | None, "brier_latest": dict | None}``.
    """
    table = feature_psi(X_ref, X_recent, n_bins)
    major = table.loc[table["status"] == "major", "feature"].tolist()
    moderate = table.loc[table["status"] == "moderate", "feature"].tolist()
    missing = table.loc[table["status"] == "missing_in_recent", "feature"].tolist()
    reasons: list[str] = []
    level = 0
    if major:
        level = 2
        reasons.append(f"major feature drift (PSI >= {PSI_MAJOR}): {major}")
    if missing:
        level = 2
        reasons.append(f"features missing in the recent window: {missing}")
    if moderate:
        level = max(level, 1)
        reasons.append(f"moderate feature drift (PSI >= {PSI_MODERATE}): {moderate}")
    brier_df = None
    latest = None
    if proba is not None and y is not None and day is not None:
        brier_df = rolling_brier(proba, y, day, window_days, baseline)
        full = brier_df[brier_df["brier_roll"].notna() & (brier_df["n_window"] >= min_window_trades)]
        if len(full) == 0:
            reasons.append("rolling Brier: not enough resolved trades for a full window yet")
        else:
            last = full.iloc[-1]
            p = np.asarray(proba, dtype=np.float64)
            yy = np.asarray(y, dtype=np.float64)
            dd = np.asarray(day)
            days = brier_df["day"].to_numpy()
            pos = int(np.flatnonzero(days == last["day"])[0])
            win = np.isin(dd, days[max(0, pos - window_days + 1): pos + 1]) & np.isfinite(p)
            sq = (p[win] - yy[win]) ** 2
            se = float(sq.std(ddof=1) / math.sqrt(sq.size)) if sq.size > 1 else math.nan
            latest = {"day": int(last["day"]), "n_window": int(last["n_window"]),
                      "brier_roll": float(last["brier_roll"]), "baseline_roll": float(last["baseline_roll"]),
                      "skill_roll": float(last["skill_roll"]), "brier_se": se,
                      "reference_brier": reference_brier, "deteriorated": False}
            if np.isfinite(latest["skill_roll"]) and latest["skill_roll"] < 0:
                latest["deteriorated"] = True
                reasons.append(f"rolling Brier {latest['brier_roll']:.4f} is worse than the baseline forecast "
                               f"{latest['baseline_roll']:.4f} over the last {window_days} days")
            if reference_brier is not None and np.isfinite(se) and \
                    latest["brier_roll"] > reference_brier + tolerance_se * se:
                latest["deteriorated"] = True
                reasons.append(f"rolling Brier {latest['brier_roll']:.4f} exceeds the reference "
                               f"{reference_brier:.4f} by more than {tolerance_se:g} standard errors")
            if latest["deteriorated"]:
                level = 2
    return {"status": ("ok", "warn", "alert")[level], "reasons": reasons, "psi": table,
            "drifted_features": major + moderate, "brier": brier_df, "brier_latest": latest}
