"""End-of-day futures prices from the Yahoo Finance chart endpoint (third-party, delayed, unverified).

The response is untrusted data: only the numeric OHLC arrays are read, checked and rounded to the
contract's tick. Nothing in the response can change the rule, the risk or the ledger beyond prices.
"""
from __future__ import annotations

import datetime as dt
import json
import time
import urllib.request
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=2y&interval=1d"
URL_SINCE_2000 = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1=946684800&period2={now}&interval=1d"
URL_SINCE_1950 = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1=-631152000&period2={now}&interval=1d"
ET = ZoneInfo("America/New_York")


def parse_chart(payload: bytes, tick: float, drop_bad: bool = False) -> pd.DataFrame:
    """Strict by default (paper trading). drop_bad=True (research only) drops and counts inconsistent bars."""
    d = json.loads(payload)
    r = d["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    ts = np.asarray(r["timestamp"], dtype=np.int64)
    cols = {k: np.asarray([np.nan if v is None else float(v) for v in q[k]], dtype=float) for k in ("open", "high", "low", "close")}
    if not all(len(v) == len(ts) for v in cols.values()):
        raise ValueError("chart arrays of different lengths")
    df = pd.DataFrame({"date": [dt.datetime.fromtimestamp(int(t), ET).date().isoformat() for t in ts],
                       "o": cols["open"], "h": cols["high"], "l": cols["low"], "c": cols["close"]})
    df = df.dropna()
    for k in "ohlc":
        df[k] = np.round(np.round(df[k] / tick) * tick, 10)      # 10 places: no float noise such as 2651.1000000000004
    df = df.drop_duplicates("date", keep="last").sort_values("date").reset_index(drop=True)
    ok = (df[["o", "h", "l", "c"]] > 0).all(axis=1) & (df.h >= df[["o", "c"]].max(axis=1)) & (df.l <= df[["o", "c"]].min(axis=1))
    if drop_bad:
        df = df[ok].reset_index(drop=True)
        df.attrs["dropped_bars"] = int((~ok).sum())
    elif not ok.all():
        raise ValueError(f"{int((~ok).sum())} inconsistent bars in the feed")
    return df


def complete_only(df: pd.DataFrame, now: dt.datetime | None = None) -> pd.DataFrame:
    """Drop today's bar until the 17:00 New York close has passed (a bar still forming is never used)."""
    now = (now or dt.datetime.now(ET)).astimezone(ET)
    today = now.date().isoformat()
    keep = (df["date"] < today) | ((df["date"] == today) & (now.hour * 60 + now.minute >= 17 * 60 + 15))
    return df[keep].reset_index(drop=True)


def fetch_daily(symbol: str, tick: float, retries: int = 4, rng: str = "2y", drop_bad: bool = False) -> pd.DataFrame:
    if rng == "2y":
        url = URL.format(sym=urllib.request.quote(symbol))
    elif rng == "since2000":                       # research only: daily bars from 2000 (range=max returns monthly bars)
        url = URL_SINCE_2000.format(sym=urllib.request.quote(symbol), now=int(time.time()))
    elif rng == "since1950":                       # research only: long daily history of cash indexes
        url = URL_SINCE_1950.format(sym=urllib.request.quote(symbol), now=int(time.time()))
    else:
        raise ValueError("range must be 2y, since2000 or since1950")
    last = None
    for k in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-client/0.1"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                df = parse_chart(resp.read(), tick, drop_bad)
                out = complete_only(df)
                out.attrs.update(df.attrs)
                gaps = pd.to_datetime(out["date"]).diff().dt.days.median() if len(out) > 1 else 1
                if gaps > 4:
                    raise ValueError(f"bars are not daily (median gap {gaps} days)")
                return out
        except Exception as e:                     # network or schema problem: retry, then give up
            last = e
            time.sleep(5 * 2 ** k)
    raise RuntimeError(f"price fetch failed for {symbol}: {last}")
