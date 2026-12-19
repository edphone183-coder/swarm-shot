"""Bar series ("charts") at several timeframes, in one shape for the research loop."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from mesone.daily.data import RAW, load_qqq, load_spy


@dataclass
class Series:
    name: str
    t: np.ndarray                 # datetime64 (bar open for intraday, date for daily/weekly)
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    v: np.ndarray
    usd_per_point: float
    tick: float
    max_hold: int
    min_stop: float = 0.0
    intraday: bool = False
    last_of_day: np.ndarray | None = None      # intraday: exit at the close of this bar at the latest
    context: dict[str, np.ndarray] = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.c)


def _rsi(c: pd.Series, n: int) -> pd.Series:
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d).clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def _qqq_volume() -> pd.Series:
    q = pd.read_csv(RAW / "hf_qqq_daily" / "QQQ_data.csv", parse_dates=["timestamp"])
    return q.set_index("timestamp")["volume"].astype(float)


def _spy_volume() -> pd.Series:
    s = pd.read_json(RAW / "hf_spy_daily" / "train.jsonl", lines=True)
    mult = {"K": 1e3, "M": 1e6, "B": 1e9}
    v = s["Vol."].astype(str).map(lambda x: float(x[:-1]) * mult[x[-1]] if x[-1:] in mult else np.nan)
    return pd.Series(v.to_numpy(), index=pd.to_datetime(s["Date"]))


def _weekly_context(dates: np.ndarray, close: np.ndarray) -> dict[str, np.ndarray]:
    """Last COMPLETED week's distance from its 40-week average and weekly RSI(14), known from the next day on."""
    d = pd.Series(close, index=pd.DatetimeIndex(dates))
    w = d.resample("W-FRI").last().dropna()
    dist = w / w.rolling(40, min_periods=20).mean() - 1
    rsi = _rsi(w, 14)
    last_day = d.index.to_series().resample("W-FRI").last().dropna()       # last trading day of each week
    known = pd.DataFrame({"wk_dist_sma40": dist, "wk_rsi14": rsi}).reindex(last_day.index)
    known.index = last_day.loc[known.index].to_numpy()
    out = known.reindex(d.index, method=None).shift(1)       # value becomes usable the day AFTER the week's last day
    out = out.ffill()
    return {k: out[k].to_numpy() for k in out}


def daily(market: str) -> Series:
    b = load_qqq() if market == "QQQ" else load_spy()
    vol = (_qqq_volume() if market == "QQQ" else _spy_volume()).groupby(level=0).last()
    v = vol.reindex(pd.DatetimeIndex(b.date)).to_numpy(float)
    ctx = _weekly_context(b.date, b.c)
    ctx["day_of_week"] = pd.DatetimeIndex(b.date).dayofweek.to_numpy(float)
    return Series(f"{market}_1d", b.date, b.o, b.h, b.l, b.c, v, b.usd_per_point, b.tick, max_hold=20, context=ctx)


def weekly(market: str = "QQQ") -> Series:
    b = load_qqq() if market == "QQQ" else load_spy()
    vol = (_qqq_volume() if market == "QQQ" else _spy_volume()).groupby(level=0).last()
    df = pd.DataFrame({"o": b.o, "h": b.h, "l": b.l, "c": b.c,
                       "v": vol.reindex(pd.DatetimeIndex(b.date)).to_numpy(float)}, index=pd.DatetimeIndex(b.date))
    w = df.resample("W-FRI").agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum"}).dropna(subset=["c"])
    return Series(f"{market}_1w", w.index.to_numpy("datetime64[D]"), *(w[k].to_numpy(float) for k in ("o", "h", "l", "c", "v")),
                  b.usd_per_point, b.tick, max_hold=12)


def intraday_nq(minutes: int, years: list[int] | None = None) -> Series:
    """New York session bars (09:30-16:00 ET) built from NQ 1-minute bars; MNQ economics."""
    from mesone.data.hf_nq import load_hf_nq
    raw = load_hf_nq(years=years)
    et = pd.DatetimeIndex(pd.to_datetime(raw.ts, unit="s", utc=True)).tz_convert("America/New_York")
    mins = et.hour * 60 + et.minute
    keep = (mins >= 570) & (mins < 960)
    et, mins = et[keep], mins[keep]
    q = 0.25
    df = pd.DataFrame({"day": et.normalize().tz_localize(None), "bucket": (mins - 570) // minutes,
                       "o": raw.o[keep] * q, "h": raw.h[keep] * q, "l": raw.l[keep] * q, "c": raw.c[keep] * q,
                       "v": raw.v[keep].astype(float)})
    g = df.groupby(["day", "bucket"], sort=True).agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"), v=("v", "sum")).reset_index()
    # drop thin days (holidays / half days / gaps): keep days with at least 90% of the session's bars
    full = int(np.ceil(390 / minutes))
    n_per_day = g.groupby("day")["bucket"].transform("size")
    g = g[n_per_day >= int(0.9 * full)].reset_index(drop=True)
    t = (g["day"] + pd.to_timedelta(570 + g["bucket"] * minutes, unit="min")).to_numpy("datetime64[m]")
    last = (g["day"] != g["day"].shift(-1)).to_numpy()
    # daily context from PREVIOUS completed sessions only
    dclose = g.groupby("day")["c"].last()
    dctx = pd.DataFrame({"prev_day_dist_sma200": dclose / dclose.rolling(200, min_periods=100).mean() - 1,
                         "prev_day_rsi14": _rsi(dclose, 14)}).shift(1)
    ctx = {k: dctx[k].reindex(g["day"]).to_numpy(float) for k in dctx}
    ctx["minutes_since_open"] = (g["bucket"] * minutes).to_numpy(float)
    return Series(f"NQ_{minutes}m", t, *(g[k].to_numpy(float) for k in ("o", "h", "l", "c", "v")), 2.0, 0.25,
                  max_hold=16 if minutes == 15 else 7, min_stop=6.0, intraday=True, last_of_day=last, context=ctx)
