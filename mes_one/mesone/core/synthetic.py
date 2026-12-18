"""SYNTHETIC bar generator for ENGINEERING TESTS ONLY.

These bars are not market data and results on them are not evidence about markets.
Two uses:
  * ``edge=0`` gives a driftless martingale with stochastic volatility and an intraday
    U-shaped volatility profile. Any strategy that shows positive expectancy BEFORE costs
    on this data reveals a look-ahead or accounting bug (the "null market" test).
  * ``edge>0`` plants short-horizon momentum so tests can confirm the pipeline is able to
    detect a real effect when one exists.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .types import Bars


def make_bars(days: int = 20, seed: int = 0, start: str = "2024-01-08", start_price_ticks: int = 20000,
              vol_ticks: float = 3.0, edge: float = 0.0, rth_only: bool = False, symbol: str = "MES") -> Bars:
    rng = np.random.default_rng(seed)
    ts_all, o_all, h_all, l_all, c_all, v_all = [], [], [], [], [], []
    price = float(start_price_ticks)
    date = pd.Timestamp(start).normalize()          # naive calendar date; localised per day (DST-safe)
    made = 0
    logvol = 0.0
    prev_ret = 0.0
    while made < days:
        if date.weekday() >= 5:
            date += pd.Timedelta(days=1)
            continue
        day = date.tz_localize("America/New_York")
        if rth_only:
            t0 = day + pd.Timedelta(hours=9, minutes=30)
            nbar = 390
        else:
            t0 = day - pd.Timedelta(hours=6)          # 18:00 ET previous calendar day
            nbar = 23 * 60
        idx = pd.date_range(t0, periods=nbar, freq="1min")
        mins = (idx.hour * 60 + idx.minute).to_numpy()
        rth = (mins >= 570) & (mins < 960)
        x = np.clip((mins - 570) / 390.0, 0, 1)
        season = np.where(rth, 1.0 + 1.2 * (2 * x - 1) ** 2, 0.45)
        for k in range(nbar):
            logvol = 0.985 * logvol + 0.08 * rng.standard_normal()
            sd = vol_ticks * season[k] * np.exp(logvol)
            nsub = 6
            steps = rng.standard_normal(nsub) * sd / np.sqrt(nsub) + edge * prev_ret / nsub
            path = price + np.cumsum(steps)
            op = price
            cl = path[-1]
            hi = max(op, path.max())
            lo = min(op, path.min())
            o_t, h_t, l_t, c_t = (int(round(z)) for z in (op, hi, lo, cl))
            h_t = max(h_t, o_t, c_t)
            l_t = min(l_t, o_t, c_t)
            ts_all.append(int(idx[k].timestamp()))
            o_all.append(o_t); h_all.append(h_t); l_all.append(l_t); c_all.append(c_t)
            v_all.append(int(max(1, rng.poisson(200 * season[k] ** 2))))
            prev_ret = cl - op
            price = float(c_t)
        made += 1
        date += pd.Timedelta(days=1)
    return Bars(symbol, np.array(ts_all), np.array(o_all), np.array(h_all), np.array(l_all),
                np.array(c_all), np.array(v_all), 60, f"synthetic(seed={seed},edge={edge})", True)
