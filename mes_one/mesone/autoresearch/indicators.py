"""Indicator library. Every value at bar i uses bars 0..i only (tested). Scale-free where possible."""
from __future__ import annotations

import numpy as np
import pandas as pd

from mesone.autoresearch.series import Series, _rsi


def _atr(h: pd.Series, l: pd.Series, c: pd.Series, n: int) -> pd.Series:
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def _div(a, b):
    b = b.replace(0, np.nan) if isinstance(b, pd.Series) else b
    return a / b


def compute(s: Series) -> dict[str, np.ndarray]:
    o, h, l, c = (pd.Series(x) for x in (s.o, s.h, s.l, s.c))
    v = pd.Series(s.v)
    f: dict[str, pd.Series] = {}
    for n in (1, 5, 20, 60):
        f[f"ret_{n}"] = c / c.shift(n) - 1
    sma = {n: c.rolling(n, min_periods=n).mean() for n in (20, 50, 200)}
    for n, m in sma.items():
        f[f"dist_sma{n}"] = c / m - 1
    f["sma20_slope"] = sma[20] / sma[20].shift(5) - 1
    ema12, ema26 = c.ewm(span=12, adjust=False, min_periods=12).mean(), c.ewm(span=26, adjust=False, min_periods=26).mean()
    macd = ema12 - ema26
    f["macd"] = macd / c
    f["macd_hist"] = (macd - macd.ewm(span=9, adjust=False, min_periods=9).mean()) / c
    f["rsi2"], f["rsi14"] = _rsi(c, 2), _rsi(c, 14)
    for n in (14, 5):
        ll, hh = l.rolling(n, min_periods=n).min(), h.rolling(n, min_periods=n).max()
        f[f"stoch_k{n}"] = _div(c - ll, hh - ll)
    sd20 = c.rolling(20, min_periods=20).std()
    f["bb_pctb"] = _div(c - (sma[20] - 2 * sd20), 4 * sd20)
    f["bb_width"] = 4 * sd20 / sma[20]
    tp = (h + l + c) / 3
    mad = tp.rolling(20, min_periods=20).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
    f["cci20"] = _div(tp - tp.rolling(20, min_periods=20).mean(), 0.015 * mad)
    atr14 = _atr(h, l, c, 14)
    f["atr14_rel"] = atr14 / c
    f["atr5_over_atr50"] = _div(_atr(h, l, c, 5), _atr(h, l, c, 50))
    up, dn = h.diff(), -l.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0)).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    ndm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0)).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    pdi, ndi = 100 * _div(pdm, atr14), 100 * _div(ndm, atr14)
    dx = 100 * _div((pdi - ndi).abs(), pdi + ndi)
    f["adx14"] = dx.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    f["di_diff"] = pdi - ndi
    for n in (20, 55):
        ll, hh = l.rolling(n, min_periods=n).min(), h.rolling(n, min_periods=n).max()
        f[f"donchian_pos{n}"] = _div(c - ll, hh - ll)
    f["dist_high252"] = c / h.rolling(252, min_periods=126).max() - 1
    lv = np.log(v.where(v > 0))
    f["volume_z20"] = _div(lv - lv.rolling(20, min_periods=20).mean(), lv.rolling(20, min_periods=20).std())
    obv = (np.sign(c.diff()).fillna(0) * v.fillna(0)).cumsum()
    f["obv_slope20"] = _div(obv - obv.shift(20), v.rolling(20, min_periods=20).sum())
    f["range_vs_atr"] = _div(h - l, atr14)
    f["close_location"] = _div(c - l, h - l)
    f["gap"] = o / c.shift() - 1
    sign = np.sign(c.diff()).fillna(0).to_numpy()
    streak = np.zeros(len(c))
    for i in range(1, len(c)):
        streak[i] = (streak[i - 1] + sign[i]) if sign[i] != 0 and np.sign(streak[i - 1]) in (0, sign[i]) else sign[i]
    f["streak"] = pd.Series(streak)
    base = (h.rolling(26, min_periods=26).max() + l.rolling(26, min_periods=26).min()) / 2
    conv = (h.rolling(9, min_periods=9).max() + l.rolling(9, min_periods=9).min()) / 2
    f["ichimoku_base_dist"] = c / base - 1
    f["ichimoku_conv_base"] = conv / base - 1
    out = {k: np.array(x.to_numpy(float), copy=True) for k, x in f.items()}
    out.update({k: np.array(x, float, copy=True) for k, x in s.context.items()})
    for k, x in out.items():
        x[~np.isfinite(x)] = np.nan
    return out
