"""Loader for the NQ continuous one-minute parquet files used from cycle 003 on.

Source: Hugging Face dataset ``mdelcristo/NQ-F_1min_OHLCV_Parquet`` (MIT licence), one file per
year 2015-2025; see ``data/raw/hf_nq_1min/PROVENANCE.md``. Third-party and unverified.

Facts established by inspection (data quality only):

* ``timestamp`` is naive UTC and marks the bar OPEN (sessions open 18:00 ET, last bar 16:59 ET);
* prices are on the 0.25 grid and OHLC-consistent; 224 duplicated timestamps exist (first kept);
* the series is an unadjusted continuous contract with no contract identifier, so rolls are found
  by the same price-gap heuristic as cycle 001 and the session after each is excluded.

The bars are NQ prices. They are loaded with MNQ (micro) contract economics by default.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from mesone.core.instruments import get_instrument
from mesone.core.types import Bars

DEFAULT_DIR = Path(__file__).resolve().parents[2] / "data" / "raw" / "hf_nq_1min"
SOURCE = "hf:mdelcristo/NQ-F_1min_OHLCV_Parquet (NQ prices, MNQ economics)"


def load_hf_nq(directory: str | Path = DEFAULT_DIR, economics_symbol: str = "MNQ",
               years: list[int] | None = None) -> Bars:
    files = sorted(Path(directory).glob("NQ_1min_*.parquet"))
    if years is not None:
        files = [f for f in files if int(f.stem.split("_")[-1]) in set(years)]
    if not files:
        raise FileNotFoundError(f"no NQ_1min_*.parquet under {directory}")
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    df = df.sort_values("timestamp", kind="stable").drop_duplicates("timestamp", keep="first")
    ts = (pd.DatetimeIndex(df["timestamp"]).as_unit("s").asi8).astype(np.int64)     # naive == UTC
    inst = get_instrument(economics_symbol)
    cols = {k: df[k].to_numpy(dtype=np.float64) for k in ("open", "high", "low", "close")}
    for k, a in cols.items():
        if np.any(np.abs(a * 4 - np.rint(a * 4)) > 1e-6):
            raise ValueError(f"{k} has prices off the 0.25 tick grid")
    return Bars(symbol=economics_symbol, ts=ts, o=inst.to_ticks_array(cols["open"]),
                h=inst.to_ticks_array(cols["high"]), l=inst.to_ticks_array(cols["low"]),
                c=inst.to_ticks_array(cols["close"]), v=df["volume"].to_numpy(dtype=np.int64),
                bar_seconds=60, source=SOURCE, synthetic=False)
