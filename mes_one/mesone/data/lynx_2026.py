"""Loader for the 2026 futures sample used as unseen data in cycle 006, run 3.

Source: Hugging Face dataset ``lynx1231/historical-equity-index-futures-data-sample`` (a free
evaluation sample; licence "other"); see ``data/raw/hf_lynx_sample/PROVENANCE.md``. Third-party
and unverified.

Facts established by inspection (data quality only):

* one-minute bars for individual contracts (NQ, ES, RTY: H26, M26, U26, Z26), not a stitched series;
* ``timestamp`` is milliseconds of Chicago wall-clock time written as if it were UTC, and marks the
  bar OPEN (the 16:00 Chicago hour, the daily maintenance break, is empty);
* a contract is thin until it becomes the front month.

A stream is built by taking, for every trading day, the contract with the nearest expiry (third
Friday of its month) that has not yet passed. Prices of different contracts are never mixed
inside a trading day. The switch happens after an expiry day, inside the roll week in which the
swing rules hold nothing.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from mesone.core.instruments import get_instrument
from mesone.core.types import Bars
from mesone.sessions.swing import third_friday

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "raw" / "hf_lynx_sample" / "part-00000.parquet"
MICRO = {"NQ": "MNQ", "ES": "MES", "RTY": "M2K"}
MONTH = {"H": 3, "M": 6, "U": 9, "Z": 12}


def contract_expiry(code: str) -> int:
    """'NQH26' -> 20260320."""
    d = third_friday(2000 + int(code[-2:]), MONTH[code[-3]])
    return d.year * 10000 + d.month * 100 + d.day


def load_lynx(market: str, path: str | Path = DEFAULT_PATH, economics_symbol: str | None = None) -> tuple[Bars, dict[int, str]]:
    """(bars, {trading day -> contract used}) for one market, with micro-contract economics by default."""
    if market not in MICRO:
        raise ValueError(f"market must be one of {sorted(MICRO)}")
    df = pd.read_parquet(path, columns=["timestamp", "open", "high", "low", "close", "volume", "contract_code"])
    df = df[df["contract_code"].str.fullmatch(market + r"[HMUZ]\d\d")]
    if df.empty:
        raise FileNotFoundError(f"no {market} contracts in {path}")
    local = pd.to_datetime(df["timestamp"], unit="ms").dt.tz_localize("America/Chicago", ambiguous="NaT", nonexistent="NaT")
    df = df[local.notna().to_numpy()].copy(); local = local[local.notna()]
    df["ts"] = (local.dt.tz_convert("UTC").dt.tz_localize(None).astype("datetime64[s]").astype("int64")).to_numpy()
    et = local.dt.tz_convert("America/New_York").dt.tz_localize(None) + pd.Timedelta(hours=6)
    df["day"] = (et.dt.year * 10000 + et.dt.month * 100 + et.dt.day).to_numpy()
    expiry = {c: contract_expiry(c) for c in df["contract_code"].unique()}
    df["expiry"] = df["contract_code"].map(expiry)
    df = df[df["expiry"] >= df["day"]]
    front = df.groupby("day")["expiry"].transform("min")
    df = df[df["expiry"] == front].sort_values("ts", kind="stable").drop_duplicates("ts", keep="first")
    inst = get_instrument(economics_symbol or MICRO[market])
    cols = {k: df[k].to_numpy(dtype=np.float64) for k in ("open", "high", "low", "close")}
    bars = Bars(symbol=inst.symbol, ts=df["ts"].to_numpy(dtype=np.int64), o=inst.to_ticks_array(cols["open"]),
                h=inst.to_ticks_array(cols["high"]), l=inst.to_ticks_array(cols["low"]), c=inst.to_ticks_array(cols["close"]),
                v=df["volume"].to_numpy(dtype=np.int64), bar_seconds=60,
                source=f"hf:lynx1231/historical-equity-index-futures-data-sample ({market} prices, {inst.symbol} economics)",
                synthetic=False)
    return bars, dict(zip(df["day"].to_numpy().tolist(), df["contract_code"].tolist()))
