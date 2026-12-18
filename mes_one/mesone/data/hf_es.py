"""Loader for the third-party ES continuous one-minute parquet used from cycle 002 on.

Source: Hugging Face dataset ``Khanhpham1992/es-futures-1m``, file ``es_continuous_1m.parquet``
(see ``data/raw/hf_es_continuous_1m/PROVENANCE.md``). Unverified, no stated licence, not committed.

Facts established by inspection (data-quality only, no strategy was run to learn them):

* the index is the UTC time of the bar OPEN (the last bar of a session opens at 16:59 ET);
* ``open/high/low/close`` are unadjusted contract prices on the 0.25 tick grid;
* ``instrument_id`` changes exactly where the series switches contract, so rolls are known, not guessed;
* coverage is patchy: whole weeks and months are missing.

The prices are ES prices. The project trades MES, which tracks the same index on the same tick
grid, so the bars are loaded with MES contract economics. That is a PROXY and every report that
uses this loader must say so.

Sealing: the last ``SEALED_FRACTION`` of tradable days is a vault that no backtest may read.
``load_hf_es`` cuts the series before the first sealed day unless ``include_sealed=True``, which
nothing in the research pipeline passes.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from mesone.core.instruments import get_instrument
from mesone.core.timeutil import et_minute_of_day, trading_day
from mesone.core.types import Bars

SEALED_FRACTION = 0.25
MAX_CALENDAR_GAP_DAYS = 4          # Friday -> Tuesday (a Monday holiday) is the longest normal gap
RTH_MINUTES = 390
DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "raw" / "hf_es_continuous_1m" / "es_continuous_1m.parquet"
SOURCE = "hf:Khanhpham1992/es-futures-1m:es_continuous_1m.parquet (ES prices, MES economics proxy)"


@dataclass
class HfEsData:
    bars: Bars
    instrument_id: np.ndarray          # per bar
    excluded: dict[int, str]           # trading day -> reason (rolls and data holes; short sessions are
    tradable_days: list[int]           # found again by build_context from the bars themselves)
    sealed_days: list[int]             # never loaded unless include_sealed
    seal_first_day: int | None


def _day_to_date(d: int) -> pd.Timestamp:
    return pd.Timestamp(year=d // 10000, month=(d // 100) % 100, day=d % 100)


def tradable_day_table(ts: np.ndarray, instrument_id: np.ndarray) -> tuple[list[int], dict[int, str]]:
    """Tradable days and the reasons for excluding the rest. Uses timestamps and contract ids only."""
    day = trading_day(ts)
    minute = et_minute_of_day(ts)
    rth = (minute >= 570) & (minute < 960)
    frame = pd.DataFrame({"day": day, "rth": rth.astype(np.int64), "iid": instrument_id})
    by = frame.groupby("day", sort=True)
    rth_count = by["rth"].sum()
    first_iid = by["iid"].first()
    last_iid = by["iid"].last()
    n_iid = by["iid"].nunique()

    excluded: dict[int, str] = {}
    tradable: list[int] = []
    prev_day: int | None = None
    prev_iid = None
    for d in rth_count.index:
        d = int(d)
        reason = None
        if rth_count[d] == 0:
            # a day with no RTH bars at all (weekend stub, holiday) is not a session; it neither
            # trades nor counts as the "previous session" for the gap rule
            continue
        if rth_count[d] < RTH_MINUTES:
            reason = f"incomplete RTH session ({int(rth_count[d])} of {RTH_MINUTES} minutes)"
        elif prev_day is None:
            reason = "first session in the file (no prior session for prior-day features)"
        elif n_iid[d] > 1 or first_iid[d] != prev_iid:
            reason = "first session after a contract roll"
        elif (_day_to_date(d) - _day_to_date(prev_day)).days > MAX_CALENDAR_GAP_DAYS:
            reason = "first session after a data hole"
        if reason is None:
            tradable.append(d)
        else:
            excluded[d] = reason
        prev_day, prev_iid = d, last_iid[d]
    return tradable, excluded


def load_hf_es(path: str | Path = DEFAULT_PATH, economics_symbol: str = "MES", *,
               include_sealed: bool = False) -> HfEsData:
    df = pd.read_parquet(path, columns=["instrument_id", "open", "high", "low", "close", "volume"])
    if not df.index.is_monotonic_increasing or df.index.has_duplicates:
        raise ValueError("timestamps must be strictly increasing")
    ts = (df.index.as_unit("s").asi8).astype(np.int64)
    iid = df["instrument_id"].astype(str).to_numpy()
    inst = get_instrument(economics_symbol)
    px = {k: df[k].to_numpy(dtype=np.float64) for k in ("open", "high", "low", "close")}
    for k, a in px.items():
        if np.any(np.abs(a * 4 - np.rint(a * 4)) > 1e-6):
            raise ValueError(f"{k} has prices off the 0.25 tick grid")
    tradable, excluded = tradable_day_table(ts, iid)
    n_sealed = int(np.floor(len(tradable) * SEALED_FRACTION))
    sealed = tradable[len(tradable) - n_sealed:] if n_sealed else []
    seal_first = sealed[0] if sealed else None

    keep = np.ones(len(ts), dtype=bool)
    if seal_first is not None and not include_sealed:
        keep = trading_day(ts) < seal_first
        tradable = [d for d in tradable if d < seal_first]
        excluded = {d: r for d, r in excluded.items() if d < seal_first}
    bars = Bars(symbol=economics_symbol, ts=ts[keep],
                o=inst.to_ticks_array(px["open"][keep]), h=inst.to_ticks_array(px["high"][keep]),
                l=inst.to_ticks_array(px["low"][keep]), c=inst.to_ticks_array(px["close"][keep]),
                v=df["volume"].to_numpy(dtype=np.int64)[keep], bar_seconds=60, source=SOURCE, synthetic=False)
    return HfEsData(bars, iid[keep], excluded, tradable, sealed, seal_first)
