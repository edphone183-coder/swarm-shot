"""Online / continual-learning hook with a guarded champion-challenger replacement rule.

``IncrementalTradeModel`` keeps two models:

* the **challenger** -- an ``SGDClassifier(loss="log_loss")`` that is ``partial_fit`` on every
  newly completed trading day (after the embargo), together with its own running
  ``StandardScaler``;
* the **live** model -- a frozen snapshot of an earlier challenger state. Until a challenger
  has earned promotion the live forecast is simply the running base rate.

Causality invariant (tested): with ``embargo_days = e`` every prediction for trading day ``d``
-- and the decision about WHICH model issues it -- depends only on outcomes of days strictly
before ``d - e`` in observed-day order. To guarantee that, both the training data and the
out-of-sample scores used by the replacement rule are released ``e`` days late.

Replacement rule: after each completed day the challenger replaces the live model only if its
out-of-sample Brier score over the last ``window_days`` scored days is strictly lower than the
Brier score of the forecasts the live system actually issued on those same days (by more than
``min_improvement``). Every decision -- accept, reject or insufficient history -- is recorded
in ``decisions``. Nothing is ever deleted or reset.

The SGD probabilities are not separately calibrated; the Brier gate against the incumbent
(initially the base rate) is what protects the live path from an over-confident challenger.
"""
from __future__ import annotations

import copy
import math
from typing import Any, Sequence

import numpy as np
from sklearn.linear_model import SGDClassifier
from sklearn.preprocessing import StandardScaler

from .estimators import CLIP_SD, to_matrix
from .metrics import clip_proba


class IncrementalTradeModel:
    def __init__(self, feature_names: Sequence[str], *, embargo_days: int = 1, window_days: int = 10,
                 min_window_trades: int = 30, alpha: float = 0.01, eta0: float = 0.02,
                 epochs_per_day: int = 3, min_improvement: float = 0.0, seed: int = 0) -> None:
        if embargo_days < 0 or window_days < 1 or epochs_per_day < 1:
            raise ValueError("need embargo_days >= 0, window_days >= 1, epochs_per_day >= 1")
        self.feature_names = [str(c) for c in feature_names]
        self.embargo_days = int(embargo_days)
        self.window_days = int(window_days)
        self.min_window_trades = int(min_window_trades)
        self.alpha, self.eta0 = float(alpha), float(eta0)
        self.epochs_per_day = int(epochs_per_day)
        self.min_improvement = float(min_improvement)
        self.seed = int(seed)
        self._rng = np.random.default_rng(seed)
        self._days: list[int] = []                                   # completed days, in order
        self._pending: dict[int, tuple[np.ndarray, np.ndarray]] = {}  # day -> (X, y) awaiting the embargo
        self._scores: dict[int, dict[str, Any]] = {}                 # day -> out-of-sample score record
        self._scaler = StandardScaler()
        self._clf = SGDClassifier(loss="log_loss", penalty="l2", alpha=self.alpha, learning_rate="constant",
                                  eta0=self.eta0, random_state=seed)
        self._challenger_days: list[int] = []
        self._live: dict[str, Any] | None = None                     # {"scaler","clf","trained_days","version"}
        self._n_pos = 0
        self._n = 0
        self.live_version = 0                                        # 0 = base-rate incumbent
        self.decisions: list[dict[str, Any]] = []

    # ---------------------------------------------------------------- introspection
    @property
    def completed_days(self) -> list[int]:
        return list(self._days)

    @property
    def challenger_trained_days(self) -> list[int]:
        return list(self._challenger_days)

    @property
    def live_trained_days(self) -> list[int]:
        """Days whose outcomes the live model's weights were fitted on (empty = base-rate only)."""
        return list(self._live["trained_days"]) if self._live is not None else []

    @property
    def base_rate_days(self) -> list[int]:
        """Days whose outcomes feed the running base rate (same embargoed release as training)."""
        return list(self._challenger_days)

    def history(self) -> list[dict[str, Any]]:
        """One record per completed day: who predicted it and how well (all out-of-sample)."""
        return [dict(self._scores[d]) for d in self._days]

    # ------------------------------------------------------------------- prediction
    def _base_rate(self) -> float:
        return (self._n_pos + 1.0) / (self._n + 2.0)

    def _matrix(self, X) -> np.ndarray:
        A, _ = to_matrix(X, self.feature_names)
        return A

    @staticmethod
    def _transform(scaler: StandardScaler, A: np.ndarray) -> np.ndarray:
        Z = np.nan_to_num(scaler.transform(A), nan=0.0, posinf=CLIP_SD, neginf=-CLIP_SD)   # NaN -> running mean
        return np.clip(Z, -CLIP_SD, CLIP_SD)

    def _predict_live(self, A: np.ndarray) -> np.ndarray:
        if self._live is None:
            return np.full(A.shape[0], self._base_rate())
        return clip_proba(self._live["clf"].predict_proba(self._transform(self._live["scaler"], A))[:, 1])

    def _predict_challenger(self, A: np.ndarray) -> np.ndarray | None:
        if not self._challenger_days or not hasattr(self._clf, "coef_"):
            return None
        return clip_proba(self._clf.predict_proba(self._transform(self._scaler, A))[:, 1])

    def predict_proba(self, X, day: int | None = None) -> np.ndarray:
        """Live P(net win) for candidates of the CURRENT (not yet completed) trading day.

        Passing ``day`` enables the guard: asking for a day that is already completed raises,
        because its outcomes may already have influenced the model.
        """
        if day is not None and self._days and int(day) <= self._days[-1]:
            raise ValueError(f"day {day} is not after the last completed day {self._days[-1]}: "
                             "predictions must be made before the day's outcomes are fed back")
        return self._predict_live(self._matrix(X))

    # ----------------------------------------------------------------------- update
    def update_day(self, day: int, X, y) -> dict[str, Any]:
        """Feed back one COMPLETED trading day (all of its candidate trades and outcomes).

        Order of operations (this order is what makes the causality invariant hold):
          1. score the day with the current live and challenger models (out-of-sample);
          2. release the day that left the embargo and ``partial_fit`` the challenger on it;
          3. apply the replacement rule using only scores of days that left the embargo.
        Returns the decision record (also appended to ``decisions``).
        """
        day = int(day)
        if self._days and day <= self._days[-1]:
            raise ValueError(f"days must be fed in strictly increasing order (got {day} after {self._days[-1]})")
        A = self._matrix(X)
        y = np.asarray(y).astype(np.int64)
        if A.shape[0] != y.size or y.size == 0:
            raise ValueError("X and y must be non-empty and the same length")
        if np.any((y != 0) & (y != 1)):
            raise ValueError("y must be binary 0/1")
        i = len(self._days)
        self._days.append(day)
        self._pending[day] = (A, y)

        # 1. out-of-sample scores for this day
        p_live, p_ch, p_base = self._predict_live(A), self._predict_challenger(A), self._base_rate()
        live_days = self.live_trained_days
        self._scores[day] = {
            "day": day, "n": int(y.size), "live_version": self.live_version,
            "live_trained_through": live_days[-1] if live_days else None,
            "challenger_trained_through": self._challenger_days[-1] if self._challenger_days else None,
            "se_live": float(np.sum((p_live - y) ** 2)),
            "se_challenger": None if p_ch is None else float(np.sum((p_ch - y) ** 2)),
            "se_baserate": float(np.sum((p_base - y) ** 2)),
            "brier_live": float(np.mean((p_live - y) ** 2)),
            "brier_challenger": None if p_ch is None else float(np.mean((p_ch - y) ** 2)),
        }

        # 2. embargoed release -> challenger training
        j = i - self.embargo_days
        if j >= 0:
            dj = self._days[j]
            Aj, yj = self._pending.pop(dj)
            self._scaler.partial_fit(Aj)
            Z = self._transform(self._scaler, Aj)
            for _ in range(self.epochs_per_day):
                order = self._rng.permutation(yj.size)
                self._clf.partial_fit(Z[order], yj[order], classes=np.array([0, 1]))
            self._challenger_days.append(dj)
            self._n_pos += int(yj.sum())
            self._n += int(yj.size)

        # 3. replacement rule on embargo-released scores only
        decision: dict[str, Any] = {"day": day, "action": "insufficient_history", "live_version": self.live_version,
                                    "brier_live": None, "brier_challenger": None, "window_days": 0,
                                    "window_trades": 0, "challenger_trained_through":
                                        self._challenger_days[-1] if self._challenger_days else None}
        usable = [d for d in self._days[: max(0, j + 1)] if self._scores[d]["se_challenger"] is not None]
        window = usable[-self.window_days:]
        ntr = sum(self._scores[d]["n"] for d in window)
        decision.update(window_days=len(window), window_trades=int(ntr))
        if len(window) >= self.window_days and ntr >= self.min_window_trades:
            b_live = sum(self._scores[d]["se_live"] for d in window) / ntr
            b_ch = sum(self._scores[d]["se_challenger"] for d in window) / ntr
            decision.update(brier_live=b_live, brier_challenger=b_ch, window_first=window[0], window_last=window[-1])
            if b_ch < b_live - self.min_improvement:
                self.live_version += 1
                self._live = {"scaler": copy.deepcopy(self._scaler), "clf": copy.deepcopy(self._clf),
                              "trained_days": tuple(self._challenger_days), "version": self.live_version}
                decision.update(action="accept", live_version=self.live_version)
            else:
                decision["action"] = "reject"
        self.decisions.append(decision)
        return decision

    def run(self, X, y, day) -> np.ndarray:
        """Replay a whole dataset chronologically. Returns the live out-of-sample probability
        for every row (each day is predicted BEFORE its outcomes are fed back)."""
        A = self._matrix(X)
        y = np.asarray(y)
        day = np.asarray(day)
        out = np.full(y.size, math.nan)
        for d in np.unique(day):
            rows = np.flatnonzero(day == d)
            out[rows] = self.predict_proba(A[rows], day=int(d))
            self.update_day(int(d), A[rows], y[rows])
        return out
