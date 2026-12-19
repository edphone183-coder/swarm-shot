"""Loaders for two third-party daily price files (see data/raw/hf_qqq_daily and hf_spy_daily PROVENANCE.md).

Prices are ETF prices. Futures economics are applied by a fixed multiplier: one MNQ contract is $2 per
Nasdaq-100 point and the index is close to 40 x QQQ, so $80 per QQQ dollar; one MES contract is $5 per
S&P 500 point and the index is close to 10 x SPY, so $50 per SPY dollar. Both ratios drift slowly because
the ETFs pay dividends and futures do not; that is an approximation, stated in every report.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"


@dataclass
class DailyBars:
    name: str
    date: np.ndarray            # datetime64[D]
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    usd_per_point: float        # futures economics per ETF dollar
    tick: float                 # price step used for rounding stops and targets (ETF terms)


def _check(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values("date").drop_duplicates("date").reset_index(drop=True)
    bad = (df.h < df[["o", "c"]].max(axis=1)) | (df.l > df[["o", "c"]].min(axis=1)) | (df[["o", "h", "l", "c"]] <= 0).any(axis=1)
    if bad.any():
        raise ValueError(f"{int(bad.sum())} inconsistent daily bars")
    return df


def load_qqq(path: Path = RAW / "hf_qqq_daily" / "QQQ_data.csv") -> DailyBars:
    q = pd.read_csv(path, parse_dates=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
    # undo the 2-for-1 split of 2000-03-20: earlier prices are divided by the cumulative later split factor
    factor = q["split_coefficient"][::-1].cumprod()[::-1].shift(-1, fill_value=1.0)
    df = pd.DataFrame({"date": q["timestamp"], **{k[0]: q[k] / factor for k in ("open", "high", "low", "close")}})
    df = _check(df)
    return DailyBars("QQQ", df.date.to_numpy("datetime64[D]"), *(df[k].to_numpy(float) for k in "ohlc"),
                     usd_per_point=80.0, tick=0.25 / 40)


def load_spy(path: Path = RAW / "hf_spy_daily" / "train.jsonl") -> DailyBars:
    s = pd.read_json(path, lines=True)
    df = pd.DataFrame({"date": pd.to_datetime(s["Date"]), "o": s["Open"], "h": s["High"], "l": s["Low"], "c": s["Price"]})
    df = _check(df)
    return DailyBars("SPY", df.date.to_numpy("datetime64[D]"), *(df[k].to_numpy(float) for k in "ohlc"),
                     usd_per_point=50.0, tick=0.25 / 10)
