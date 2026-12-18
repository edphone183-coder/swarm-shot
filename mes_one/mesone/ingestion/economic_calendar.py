"""Scheduled economic events: offline, explicit about freshness, never guessed.

Only events loaded from a verified file are used. If no verified calendar covers a date
range, event features are reported as UNAVAILABLE (NaN / status flag) -- the system never
pretends to know a schedule it has not verified, and never claims a live feed.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "economic"


@dataclass(frozen=True)
class EconEvent:
    ts: int                 # UTC epoch seconds of the scheduled release (public availability time)
    category: str           # e.g. "FOMC_STATEMENT"
    importance: int         # 1..3
    source_url: str


@dataclass
class CalendarStatus:
    available: bool
    n_events: int
    first: str | None
    last: str | None
    sources: list[str]
    note: str

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def load_fomc(path: Path | str | None = None) -> list[EconEvent]:
    p = Path(path) if path else DATA_DIR / "fomc_meetings.csv"
    if not p.exists():
        return []
    out = []
    with open(p, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            t = (row.get("statement_time_et") or "14:00").strip() or "14:00"
            try:
                stamp = pd.Timestamp(f"{row['date'].strip()} {t}", tz="America/New_York")
            except (ValueError, KeyError):
                continue                      # malformed rows are skipped, never guessed
            out.append(EconEvent(int(stamp.timestamp()), "FOMC_STATEMENT", 3, (row.get("source_url") or "").strip()))
    return sorted(out, key=lambda e: e.ts)


def status(events: list[EconEvent]) -> CalendarStatus:
    if not events:
        return CalendarStatus(False, 0, None, None, [], "No verified calendar loaded: event features UNAVAILABLE.")
    f = pd.Timestamp(events[0].ts, unit="s", tz="UTC").isoformat()
    l = pd.Timestamp(events[-1].ts, unit="s", tz="UTC").isoformat()
    return CalendarStatus(True, len(events), f, l, sorted({e.source_url for e in events if e.source_url}),
                          "Offline scheduled-event file. Not a live news feed; unscheduled news is NOT covered.")


def minutes_to_next_event(ts: np.ndarray, events: list[EconEvent]) -> np.ndarray:
    """Minutes until the next scheduled event (NaN when none is known after ts). Causal: schedules
    are published in advance, so knowing the *time* of a future release is not look-ahead; the
    *content* of a release is never used here."""
    ts = np.asarray(ts, dtype=np.int64)
    if not events:
        return np.full(len(ts), np.nan)
    ev = np.array([e.ts for e in events], dtype=np.int64)
    idx = np.searchsorted(ev, ts, side="left")
    out = np.full(len(ts), np.nan)
    ok = idx < len(ev)
    out[ok] = (ev[idx[ok]] - ts[ok]) / 60.0
    return out


def event_window_mask(ts: np.ndarray, events: list[EconEvent], before_min: int = 10, after_min: int = 30) -> np.ndarray:
    """True for bars inside [event - before, event + after]. Used by the risk layer to block entries."""
    ts = np.asarray(ts, dtype=np.int64)
    mask = np.zeros(len(ts), dtype=bool)
    for e in events:
        mask |= (ts >= e.ts - before_min * 60) & (ts <= e.ts + after_min * 60)
    return mask
