"""Entry rules that work in every session (Tokyo, London, New York). Simulation only.

Each signal is named ``<rule>@<SESSION>`` so that the learner keeps a separate score for the
same rule in each session and can bench it in one while trading it in another.

Rules (fixed before any test; see research/PREREGISTRATION_cycle_004.md):

``sorb``  Session opening-range breakout. The opening range is the first 30 minutes of the
          session. Long on the first close above it, short on the first close below it; at most
          one signal per direction per session. Stop = the middle of the range or 1 ATR from
          the close, whichever is further.

``noise`` Noise-band momentum, after Zarattini, Aziz and Barbon (2024), adapted to sessions and
          to a fixed bracket. The band is session open x (1 +/- the average absolute move from
          the open at this minute over the previous 14 same sessions). Checked only on the
          half-hour marks. Long when the close is above the band and it was not above it at the
          previous mark (short mirrored). Stop = the band edge or the session VWAP, whichever is
          further from the close.

A decision at row i uses rows 0..i only and is taken at the close of bar i.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from mesone.core.types import Bars, Signal
from mesone.strategies.common import common_for

from .clock import ENTRY_FROM_MIN, ENTRY_UNTIL_BEFORE_END, LATE, LENGTH, NAMES

EXPIRY_BARS = 3


def _first_in_session(flag: np.ndarray, sid: np.ndarray) -> np.ndarray:
    cnt = pd.Series(flag.astype(np.int64)).groupby(sid).cumsum().to_numpy()
    return flag & (cnt == 1)


def _decision_ok(frame: pd.DataFrame) -> np.ndarray:
    code = frame["sess_code"].to_numpy(); sm = frame["sess_minute"].to_numpy()
    length = np.array([LENGTH[k] for k in range(4)])[code]
    # the fill is on the NEXT bar, which must itself be inside the entry window
    return (code != LATE) & (sm + 1 >= ENTRY_FROM_MIN) & (sm + 1 < length - ENTRY_UNTIL_BEFORE_END) \
        & np.isfinite(frame["atr14"].to_numpy())


def _signal(i: int, side: int, rule: str, stop_level: float, bars: Bars, frame_np: dict[str, np.ndarray],
            model_cols: list[str], extra: dict[str, float]) -> Signal | None:
    if not math.isfinite(stop_level):
        return None
    stop = math.floor(stop_level) if side == 1 else math.ceil(stop_level)       # round away from the entry
    close = int(bars.c[i])
    risk = side * (close - stop)
    cm = common_for(bars.symbol)
    if risk < cm.min_risk_ticks or risk > cm.max_risk_ticks:
        return None
    feats: dict[str, float] = {}
    nan_count = 0
    for k in model_cols:
        x = float(frame_np[k][i])
        if math.isfinite(x):
            feats[k] = x
        else:
            feats[k] = 0.0; nan_count += 1
    feats["_nan_count"] = float(nan_count)
    feats["risk_atr_at_decision"] = float(risk / frame_np["atr14"][i])
    for k, x in extra.items():
        feats[k] = float(x) if math.isfinite(float(x)) else 0.0
    name = f"{rule}@{NAMES[int(frame_np['sess_code'][i])]}"
    return Signal(decision_idx=int(i), side=int(side), strategy=name, stop_ticks=int(stop), level_ticks=None,
                  target_hint_ticks=None, max_reward_ticks=None, expiry_bars=EXPIRY_BARS, features=feats)


def session_signals(bars: Bars, frame: pd.DataFrame, model_cols: list[str], noise_stop: str = "further") -> list[Signal]:
    """All `sorb` and `noise` signals, ordered by decision bar.

    `noise_stop`: "further" (cycle 004: the band edge or VWAP, whichever is further from the close) or
    "nearer" (as in the published method: whichever is nearer)."""
    if noise_stop not in ("further", "nearer"):
        raise ValueError("noise_stop must be 'further' or 'nearer'")
    c = bars.c.astype(np.float64)
    fn = {k: frame[k].to_numpy() for k in frame.columns}
    ok = _decision_ok(frame)
    sid = fn["sid"]; atr = fn["atr14"]; sm = fn["sess_minute"]
    out: list[Signal] = []

    # ---- sorb -------------------------------------------------------------------------------------
    orh, orl = fn["or_high_ticks"], fn["or_low_ticks"]
    with np.errstate(invalid="ignore"):
        up = np.isfinite(orh) & (c > orh)
        dn = np.isfinite(orl) & (c < orl)
    f_up, f_dn = _first_in_session(up, sid), _first_in_session(dn, sid)
    for i in np.flatnonzero((f_up | f_dn) & ok):
        i = int(i); side = 1 if f_up[i] else -1
        mid = (orh[i] + orl[i]) / 2.0
        vol_stop = c[i] - side * atr[i]
        stop = min(mid, vol_stop) if side == 1 else max(mid, vol_stop)
        level = orh[i] if side == 1 else orl[i]
        s = _signal(i, side, "sorb", stop, bars, fn, model_cols,
                    {"setup_strength_atr": side * (c[i] - level) / atr[i], "setup_width_atr": (orh[i] - orl[i]) / atr[i]})
        if s is not None:
            out.append(s)

    # ---- noise ------------------------------------------------------------------------------------
    so, nz, vwap = fn["sess_open_ticks"], fn["noise_frac"], fn["sess_vwap_ticks"]
    upper, lower = so * (1.0 + nz), so * (1.0 - nz)
    mark = ((sm + 1) % 30 == 0) & np.isfinite(nz)
    marks = np.flatnonzero(mark)
    state = np.zeros(len(c), dtype=np.int64)                   # +1 above the band, -1 below, 0 inside
    with np.errstate(invalid="ignore"):
        state[marks] = np.where(c[marks] > upper[marks], 1, np.where(c[marks] < lower[marks], -1, 0))
    prev_state = np.zeros(len(c), dtype=np.int64)
    if len(marks) > 1:
        same = sid[marks[1:]] == sid[marks[:-1]]
        prev_state[marks[1:]] = np.where(same, state[marks[:-1]], 0)
    for i in marks[(state[marks] != 0) & (state[marks] != prev_state[marks]) & ok[marks]]:
        i = int(i); side = int(state[i])
        edge = upper[i] if side == 1 else lower[i]
        lo_, hi_ = min(edge, vwap[i]), max(edge, vwap[i])
        stop = (lo_ if side == 1 else hi_) if noise_stop == "further" else (hi_ if side == 1 else lo_)
        s = _signal(i, side, "noise", stop, bars, fn, model_cols,
                    {"setup_strength_atr": side * (c[i] - edge) / atr[i], "setup_width_atr": (upper[i] - lower[i]) / atr[i]})
        if s is not None:
            out.append(s)

    out.sort(key=lambda s: (s.decision_idx, s.strategy))
    return out
