"""Dataset construction for the trade-quality (meta-labelling) model.

One row per *candidate trade* (a shadow trade produced by the simulator). The features are the
numeric snapshot the strategy stored in ``Signal.features`` at DECISION time, plus three
structural columns that are known no later than the fill:

* ``side``              +1 long / -1 short
* ``plan_risk_ticks``   planned stop distance from the actual fill price (known at the fill
                        instant, i.e. before any part of the outcome exists; a live gate must
                        evaluate at the fill or approximate it from the decision-bar close)
* ``strategy__<name>``  one-hot of ``Signal.strategy``

Nothing derived from the outcome (P&L, MFE/MAE, exit reason, bars held ...) may ever enter ``X``.
Two independent guards enforce that:

1. ``build_dataset`` only *reads* ``trade.signal`` and ``trade.plan`` for ``X`` -- outcome fields
   of ``Trade`` are read exclusively for the labels ``y`` / ``r``.
2. Feature names that look outcome-derived are refused by name (see ``forbidden_reason``).
"""
from __future__ import annotations

import hashlib
import math
import numbers
import re
from typing import Iterable, Sequence

import numpy as np
import pandas as pd

from mesone.core.timeutil import trading_day
from mesone.core.types import Trade

# Substrings that are unambiguous wherever they appear in a (normalised) feature name.
FORBIDDEN_SUBSTRINGS: tuple[str, ...] = ("pnl", "mfe", "realised", "realized", "outcome")
# Whole tokens (the name is split on non-alphanumerics and camelCase). Whole-token matching is
# deliberate so that e.g. ``vol_window_20`` is NOT confused with ``win``.
FORBIDDEN_TOKENS: tuple[str, ...] = ("mae", "win", "wins", "won", "winner", "winning", "loser",
                                     "exit", "exits", "exited", "held")
BUILTIN_COLUMNS: tuple[str, ...] = ("side", "plan_risk_ticks")
STRATEGY_PREFIX = "strategy__"


def _normalise(name: str) -> str:
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", str(name))
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def forbidden_reason(name: str) -> str | None:
    """Return why ``name`` looks outcome-derived, or ``None`` if the name is acceptable."""
    norm = _normalise(name)
    for sub in FORBIDDEN_SUBSTRINGS:
        if sub in norm or sub in norm.replace("_", ""):
            return f"contains '{sub}'"
    for tok in norm.split("_"):
        if tok in FORBIDDEN_TOKENS:
            return f"token '{tok}'"
    return None


def _as_float(v: object) -> float | None:
    """Numeric -> float (non-finite -> NaN); ``None`` -> NaN; anything else -> ``None`` (not numeric)."""
    if v is None:
        return math.nan
    if isinstance(v, (bool, np.bool_)):
        return float(v)
    if isinstance(v, (numbers.Real, np.integer, np.floating)):
        f = float(v)
        return f if math.isfinite(f) else math.nan
    return None


class Dataset(tuple):
    """``(X, y, r, day, ts)`` -- unpacks as that 5-tuple -- with provenance attributes.

    Attributes
    ----------
    dropped : dict[str, str]
        Column -> reason for every column that was considered and removed
        (``constant``, ``all_nan``, ``non_numeric``, ``forbidden: ...``, ``shadowed_by_builtin``).
    label_end_day : np.ndarray
        Trading day on which each trade's outcome became known (its exit). Pass it to
        ``walk_forward(label_end_day=...)`` to purge training rows whose label was not yet
        resolved when the test fold begins.
    """

    def __new__(cls, X: pd.DataFrame, y: np.ndarray, r: np.ndarray, day: np.ndarray, ts: np.ndarray,
                dropped: dict[str, str] | None = None, label_end_day: np.ndarray | None = None) -> "Dataset":
        self = super().__new__(cls, (X, y, r, day, ts))
        self.dropped = dict(dropped or {})
        self.label_end_day = label_end_day if label_end_day is not None else np.asarray(day).copy()
        return self

    def __reduce__(self):
        return (Dataset, (self[0], self[1], self[2], self[3], self[4], self.dropped, self.label_end_day))

    X = property(lambda self: self[0])
    y = property(lambda self: self[1])
    r = property(lambda self: self[2])
    day = property(lambda self: self[3])
    ts = property(lambda self: self[4])

    @property
    def feature_names(self) -> list[str]:
        return list(self[0].columns)

    @property
    def hash(self) -> str:
        return dataset_hash(*self)


def build_dataset(trades: Sequence[Trade], *, on_forbidden: str = "raise",
                  drop_constant: bool = True) -> Dataset:
    """Turn shadow trades into a supervised dataset.

    Returns ``Dataset`` = ``(X, y, r, day, ts)`` where row ``i`` corresponds to ``trades[i]``:

    * ``X``   float64 DataFrame, columns sorted by name (deterministic), ``RangeIndex``.
    * ``y``   int8, 1 iff ``net_pnl_cents > 0`` (a NET win, after costs).
    * ``r``   float64 realised R = ``net_pnl_cents / plan.net_risk_cents``.
    * ``day`` int64 ``trading_day`` (YYYYMMDD) of the ENTRY timestamp. This is a proxy for the
      decision bar, which is at most a few minutes earlier and -- because the simulator refuses
      fills across data gaps -- in the same trading day except exactly at the 18:00 ET roll.
    * ``ts``  int64 entry timestamp (UTC epoch seconds).

    ``on_forbidden``: ``"raise"`` (default) raises ``ValueError`` when a feature name looks
    outcome-derived; ``"drop"`` removes the column and records it in ``Dataset.dropped``.
    Constant and all-NaN columns are dropped (recorded) when ``drop_constant`` is true. That
    screen looks at feature values only, never at outcomes; fold-level screening happens again
    inside the model pipeline on training folds only.
    """
    if on_forbidden not in ("raise", "drop"):
        raise ValueError("on_forbidden must be 'raise' or 'drop'")
    trades = list(trades)
    if not trades:
        raise ValueError("build_dataset needs at least one trade")
    n = len(trades)
    dropped: dict[str, str] = {}

    names: set[str] = set()
    for t in trades:
        names.update(str(k) for k in t.signal.features.keys())
    bad = {k: forbidden_reason(k) for k in sorted(names)}
    bad = {k: why for k, why in bad.items() if why is not None}
    if bad and on_forbidden == "raise":
        raise ValueError(
            "outcome-derived feature name(s) refused (look-ahead guard): "
            + ", ".join(f"{k!r} ({why})" for k, why in bad.items())
            + ". Rename genuinely causal features or pass on_forbidden='drop'.")
    for k, why in bad.items():
        dropped[k] = f"forbidden: {why}"
    for k in sorted(names):
        if k in BUILTIN_COLUMNS or k.startswith(STRATEGY_PREFIX):
            dropped.setdefault(k, "shadowed_by_builtin")
    keep = [k for k in sorted(names) if k not in dropped]

    cols: dict[str, np.ndarray] = {}
    for k in keep:
        col = np.full(n, np.nan)
        numeric = True
        for i, t in enumerate(trades):
            feats = t.signal.features
            if k in feats:
                f = _as_float(feats[k])
                if f is None:
                    numeric = False
                    break
                col[i] = f
        if numeric:
            cols[k] = col
        else:
            dropped[k] = "non_numeric"

    cols["side"] = np.array([float(t.signal.side) for t in trades])
    cols["plan_risk_ticks"] = np.array([float(t.plan.risk_ticks) for t in trades])
    strategies = sorted({str(t.signal.strategy) for t in trades})
    for s in strategies:
        cols[STRATEGY_PREFIX + s] = np.array([1.0 if str(t.signal.strategy) == s else 0.0 for t in trades])

    if drop_constant:
        for k in sorted(cols):
            v = cols[k]
            finite = v[np.isfinite(v)]
            if finite.size == 0:
                dropped[k] = "all_nan"
                del cols[k]
            elif np.all(finite == finite[0]):
                dropped[k] = "constant"
                del cols[k]

    X = pd.DataFrame({k: cols[k] for k in sorted(cols)}, index=pd.RangeIndex(n), dtype=np.float64)
    net = np.array([int(t.net_pnl_cents) for t in trades], dtype=np.int64)
    risk = np.array([int(t.plan.net_risk_cents) for t in trades], dtype=np.int64)
    if np.any(risk <= 0):
        raise ValueError("plan.net_risk_cents must be > 0 for every trade")
    y = (net > 0).astype(np.int8)
    r = net / risk.astype(np.float64)
    ts = np.array([int(t.entry_ts) for t in trades], dtype=np.int64)
    day = trading_day(ts)
    end_day = trading_day(np.array([int(t.exit_ts) for t in trades], dtype=np.int64))
    X.attrs["dropped"] = dict(dropped)
    return Dataset(X, y, r, day, ts, dropped, end_day)


def dataset_hash(X: pd.DataFrame, y: Iterable, r: Iterable, day: Iterable, ts: Iterable | None = None) -> str:
    """Stable sha256 of a dataset (column names + values), for checkpoints and experiment logs."""
    h = hashlib.sha256()
    cols = [str(c) for c in X.columns]
    h.update("\x1f".join(cols).encode("utf-8"))
    a = np.ascontiguousarray(X.to_numpy(dtype=np.float64))
    a = np.where(np.isnan(a), np.nan, a) + 0.0          # canonical NaN payload, -0.0 -> 0.0
    h.update(str(a.shape).encode())
    h.update(np.ascontiguousarray(a).tobytes())
    h.update(np.ascontiguousarray(np.asarray(y, dtype=np.int64)).tobytes())
    h.update(np.ascontiguousarray(np.asarray(r, dtype=np.float64)).tobytes())
    h.update(np.ascontiguousarray(np.asarray(day, dtype=np.int64)).tobytes())
    if ts is not None:
        h.update(np.ascontiguousarray(np.asarray(ts, dtype=np.int64)).tobytes())
    return h.hexdigest()


def align_features(X: pd.DataFrame, feature_names: Sequence[str]) -> pd.DataFrame:
    """Reindex a freshly built ``X`` to a trained model's feature list.

    Missing ``strategy__*`` one-hots are filled with 0 (the strategy simply did not occur);
    any other missing feature becomes NaN (imputed by the model with its training median).
    Extra columns are discarded.
    """
    out = X.reindex(columns=list(feature_names))
    for c in feature_names:
        if c not in X.columns and str(c).startswith(STRATEGY_PREFIX):
            out[c] = 0.0
    return out.astype(np.float64)
