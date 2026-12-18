"""Scheduled US economic news (CPI, jobs report, FOMC, ISM ...) as decision-time features.

Source: a public snapshot of an economic calendar (see data/raw/hf_econ_calendar/PROVENANCE.md),
third-party and unverified. It is read as DATA with an explicit schema: only the columns named
below are parsed, free text is never interpreted, and nothing in the file can change a rule.

What is known when (so nothing here looks ahead):
* The SCHEDULE of a release (its day and time) is published weeks ahead -> day-type flags are
  available from the first bar of the day.
* The ACTUAL figure is known only from the release time -> surprise features are zero before it.

Rows without a usable time in the file get the release's standard time from ``CANONICAL_ET``;
an event not listed there keeps time unknown and contributes only to day counts.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / "data" / "raw" / "hf_econ_calendar" / "forex_factory_cache.csv"
FOMC_VERIFIED = ROOT / "data" / "economic" / "fomc_meetings.csv"
SOURCE = "hf:Ehsanrs2/Forex_Factory_Calendar@5cf3d347 (third-party snapshot, unverified)"

CANONICAL_ET = {                      # standard release times, minutes after midnight ET
    "CPI m/m": 510, "Core CPI m/m": 510, "CPI y/y": 510,
    "Non-Farm Employment Change": 510, "Unemployment Rate": 510, "Average Hourly Earnings m/m": 510,
    "Unemployment Claims": 510, "Retail Sales m/m": 510, "Core Retail Sales m/m": 510, "PPI m/m": 510,
    "Core PPI m/m": 510, "Advance GDP q/q": 510, "Core PCE Price Index m/m": 510,
    "ISM Manufacturing PMI": 600, "ISM Services PMI": 600, "CB Consumer Confidence": 600,
    "FOMC Statement": 840, "Federal Funds Rate": 840,
}
FEATURES = ["ev_fomc_day", "ev_pre_fomc", "ev_post_fomc", "ev_day_before_fomc", "ev_cpi_day", "ev_nfp_day",
            "ev_high_0830", "ev_high_1000_released", "ev_n_high_today", "ev_cpi_surprise_z", "ev_nfp_surprise_z"]
_NUM = re.compile(r"^\s*([<>]?)(-?\d+(?:\.\d+)?)\s*([KMBT%]?)\s*$")
_MULT = {"": 1.0, "%": 1.0, "K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}


def parse_number(x) -> float:
    """'256K' -> 256000.0, '0.3%' -> 0.3, '<0.25%' -> 0.25; anything else -> NaN (never guessed)."""
    if not isinstance(x, str):
        return float("nan")
    m = _NUM.match(x)
    return float(m.group(2)) * _MULT[m.group(3)] if m else float("nan")


def load_us_events(path: Path | str = DEFAULT_PATH) -> pd.DataFrame:
    """One row per USD event: day (YYYYMMDD, ET), minute_et (NaN if unknown), event, high, actual, forecast."""
    df = pd.read_csv(path, usecols=["DateTime", "Currency", "Impact", "Event", "Actual", "Forecast"], dtype=str)
    df = df[df["Currency"] == "USD"].copy()
    raw = df["DateTime"].astype(str)
    untimed = raw.str.slice(11, 19) == "00:00:00"          # the collector's placeholder for "no time recorded"
    et = pd.to_datetime(raw, utc=True, errors="coerce").dt.tz_convert("America/New_York")
    df = df[et.notna().to_numpy()]
    raw, untimed, et = raw[et.notna()], untimed[et.notna()], et[et.notna()]
    day = np.where(untimed, raw.str.slice(0, 10).str.replace("-", ""), et.dt.strftime("%Y%m%d")).astype(np.int64)
    minute = np.where(untimed, np.nan, et.dt.hour * 60 + et.dt.minute).astype(np.float64)
    canon = df["Event"].map(CANONICAL_ET).to_numpy(dtype=np.float64)
    minute = np.where(np.isfinite(canon), canon, minute)   # a listed release always uses its standard time
    out = pd.DataFrame({"day": day, "minute_et": minute, "event": df["Event"].to_numpy(),
                        "high": df["Impact"].fillna("").str.startswith("High").to_numpy(),
                        "actual": df["Actual"].map(parse_number).to_numpy(),
                        "forecast": df["Forecast"].map(parse_number).to_numpy()})
    return out.drop_duplicates(["day", "event"]).sort_values(["day", "minute_et"]).reset_index(drop=True)


def scheduled_fomc_days(events: pd.DataFrame, verified_path: Path | str = FOMC_VERIFIED) -> np.ndarray:
    """Scheduled FOMC statement days. From 2019 the project's verified list is used (it excludes
    the two emergency meetings of March 2020, which nobody could know in advance); earlier years
    come from the calendar snapshot."""
    snap = events.loc[events["event"] == "FOMC Statement", "day"].to_numpy()
    days = set(int(d) for d in snap if d < 20190101)
    p = Path(verified_path)
    if p.exists():
        v = pd.read_csv(p)["date"].astype(str).str.replace("-", "").astype(np.int64)
        days |= set(int(d) for d in v)
    else:
        days |= set(int(d) for d in snap if d >= 20190101)
    return np.array(sorted(days), dtype=np.int64)


def _surprise_z(events: pd.DataFrame, name: str) -> dict[int, float]:
    """(actual - forecast) / std of PAST surprises only (at least 12 of them); day -> z."""
    e = events[(events["event"] == name) & np.isfinite(events["actual"]) & np.isfinite(events["forecast"])]
    s = (e["actual"] - e["forecast"]).to_numpy()
    out: dict[int, float] = {}
    for k, d in enumerate(e["day"].to_numpy()):
        if k >= 12:
            sd = float(np.std(s[:k]))
            if sd > 0:
                out[int(d)] = float(np.clip(s[k] / sd, -5, 5))
    return out


def event_features(day: np.ndarray, et_minute: np.ndarray, events: pd.DataFrame,
                   verified_path: Path | str = FOMC_VERIFIED) -> pd.DataFrame:
    """Feature rows for decisions taken at the CLOSE of a one-minute bar that opened at `et_minute` on `day`.

    `day` is the TRADING day (it starts at 18:00 ET the evening before). A release dated D
    happens during the daytime of D, so on evening bars (18:00 onward, which already belong
    to trading day D+1 or precede D's daytime) nothing dated `day` has been released yet.
    """
    day = np.asarray(day, dtype=np.int64)
    et_minute = np.asarray(et_minute, dtype=np.int64)
    now = et_minute.astype(np.float64) + 1.0                       # decision time = bar close
    daytime = et_minute < 1080                                     # False on the evening (Asia-open) bars

    def released(minute: float) -> np.ndarray:
        return daytime & (now >= minute)
    fomc = scheduled_fomc_days(events, verified_path)
    is_fomc = np.isin(day, fomc)
    all_days = np.unique(day)
    nxt = {int(d): int(all_days[i + 1]) for i, d in enumerate(all_days[:-1])}
    before = np.array([nxt.get(int(d), -1) in set(fomc.tolist()) for d in all_days])
    day_before = before[np.searchsorted(all_days, day)]
    by = events.groupby("day")
    cpi_days = set(events.loc[events["event"].isin(["CPI m/m", "Core CPI m/m"]), "day"].astype(int))
    nfp_days = set(events.loc[events["event"] == "Non-Farm Employment Change", "day"].astype(int))
    hi = events[events["high"]]
    n_high = hi.groupby("day").size().to_dict()
    h0830 = hi[hi["minute_et"] == 510].groupby("day").size().to_dict()
    h1000 = set(hi.loc[hi["minute_et"] == 600, "day"].astype(int))
    cz, nz = _surprise_z(events, "Core CPI m/m"), _surprise_z(events, "Non-Farm Employment Change")
    f = pd.DataFrame({
        "ev_fomc_day": is_fomc.astype(float),
        "ev_pre_fomc": (is_fomc & ~released(840)).astype(float),
        "ev_post_fomc": (is_fomc & released(840)).astype(float),
        "ev_day_before_fomc": day_before.astype(float),
        "ev_cpi_day": np.array([int(d) in cpi_days for d in day], dtype=float),
        "ev_nfp_day": np.array([int(d) in nfp_days for d in day], dtype=float),
        "ev_high_0830": np.array([h0830.get(int(d), 0) for d in day], dtype=float),
        "ev_high_1000_released": (np.array([int(d) in h1000 for d in day]) & released(600)).astype(float),
        "ev_n_high_today": np.array([n_high.get(int(d), 0) for d in day], dtype=float),
        # the 08:30 figure is usable only from 08:30 on its own day; zero before that
        "ev_cpi_surprise_z": np.where(released(510), np.array([cz.get(int(d), 0.0) for d in day], dtype=float), 0.0),
        "ev_nfp_surprise_z": np.where(released(510), np.array([nz.get(int(d), 0.0) for d in day], dtype=float), 0.0),
    })
    del by
    return f[FEATURES]
