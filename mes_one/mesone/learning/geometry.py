"""Trade shapes ("geometries") and the candidate table the adaptive learner works on.

A candidate is one strategy signal. For every candidate each geometry defines a bracket, and the
simulator tells what that bracket would have done (a shadow trade: simulated independently of
every other candidate, with the usual next-bar entry, costs and conservative fills).

Geometries, fixed a priori in research/PREREGISTRATION_cycle_003.md:

* ``net3.0`` / ``net1.4`` / ``net1.0`` keep the strategy's own stop and place the target for that
  reward-to-risk AFTER costs (``net3.0`` is the project's original rule);
* ``wide3_t1.5`` / ``wide3_t1.0`` / ``wide6_t2.0`` move the stop to 3x or 6x the strategy's own stop
  distance and put the target 1.5x, 1.0x or 2.0x that distance away. They are built to win often
  and lose big. With no skill a driftless market gives them about 67%, 75% and 75% wins.

The stop of a wide geometry is fixed before entry and never moved afterwards.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass

import numpy as np
import pandas as pd

from mesone.core.simulator import simulate_trade
from mesone.core.types import Bars, ExecConfig, Signal, Trade
from mesone.features import PRICE_LEVEL_COLUMNS
from mesone.models.dataset import forbidden_reason


@dataclass(frozen=True)
class Geometry:
    name: str
    net_rr: float | None = None        # "net" kind: target for this net reward-to-risk on the strategy's stop
    stop_mult: float | None = None     # "wide" kind: stop at stop_mult x structural distance ...
    target_mult: float | None = None   # ... and target at target_mult x structural distance
    min_net_rr: float = 0.10           # wide kind: refuse brackets whose net reward is under 10% of net risk


GEOMETRIES: tuple[Geometry, ...] = (
    Geometry("net3.0", net_rr=3.0),
    Geometry("net1.4", net_rr=1.4),
    Geometry("net1.0", net_rr=1.0),
    Geometry("wide3_t1.5", stop_mult=3.0, target_mult=1.5),
    Geometry("wide3_t1.0", stop_mult=3.0, target_mult=1.0),
    Geometry("wide6_t2.0", stop_mult=6.0, target_mult=2.0),
)


def shaped(sig: Signal, close_ticks: int, g: Geometry) -> Signal | None:
    """The signal as geometry ``g`` trades it (None if its own stop is not protective)."""
    if g.net_rr is not None:
        return sig
    r0 = sig.side * (close_ticks - sig.stop_ticks)
    if r0 <= 0:
        return None
    stop = close_ticks - sig.side * int(round(g.stop_mult * r0))
    target = close_ticks + sig.side * int(round(g.target_mult * r0))
    return dataclasses.replace(sig, stop_ticks=stop, target_hint_ticks=target, max_reward_ticks=None)


def config_for(base: ExecConfig, g: Geometry) -> ExecConfig:
    if g.net_rr is not None:
        return dataclasses.replace(base, min_rr=g.net_rr)
    return dataclasses.replace(base, min_rr=g.min_net_rr,
                               max_risk_ticks=int(round(base.max_risk_ticks * g.stop_mult)))


@dataclass
class CandidateTable:
    """Everything the learner may see, as arrays. Row = candidate, column = geometry.

    ``X`` holds decision-time features only. The outcome arrays (``y``, ``r``, ``net_cents``,
    ``pre_ticks``, ``exit_idx``) are released to the learner at the end of the candidate's day.
    """
    day: np.ndarray                 # (n,) trading day, non-decreasing
    decision_idx: np.ndarray        # (n,) bar index of the decision, non-decreasing
    strategy: np.ndarray            # (n,) int code into ``strategies``
    strategies: list[str]
    geometries: list[str]
    X: np.ndarray                   # (n, d) float, NaN allowed
    feature_names: list[str]
    valid: np.ndarray               # (n, g) bool: the bracket was accepted and filled
    y: np.ndarray                   # (n, g) 1.0 = net win
    r: np.ndarray                   # (n, g) net P&L / planned net risk
    net_cents: np.ndarray           # (n, g) net P&L, one contract
    pre_ticks: np.ndarray           # (n, g) P&L in ticks before costs
    planned_rr: np.ndarray          # (n, g) planned net reward / net risk
    p_noskill: np.ndarray           # (n, g) risk / (risk + reward): target-before-stop chance of a driftless walk
    exit_idx: np.ndarray            # (n, g) bar index of the exit
    signals: list[Signal] | None = None     # kept so chosen trades can be re-simulated and audited

    def __len__(self) -> int:
        return len(self.day)


def _feature_frame(signals: list[Signal], bars: Bars, feats: pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame([s.features for s in signals])
    keep = []
    for c in df.columns:
        if c in set(PRICE_LEVEL_COLUMNS) or forbidden_reason(c) is not None:
            continue
        if not pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c]):
            continue
        keep.append(c)
    X = df[keep].astype(np.float64)
    idx = np.array([s.decision_idx for s in signals])
    side = np.array([s.side for s in signals], dtype=np.float64)
    r0 = side * (bars.c[idx] - np.array([s.stop_ticks for s in signals]))
    atr = feats["atr14"].to_numpy(dtype=np.float64)[idx]
    X["side"] = side
    X["stop_in_atr"] = np.where(atr > 0, r0 / atr, np.nan)       # scale-free, comparable across markets and years
    X = X.replace([np.inf, -np.inf], np.nan)
    return X.loc[:, X.nunique(dropna=True) > 1]


def build_candidate_table(bars: Bars, feats: pd.DataFrame, signals: list[Signal], day: np.ndarray,
                          base_cfg: ExecConfig, inst, can_enter: np.ndarray, force_flat: np.ndarray,
                          geometries: tuple[Geometry, ...] = GEOMETRIES) -> CandidateTable:
    signals = sorted(signals, key=lambda s: (s.decision_idx, s.strategy))
    n, G = len(signals), len(geometries)
    names = sorted({s.strategy for s in signals})
    code = {k: i for i, k in enumerate(names)}
    valid = np.zeros((n, G), dtype=bool)
    y = np.full((n, G), np.nan); r = np.full((n, G), np.nan); net = np.full((n, G), np.nan)
    pre = np.full((n, G), np.nan); rr = np.full((n, G), np.nan); pn = np.full((n, G), np.nan)
    ex = np.full((n, G), -1, dtype=np.int64)
    cfgs = [config_for(base_cfg, g) for g in geometries]
    for i, s in enumerate(signals):
        close = int(bars.c[s.decision_idx])
        for j, g in enumerate(geometries):
            sg = shaped(s, close, g)
            if sg is None:
                continue
            t = simulate_trade(bars, sg, cfgs[j], inst, can_enter=can_enter, force_flat=force_flat)
            if not isinstance(t, Trade):
                continue
            valid[i, j] = True
            y[i, j] = 1.0 if t.net_pnl_cents > 0 else 0.0
            r[i, j] = t.net_pnl_cents / t.plan.net_risk_cents
            net[i, j] = t.net_pnl_cents
            pre[i, j] = t.pnl_ticks
            rr[i, j] = t.plan.planned_rr
            pn[i, j] = t.plan.risk_ticks / (t.plan.risk_ticks + t.plan.reward_ticks)
            ex[i, j] = t.exit_idx
    X = _feature_frame(signals, bars, feats)
    didx = np.array([s.decision_idx for s in signals], dtype=np.int64)
    return CandidateTable(day=day[didx].astype(np.int64), decision_idx=didx,
                          strategy=np.array([code[s.strategy] for s in signals], dtype=np.int64),
                          strategies=names, geometries=[g.name for g in geometries],
                          X=X.to_numpy(dtype=np.float64), feature_names=list(X.columns), valid=valid, y=y, r=r,
                          net_cents=net, pre_ticks=pre, planned_rr=rr, p_noskill=pn, exit_idx=ex, signals=signals)
