"""The adaptive learner: praise for money made, a scolding for money lost, and no peeking.

How it works, one trading day at a time (test first, then train, so every decision it makes is
out of sample):

1. MORNING. For every candidate and every trade shape it predicts the chance of a net win, using
   only what it has learned from earlier days.
2. DURING THE DAY. One position at a time, in time order, it takes a candidate or skips it
   according to its policy. The decision is recorded before any outcome is looked at.
3. EVENING. Outcomes are released and it learns:
   * every trade it TOOK earns a reward: +R for a win ("praise"), ``scold_factor`` x R for a
     loss ("scolding"). Each strategy-and-shape pair ("arm") keeps a fading average of its
     rewards. An arm whose average falls below ``bench_below`` is benched: the bot stops making
     that mistake;
   * a benched arm is watched on paper and comes back only when its recent paper results turn
     positive;
   * the win-probability models are updated on what every candidate would have done, with extra
     weight on big results and ``scold_factor`` times more on the bot's own losing trades;
   * its probabilities are re-calibrated against what actually happened.

Nothing here predicts with information from the future: the state used on day D was last changed
on the evening of day D-1 (``tests/test_learning.py`` checks this by scrambling the future).

The learner cannot create an edge. If nothing in the features predicts outcomes it converges on
skipping, and whatever it still trades loses about the cost of trading.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from mesone.learning.geometry import CandidateTable


@dataclass(frozen=True)
class LearnerConfig:
    policy: str = "profit_first"       # "profit_first" | "win_rate_first"
    burn_in_days: int = 60             # watch and learn only; no trades
    scold_factor: float = 2.0          # a loss counts this many times a win of the same size
    ev_margin_r: float = 0.02          # profit_first: predicted expectancy must exceed this (in R)
    win_rate_floor: float = 0.70       # win_rate_first: predicted win chance must reach this
    learning_rate: float = 0.02
    l2: float = 1e-3
    feature_halflife_days: float = 60.0
    arm_halflife_trades: float = 200.0
    arm_min_trades: int = 30
    bench_below: float = -0.05         # fading average reward (R) under which an arm is benched
    paper_window: int = 100            # paper results needed (and averaged) to un-bench an arm
    calib_bins: int = 10
    calib_prior: float = 20.0
    calib_halflife_obs: float = 2000.0
    stat_halflife_obs: float = 2000.0
    use_features: bool = True          # False = "shape only" baseline: no market features at all
    multi_day: bool = False            # trades may last past the day: one position at a time ACROSS days,
                                       # and nothing is learned from a candidate until all its outcomes are over
    clip: float = 5.0

    def __post_init__(self) -> None:
        if self.policy not in ("profit_first", "win_rate_first"):
            raise ValueError("policy must be 'profit_first' or 'win_rate_first'")
        if self.scold_factor < 1.0:
            raise ValueError("scold_factor must be >= 1")


@dataclass
class LearnerResult:
    taken_row: np.ndarray               # candidate index of each trade taken, in time order
    taken_geom: np.ndarray              # geometry index of each trade taken
    taken_p: np.ndarray                 # predicted win chance frozen at the decision
    taken_ev: np.ndarray                # predicted expectancy (R) frozen at the decision
    praise_count: int = 0
    scold_count: int = 0
    praise_total_r: float = 0.0
    scold_total_r: float = 0.0          # sum of scold_factor x R over losing trades (negative)
    bench_events: list[dict[str, Any]] = field(default_factory=list)
    arms: dict[str, dict[str, Any]] = field(default_factory=dict)
    days_traded: int = 0
    days_seen: int = 0
    top_weights: dict[str, list[tuple[str, float]]] = field(default_factory=dict)


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


class AdaptiveLearner:
    def __init__(self, table: CandidateTable, config: LearnerConfig | None = None) -> None:
        self.t = table
        self.cfg = config or LearnerConfig()
        n, G = table.valid.shape
        d = table.X.shape[1] if self.cfg.use_features else 0
        S = len(table.strategies)
        self.G, self.S, self.d = G, S, d
        # model: logit P(win) = logit(no-skill chance) + bias[g, s] + w[g] . x
        self.w = np.zeros((G, d))
        self.b = np.zeros((G, S))
        # fading feature statistics for standardising
        self.mu = np.zeros(d); self.var = np.ones(d); self.stat_n = 0.0
        # calibration: fading counts of predictions and wins per probability bin, per geometry
        self.cal_n = np.zeros((G, self.cfg.calib_bins)); self.cal_w = np.zeros((G, self.cfg.calib_bins))
        # realised win size relative to plan, and realised loss size, per geometry (fading)
        self.win_ratio = np.ones(G); self.loss_size = np.ones(G)
        self.wr_n = np.zeros(G); self.ls_n = np.zeros(G)
        # arms
        self.arm_reward = np.zeros((S, G)); self.arm_n = np.zeros((S, G), dtype=np.int64)
        self.benched = np.zeros((S, G), dtype=bool)
        self.paper: list[list[list[float]]] = [[[] for _ in range(G)] for _ in range(S)]

    # ------------------------------------------------------------------ prediction (morning)
    def _standardise(self, X: np.ndarray) -> np.ndarray:
        if self.d == 0:
            return np.zeros((len(X), 0))
        Z = (X - self.mu) / np.sqrt(np.maximum(self.var, 1e-12))
        Z = np.where(np.isfinite(Z), Z, 0.0)             # missing feature -> its average
        return np.clip(Z, -self.cfg.clip, self.cfg.clip)

    def _raw_p(self, Z: np.ndarray, rows: np.ndarray) -> np.ndarray:
        t = self.t
        base = _logit(np.where(np.isfinite(t.p_noskill[rows]), t.p_noskill[rows], 0.5))
        lin = (Z @ self.w.T) if self.d else 0.0
        return _sigmoid(base + self.b[:, t.strategy[rows]].T + lin)

    def _calibrate(self, p: np.ndarray) -> np.ndarray:
        c = self.cfg
        out = np.empty_like(p)
        bins = np.minimum((p * c.calib_bins).astype(int), c.calib_bins - 1)
        for g in range(self.G):
            n = self.cal_n[g][bins[:, g]]
            w = self.cal_w[g][bins[:, g]]
            out[:, g] = (w + c.calib_prior * p[:, g]) / (n + c.calib_prior)      # shrink to the model when data is thin
        return out

    def predict(self, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(calibrated win chance, predicted expectancy in R), both (len(rows), G)."""
        Z = self._standardise(self.t.X[rows]) if self.d else np.zeros((len(rows), 0))
        p = self._calibrate(self._raw_p(Z, rows))
        rr = np.where(np.isfinite(self.t.planned_rr[rows]), self.t.planned_rr[rows], 0.0)
        ev = p * rr * self.win_ratio - (1.0 - p) * self.loss_size
        return p, ev

    # ------------------------------------------------------------------ learning (evening)
    def _fade(self, old: float | np.ndarray, new: float | np.ndarray, halflife: float, k: float = 1.0):
        a = 1.0 - 0.5 ** (k / halflife)
        return old + a * (new - old)

    def _learn(self, rows: np.ndarray, taken: dict[int, int]) -> tuple[int, int, float, float, list[dict]]:
        t, c = self.t, self.cfg
        events: list[dict] = []
        Z = self._standardise(t.X[rows]) if self.d else np.zeros((len(rows), 0))
        p_raw = self._raw_p(Z, rows)
        praise_n = scold_n = 0
        praise_r = scold_r = 0.0
        for g in range(self.G):
            ok = t.valid[rows, g]
            if not ok.any():
                continue
            yy, rr_ = t.y[rows, g][ok], t.r[rows, g][ok]
            # --- calibration and realised sizes (fading) ---
            decay = 0.5 ** (ok.sum() / c.calib_halflife_obs)
            self.cal_n[g] *= decay; self.cal_w[g] *= decay
            bins = np.minimum((p_raw[ok, g] * c.calib_bins).astype(int), c.calib_bins - 1)
            np.add.at(self.cal_n[g], bins, 1.0); np.add.at(self.cal_w[g], bins, yy)
            wins = yy > 0.5
            plan = t.planned_rr[rows, g][ok]
            if wins.any():
                ratio = float(np.mean(rr_[wins] / np.maximum(plan[wins], 1e-9)))
                self.win_ratio[g] = ratio if self.wr_n[g] == 0 else self._fade(self.win_ratio[g], ratio, c.stat_halflife_obs, wins.sum())
                self.wr_n[g] += wins.sum()
            if (~wins).any():
                size = float(np.mean(-rr_[~wins]))
                self.loss_size[g] = size if self.ls_n[g] == 0 else self._fade(self.loss_size[g], size, c.stat_halflife_obs, (~wins).sum())
                self.ls_n[g] += (~wins).sum()
            # --- model update: one gradient step per outcome, weighted ---
            weight = 1.0 + np.abs(rr_)
            idx_ok = np.flatnonzero(ok)
            for k, local in enumerate(idx_ok):
                if taken.get(int(rows[local])) == g and yy[k] < 0.5:
                    weight[k] *= c.scold_factor                         # the bot's own mistake counts more
            err = (yy - p_raw[ok, g]) * weight
            s_codes = t.strategy[rows][ok]
            np.add.at(self.b[g], s_codes, c.learning_rate * err)
            self.b[g] *= (1.0 - c.learning_rate * c.l2)
            if self.d:
                step = c.learning_rate * (err @ Z[ok])
                norm = float(np.linalg.norm(step))
                if norm > 0.5:                                          # one day can never swing the model wildly
                    step *= 0.5 / norm
                self.w[g] += step
                self.w[g] *= (1.0 - c.learning_rate * c.l2)
            # --- paper record of every arm (un-scolded), for un-benching ---
            for k in range(ok.sum()):
                lst = self.paper[int(s_codes[k])][g]
                lst.append(float(rr_[k]))
                if len(lst) > c.paper_window:
                    del lst[0]
        # --- praise and scolding for the trades actually taken ---
        for row, g in taken.items():
            s = int(t.strategy[row]); R = float(t.r[row, g])
            if R > 0:
                reward = R; praise_n += 1; praise_r += reward
            else:
                reward = c.scold_factor * R; scold_n += 1; scold_r += reward
            self.arm_reward[s, g] = reward if self.arm_n[s, g] == 0 else self._fade(self.arm_reward[s, g], reward, c.arm_halflife_trades)
            self.arm_n[s, g] += 1
            if (not self.benched[s, g]) and self.arm_n[s, g] >= c.arm_min_trades and self.arm_reward[s, g] < c.bench_below:
                self.benched[s, g] = True
                events.append({"day": int(t.day[row]), "arm": f"{t.strategies[s]}|{t.geometries[g]}", "event": "benched",
                               "fading_reward_r": round(float(self.arm_reward[s, g]), 4), "trades": int(self.arm_n[s, g])})
        day = int(t.day[rows[0]])
        for s in range(self.S):
            for g in range(self.G):
                if self.benched[s, g] and len(self.paper[s][g]) >= c.paper_window and float(np.mean(self.paper[s][g])) > 0:
                    self.benched[s, g] = False
                    self.arm_reward[s, g] = 0.0; self.arm_n[s, g] = 0          # a fresh start, earned on paper
                    events.append({"day": day, "arm": f"{t.strategies[s]}|{t.geometries[g]}", "event": "reinstated",
                                   "paper_mean_r": round(float(np.mean(self.paper[s][g])), 4)})
        # --- feature statistics last, so today's values never standardised today's predictions ---
        if self.d:
            X = t.X[rows]
            m = np.nanmean(np.where(np.isfinite(X), X, np.nan), axis=0)
            v = np.nanvar(np.where(np.isfinite(X), X, np.nan), axis=0)
            have = np.isfinite(m)
            if self.stat_n == 0:
                self.mu[have] = m[have]; self.var[have] = np.maximum(v[have], 1e-12)
            else:
                spread = np.maximum(v[have] + (m[have] - self.mu[have]) ** 2, 1e-12)   # around the OLD average
                self.var[have] = self._fade(self.var[have], spread, c.feature_halflife_days)
                self.mu[have] = self._fade(self.mu[have], m[have], c.feature_halflife_days)
            self.stat_n += 1
        return praise_n, scold_n, praise_r, scold_r, events

    # ------------------------------------------------------------------ the day loop
    def run(self) -> LearnerResult:
        t, c = self.t, self.cfg
        days, starts = np.unique(t.day, return_index=True)
        if np.any(np.diff(t.day) < 0) or np.any(np.diff(t.decision_idx) < 0):
            raise ValueError("candidates must be in time order")
        ends = np.append(starts[1:], len(t.day))
        rows_t: list[int] = []; geom_t: list[int] = []; p_t: list[float] = []; ev_t: list[float] = []
        res = LearnerResult(np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0), np.zeros(0))
        carry_busy = -1
        pending: list[tuple[int, int | None]] = []              # multi_day: candidates whose outcome is not over yet
        last_exit = np.where(t.valid, t.exit_idx, t.decision_idx[:, None]).max(axis=1)

        def book(out) -> None:
            pn, sn, pr, sr, ev_list = out
            res.praise_count += pn; res.scold_count += sn; res.praise_total_r += pr; res.scold_total_r += sr
            res.bench_events.extend(ev_list)

        for di, (a, b) in enumerate(zip(starts, ends)):
            rows = np.arange(a, b)
            taken: dict[int, int] = {}
            if c.multi_day and pending:
                now = int(t.decision_idx[a])
                over = [x for x in pending if last_exit[x[0]] < now]
                if over:
                    pending = [x for x in pending if last_exit[x[0]] >= now]
                    book(self._learn(np.array([r for r, _ in over], dtype=np.int64), {r: g for r, g in over if g is not None}))
            if di >= c.burn_in_days:
                p, ev = self.predict(rows)                      # frozen before any of today's outcomes
                busy_until = carry_busy if c.multi_day else -1
                for k, row in enumerate(rows):
                    if t.decision_idx[row] <= busy_until:
                        continue
                    s = int(t.strategy[row])
                    ok = t.valid[row] & ~self.benched[s]
                    if c.policy == "profit_first":
                        ok = ok & (ev[k] > c.ev_margin_r)
                    else:
                        ok = ok & (p[k] >= c.win_rate_floor)
                    if not ok.any():
                        continue
                    g = int(np.argmax(np.where(ok, p[k], -1.0)))       # the shape most likely to win
                    taken[int(row)] = g
                    rows_t.append(int(row)); geom_t.append(g); p_t.append(float(p[k, g])); ev_t.append(float(ev[k, g]))
                    busy_until = int(t.exit_idx[row, g])
                carry_busy = busy_until
                if taken:
                    res.days_traded += 1
            if c.multi_day:
                pending.extend((int(r), taken.get(int(r))) for r in rows)
            else:
                book(self._learn(rows, taken))
            res.days_seen += 1
        res.taken_row = np.array(rows_t, dtype=np.int64); res.taken_geom = np.array(geom_t, dtype=np.int64)
        res.taken_p = np.array(p_t); res.taken_ev = np.array(ev_t)
        for s in range(self.S):
            for g in range(self.G):
                res.arms[f"{t.strategies[s]}|{t.geometries[g]}"] = {
                    "trades": int(self.arm_n[s, g]), "fading_reward_r": round(float(self.arm_reward[s, g]), 4),
                    "benched": bool(self.benched[s, g]),
                    "paper_mean_r": (round(float(np.mean(self.paper[s][g])), 4) if self.paper[s][g] else None)}
        if self.d:
            for g in range(self.G):
                order = np.argsort(-np.abs(self.w[g]))[:5]
                res.top_weights[t.geometries[g]] = [(t.feature_names[i], round(float(self.w[g, i]), 4)) for i in order]
        return res
