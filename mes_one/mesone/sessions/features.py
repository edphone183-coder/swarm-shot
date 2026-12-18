"""Decision-time features that work in every session and on several timeframes.

Every column at row i uses bars 0..i only (checked by tests/test_sessions.py with the project's
truncation test). Distances are in units of recent volatility so that a quiet Tokyo night and a
fast New York morning are measured on the same scale; `vol_vs_usual` tells the learner how
today compares with the same session on the previous 20 days.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from mesone.core.timeutil import trading_day
from mesone.core.types import Bars

from .clock import LENGTH, et_minute, session_code, session_minute

NOISE_LOOKBACK = 14        # sessions, as in the published noise-band method
VOL_LOOKBACK = 20


def _roll_mean(x: np.ndarray, w: int) -> np.ndarray:
    return pd.Series(x).rolling(w).mean().to_numpy()


def _mom(c: np.ndarray, atr: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(c), np.nan)
    out[n:] = c[n:] - c[:-n]
    with np.errstate(invalid="ignore", divide="ignore"):
        return out / (atr * np.sqrt(n))


def session_frame(bars: Bars) -> pd.DataFrame:
    """One row per bar. Columns ending in `_ticks` are price levels for strategies, not model inputs."""
    o, h, l, c = (x.astype(np.float64) for x in (bars.o, bars.h, bars.l, bars.c))
    v = bars.v.astype(np.float64)
    n = len(c)
    m = et_minute(bars.ts)
    code = session_code(m)
    sm = session_minute(m, code)
    day = trading_day(bars.ts)
    key = day * 10 + code                                   # one id per (trading day, session)
    grp = pd.Series(key)
    first = np.ones(n, dtype=bool); first[1:] = key[1:] != key[:-1]
    sid = np.cumsum(first) - 1

    prev_c = np.concatenate([[c[0]], c[:-1]])
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c), np.abs(l - prev_c)))
    tr[first] = (h - l)[first]                              # no gap from the previous session in the first bar
    atr = _roll_mean(tr, 14)
    atr = np.where(atr > 0, atr, np.nan)

    s_open = pd.Series(np.where(first, o, np.nan)).ffill().to_numpy()
    s_high = pd.Series(h).groupby(sid).cummax().to_numpy()
    s_low = pd.Series(l).groupby(sid).cummin().to_numpy()
    pv = pd.Series((h + l + c) / 3.0 * v).groupby(sid).cumsum().to_numpy()
    vv = pd.Series(v).groupby(sid).cumsum().to_numpy()
    with np.errstate(invalid="ignore", divide="ignore"):
        vwap = np.where(vv > 0, pv / vv, c)

    # how busy is this session compared with the same session on the previous 20 days (past only)
    per = pd.DataFrame({"sid": sid, "code": code, "tr": tr}).groupby("sid").agg(code=("code", "first"), tr=("tr", "mean"))
    usual = per.groupby("code")["tr"].transform(lambda s: s.shift(1).rolling(VOL_LOOKBACK, min_periods=10).mean())
    usual_tr = usual.to_numpy()[sid]

    # noise band: average |move from the session open| at this minute over the previous 14 same sessions
    move = np.abs(c / s_open - 1.0)
    noise = np.full(n, np.nan)
    seq = per.groupby("code").cumcount().to_numpy()[sid]    # running number of this session within its kind
    for k in (0, 1, 2):
        idx = np.flatnonzero(code == k)
        if not len(idx):
            continue
        piv = pd.DataFrame({"s": seq[idx], "m": sm[idx], "x": move[idx]}).pivot_table(index="s", columns="m", values="x", aggfunc="last")
        avg = piv.shift(1).rolling(NOISE_LOOKBACK, min_periods=NOISE_LOOKBACK).mean()
        ri = avg.index.get_indexer(seq[idx]); ci = avg.columns.get_indexer(sm[idx])
        noise[idx] = avg.to_numpy()[ri, ci]

    # opening range = first 30 minutes of the session, exposed only once those 30 minutes are over
    in_or = sm < 30
    or_h = pd.Series(np.where(in_or, h, -np.inf)).groupby(sid).cummax().to_numpy()
    or_l = pd.Series(np.where(in_or, l, np.inf)).groupby(sid).cummin().to_numpy()
    or_n = pd.Series(in_or.astype(np.int64)).groupby(sid).cumsum().to_numpy()
    or_ok = (~in_or) & (or_n >= 25)                          # at least 25 of the 30 opening bars exist
    or_h = np.where(or_ok, or_h, np.nan); or_l = np.where(or_ok, or_l, np.nan)

    length = np.array([LENGTH[k] for k in range(4)])[code]
    path = pd.Series(np.abs(np.diff(c, prepend=c[0]))).rolling(30).sum().to_numpy()
    net30 = np.full(n, np.nan); net30[30:] = np.abs(c[30:] - c[:-30])
    with np.errstate(invalid="ignore", divide="ignore"):
        f = pd.DataFrame({
            "sess_code": code, "sess_minute": sm, "sid": sid, "day": day, "et_minute": m,
            "atr14": atr,
            "sess_open_ticks": s_open, "sess_high_ticks": s_high, "sess_low_ticks": s_low, "sess_vwap_ticks": vwap,
            "or_high_ticks": or_h, "or_low_ticks": or_l, "noise_frac": noise,
            "is_asia": (code == 0).astype(float), "is_london": (code == 1).astype(float), "is_ny": (code == 2).astype(float),
            "sess_progress": sm / length,
            "vol_vs_usual": np.where(usual_tr > 0, atr / usual_tr, np.nan),
            "move_from_open_atr": (c - s_open) / atr,
            "pos_in_sess_range": np.where(s_high > s_low, (c - s_low) / (s_high - s_low), 0.5),
            "sess_range_atr": (s_high - s_low) / atr,
            "vwap_dev_atr": (c - vwap) / atr,
            "mom5": _mom(c, atr, 5), "mom15": _mom(c, atr, 15), "mom60": _mom(c, atr, 60), "mom240": _mom(c, atr, 240),
            "eff30": np.where(path > 0, net30 / path, np.nan),
            "rel_volume": np.where(_roll_mean(v, 20) > 0, v / _roll_mean(v, 20), np.nan),
            "bar_range_atr": (h - l) / atr,
            "close_loc": np.where(h > l, (c - l) / (h - l), 0.5),
            "dow": pd.DatetimeIndex(pd.to_datetime(day.astype(str), format="%Y%m%d")).dayofweek.to_numpy().astype(float),
        })
    return f


MODEL_COLUMNS = ["is_asia", "is_london", "is_ny", "sess_progress", "vol_vs_usual", "move_from_open_atr",
                 "pos_in_sess_range", "sess_range_atr", "vwap_dev_atr", "mom5", "mom15", "mom60", "mom240",
                 "eff30", "rel_volume", "bar_range_atr", "close_loc", "dow"]
