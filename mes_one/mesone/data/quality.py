"""Data validation: coverage, gaps, outliers, contract-roll detection, and the empirical
checks that establish what the local third-party files actually contain.

Nothing here alters data. Every function reports what it finds; interpretation that cannot be
proven from the data alone is worded as a suspicion, with the evidence next to it.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd

from mesone.core.instruments import get_instrument
from mesone.core.timeutil import NY, et_minute_of_day, to_local, trading_day
from mesone.core.types import Bars

from .sessions import GAP_FLAT_SECONDS, market_closed_mask, rth_mask

EXPECTED_GLOBEX_MINUTES = 23 * 60      # 18:00 -> 17:00 ET
EXPECTED_RTH_MINUTES = 390             # 09:30 -> 16:00 ET
_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


# --------------------------------------------------------------------------- calendar
def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    d = date(year, month, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _last_weekday(year: int, month: int, weekday: int) -> date:
    d = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def _easter(year: int) -> date:
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month, day = divmod(h + m - 7 * n + 114, 31)
    return date(year, month, day + 1)


def _observed(d: date) -> date | None:
    if d.weekday() == 5:
        return d - timedelta(days=1)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


def us_market_holidays(year: int) -> dict[date, str]:
    """US equity-market holidays and scheduled early closes (rule-based, NYSE conventions).
    Used only to LABEL incomplete days in reports; nothing is filtered with it. CME Globex
    usually trades a shortened session on these dates."""
    thanksgiving = _nth_weekday(year, 11, 3, 4)
    out: dict[date, str] = {
        _nth_weekday(year, 1, 0, 3): "Martin Luther King Jr. Day",
        _nth_weekday(year, 2, 0, 3): "Presidents' Day",
        _easter(year) - timedelta(days=2): "Good Friday",
        _last_weekday(year, 5, 0): "Memorial Day",
        _nth_weekday(year, 9, 0, 1): "Labor Day",
        thanksgiving: "Thanksgiving",
        thanksgiving + timedelta(days=1): "Day after Thanksgiving (early close)",
    }
    for d, name in ((date(year, 1, 1), "New Year's Day"), (date(year, 6, 19), "Juneteenth"),
                    (date(year, 7, 4), "Independence Day"), (date(year, 12, 25), "Christmas Day")):
        obs = _observed(d)
        if obs is not None and not (name == "New Year's Day" and d.weekday() == 5):
            out[obs] = name
    for d, name in ((date(year, 7, 3), "Independence Day eve (early close)"),
                    (date(year, 12, 24), "Christmas Eve (early close)")):
        if d.weekday() < 5 and d not in out:
            out[d] = name
    return out


def third_friday(year: int, month: int) -> date:
    return _nth_weekday(year, month, 4, 3)


def quarterly_expiries(first: date, last: date) -> list[date]:
    """Third Fridays of Mar/Jun/Sep/Dec (equity-index futures last trading day) in [first, last]."""
    out = []
    for y in range(first.year, last.year + 1):
        for m in (3, 6, 9, 12):
            e = third_friday(y, m)
            if first <= e <= last:
                out.append(e)
    return out


def _iso(ts: int, tz: str = "UTC") -> str:
    t = pd.Timestamp(int(ts), unit="s", tz="UTC")
    return (t if tz == "UTC" else t.tz_convert(tz)).strftime("%Y-%m-%dT%H:%M:%S%z")


def _ymd_to_date(ymd: int) -> date:
    return date(ymd // 10000, ymd // 100 % 100, ymd % 100)


# --------------------------------------------------------------------------- breaks / rolls
def break_table(bars: Bars, gap_seconds: int = GAP_FLAT_SECONDS) -> pd.DataFrame:
    """One row per hole longer than ``gap_seconds`` between consecutive bars, with the price
    jump across it (next open minus previous close, in ticks)."""
    ts = bars.ts
    idx = (np.flatnonzero(np.diff(ts) > max(int(gap_seconds), int(bars.bar_seconds)))
           if len(ts) > 1 else np.zeros(0, np.int64))
    prev_ts, next_ts = ts[idx], ts[idx + 1]
    dur = next_ts - (prev_ts + bars.bar_seconds)
    prev_loc = to_local(prev_ts)
    kind = np.where(dur >= 40 * 3600, np.where(prev_loc.weekday.to_numpy() == 4, "weekend", "long_closure"),
                    np.where(dur <= 2 * 3600 + 60, "maintenance", "holiday_or_outage"))
    # minutes inside the hole during which the market is scheduled OPEN (holidays not modelled):
    # zero for a clean maintenance break / weekend, large for a data hole or holiday closure
    missing_open = np.zeros(len(idx), dtype=np.int64)
    for k in range(len(idx)):
        a = -(-int(prev_ts[k] + bars.bar_seconds) // 60)
        b = -(-int(next_ts[k]) // 60)
        if b > a:
            if b - a > 20 * 1440:                       # absurdly long hole: no need to be exact
                missing_open[k] = (b - a) * 60
            else:
                missing_open[k] = int((~market_closed_mask(np.arange(a, b, dtype=np.int64) * 60)).sum()) * 60
    return pd.DataFrame({
        "prev_idx": idx, "next_idx": idx + 1, "prev_ts": prev_ts, "next_ts": next_ts,
        "closed_seconds": dur, "scheduled_open_seconds_missing": missing_open,
        "prev_close_ticks": bars.c[idx], "next_open_ticks": bars.o[idx + 1],
        "jump_ticks": bars.o[idx + 1] - bars.c[idx], "kind": kind,
        "prev_trading_day": trading_day(prev_ts) if len(idx) else np.zeros(0, np.int64),
        "next_trading_day": trading_day(next_ts) if len(idx) else np.zeros(0, np.int64),
    })


def _robust_scale(x: np.ndarray) -> float:
    x = np.asarray(x, dtype=np.float64)
    if len(x) < 5:
        return float("nan")
    mad = float(np.median(np.abs(x - np.median(x))))
    return 1.4826 * mad


def suspected_rolls(bars: Bars, gap_seconds: int = GAP_FLAT_SECONDS, min_jump_frac: float = 0.002,
                    window_days: int = 9, wide_window_days: int = 35, vol_days: int = 3, vol_ratio: float = 3.0,
                    max_missing_open_seconds: int = 1800) -> list[dict[str, Any]]:
    """Look for the footprint of a front-month contract switch around each quarterly expiry
    (third Friday of Mar/Jun/Sep/Dec).

    A continuous "front month" feed that is NOT back-adjusted shows, at the switch, an
    open-vs-prior-close jump equal to the calendar spread (plus whatever the market genuinely
    moved while closed). If the switch happens early, volume also collapses (the new contract is
    still thin) and recovers later. Session breaks are examined for three footprints:

    * ``price_jump`` (narrow window: the last ``window_days`` before expiry, up to 09:30 ET on
      expiry day) - the largest break jump, if it is >= ``min_jump_frac`` of price;
    * ``price_jump`` + ``volume_shift`` (wide window: ``wide_window_days`` before expiry) - a
      jump of that size across a break where median daily volume of the ``vol_days`` sessions
      after differs from the ``vol_days`` before by a factor >= ``vol_ratio``;
    * ``volume_shift`` alone (wide window) - the sharpest such step up and the sharpest step
      down, without a roll-sized jump (start or end of a thin-contract segment).

    Only breaks during which the market was scheduled closed (at most ``max_missing_open_seconds``
    of scheduled trading time missing) are candidates: a hole in the data that swallows trading
    hours contains genuine price movement and proves nothing. Holiday sessions and days with
    under 60% of the usual bar count are left out of the volume comparison.

    A genuine gap inside the window cannot be told from a roll by price alone, so every entry is
    a SUSPICION and carries its evidence (robust z-score against breaks of the same kind outside
    roll windows, volume ratio, sign). Returns ``[]`` if nothing qualifies.
    """
    if len(bars) < 3:
        return []
    inst = get_instrument(bars.symbol)
    bt = break_table(bars, gap_seconds)
    bt = bt[bt["scheduled_open_seconds_missing"] <= max_missing_open_seconds].reset_index(drop=True)
    if bt.empty:
        return []
    first_d = to_local(bars.ts[:1])[0].date()
    last_d = to_local(bars.ts[-1:])[0].date()
    td = trading_day(bars.ts)
    grp = pd.Series(bars.v).groupby(td)
    day_vol, day_n = grp.sum().sort_index(), grp.size().sort_index()
    holidays: set[int] = set()
    for y in range(first_d.year, last_d.year + 2):
        holidays |= {d.year * 10000 + d.month * 100 + d.day for d in us_market_holidays(y)}
    usable = (day_n >= 0.6 * day_n.median()) & ~day_vol.index.isin(list(holidays))
    day_vol = day_vol[usable.to_numpy()]
    days = day_vol.index.to_numpy()
    prev_ts, next_ts = bt["prev_ts"].to_numpy(), bt["next_ts"].to_numpy()
    in_window = np.zeros(len(bt), dtype=bool)
    windows = []
    for exp in quarterly_expiries(first_d - timedelta(days=1), last_d + timedelta(days=wide_window_days)):
        w1 = int((pd.Timestamp(exp, tz=NY) + pd.Timedelta(hours=9, minutes=30)).timestamp())
        narrow = (prev_ts >= int(pd.Timestamp(exp - timedelta(days=window_days), tz=NY).timestamp())) & (next_ts <= w1)
        wide = (prev_ts >= int(pd.Timestamp(exp - timedelta(days=wide_window_days), tz=NY).timestamp())) & (next_ts <= w1)
        windows.append((exp, narrow, wide))
        in_window |= narrow
    flagged: dict[int, dict[str, Any]] = {}

    def vol_around(r: pd.Series, k: int) -> tuple[float, float]:
        before = day_vol[days <= r["prev_trading_day"]].tail(k)
        after = day_vol[days >= r["next_trading_day"]].head(k)
        if len(before) == 0 or len(after) == 0 or before.median() <= 0 or after.median() <= 0:
            return float("nan"), float("nan")
        return float(before.median()), float(after.median())

    for exp, narrow, wide in windows:
        if not wide.any():
            continue
        rows = bt[wide]
        info = {}
        for i, r in rows.iterrows():
            b3, a3 = vol_around(r, vol_days)
            b1, a1 = vol_around(r, 1)
            info[i] = (b3, a3, a3 / b3 if b3 == b3 else float("nan"), a1 / b1 if b1 == b1 else float("nan"))
        big = {i for i, r in rows.iterrows() if abs(int(r["jump_ticks"])) >= min_jump_frac * int(r["prev_close_ticks"])}
        up = {i for i, v in info.items() if v[2] == v[2] and v[2] >= vol_ratio}
        down = {i for i, v in info.items() if v[2] == v[2] and v[2] <= 1.0 / vol_ratio}
        marks: dict[int, list[str]] = {}
        if narrow.any():
            best = bt[narrow]["jump_ticks"].abs().idxmax()
            if best in big:
                marks.setdefault(best, []).append("price_jump")
        for i in sorted(big & (up | down)):
            marks[i] = ["price_jump", "volume_shift"]
        for group in (up, down):
            if group and not (group & set(marks)):
                sharp = max(sorted(group), key=lambda i: abs(np.log(info[i][3])) if info[i][3] == info[i][3] and info[i][3] > 0 else -1.0)
                marks.setdefault(sharp, []).append("volume_shift")
        for i, evidence in marks.items():
            r = bt.loc[i]
            jump, price = int(r["jump_ticks"]), int(r["prev_close_ticks"])
            b3, a3, ratio, _ = info[i]
            base = bt[(~in_window) & (bt["kind"] == r["kind"])]["jump_ticks"].to_numpy()
            scale = _robust_scale(base)
            if evidence == ["price_jump", "volume_shift"]:
                note = ("roll-sized jump together with a step change in volume: the series switches between contract "
                        "months here " + ("(into a still thinly traded contract)" if ratio < 1 else
                                          "(out of a thinly traded contract)"))
            elif "price_jump" in evidence and jump > 0:
                note = ("positive open-vs-prior-close jump inside the quarterly roll window: consistent with a "
                        "non-back-adjusted switch into the next (higher-priced) contract; part of it may be "
                        "genuine movement while the market was closed")
            elif "price_jump" in evidence:
                note = ("negative jump inside the roll window: wrong sign for a positive-carry roll, so either a "
                        "genuine gap or a roll combined with a larger genuine move")
            else:
                note = ("daily volume steps by a large factor across this break without a roll-sized price jump: the "
                        "low-volume side looks like a thinly traded (deferred or expiring) contract's own history")
            flagged[i] = {
                "expiry_date": exp.isoformat(),
                "prev_idx": int(r["prev_idx"]), "next_idx": int(r["next_idx"]),
                "prev_bar_utc": _iso(r["prev_ts"]), "next_bar_utc": _iso(r["next_ts"]),
                "prev_bar_et": _iso(r["prev_ts"], NY), "next_bar_et": _iso(r["next_ts"], NY),
                "break_kind": str(r["kind"]), "closed_seconds": int(r["closed_seconds"]),
                "prev_close": inst.from_ticks(price), "next_open": inst.from_ticks(int(r["next_open_ticks"])),
                "jump_ticks": jump, "jump_points": inst.from_ticks(jump),
                "jump_pct": round(100.0 * jump / price, 4),
                "robust_z_vs_same_kind_breaks": (round(jump / scale, 2) if scale == scale and scale > 0 else None),
                "n_same_kind_breaks_outside_roll_windows": int(len(base)),
                "median_daily_volume_before": b3 if b3 == b3 else None,
                "median_daily_volume_after": a3 if a3 == a3 else None,
                "volume_ratio_after_over_before": (round(ratio, 3) if ratio == ratio else None),
                "evidence": evidence, "note": note,
            }
    return sorted(flagged.values(), key=lambda d: d["prev_idx"])


def roll_segment_ids(bars: Bars, **kw: Any) -> np.ndarray:
    """Integer id per bar that increments at every suspected ``price_jump`` roll. Price levels
    (prior highs/lows, VWAPs, moving averages) are only comparable between bars that share an id."""
    seg = np.zeros(len(bars), dtype=np.int64)
    for r in suspected_rolls(bars, **kw):
        if "price_jump" in r["evidence"]:
            seg[r["next_idx"]:] += 1
    return seg


# --------------------------------------------------------------------------- the report
@dataclass
class DataQualityReport:
    symbol: str
    source: str
    bar_seconds: int
    synthetic: bool
    n_bars: int = 0
    first_bar_utc: str | None = None
    last_bar_utc: str | None = None
    first_bar_et: str | None = None
    last_bar_et: str | None = None
    n_trading_days: int = 0
    n_days_with_rth_bars: int = 0
    n_days_full_rth: int = 0
    expected_globex_minutes: int = EXPECTED_GLOBEX_MINUTES
    expected_rth_minutes: int = EXPECTED_RTH_MINUTES
    median_globex_coverage: float | None = None
    median_rth_coverage: float | None = None
    per_day: list[dict[str, Any]] = field(default_factory=list)
    incomplete_rth_days: list[dict[str, Any]] = field(default_factory=list)
    gap_counts: dict[str, int] = field(default_factory=dict)
    rth_gaps: list[dict[str, Any]] = field(default_factory=list)
    n_rth_gaps: int = 0
    missing_rth_bars_in_gaps: int = 0
    unscheduled_gaps: list[dict[str, Any]] = field(default_factory=list)
    daily_break_start_et_mode: str | None = None
    zero_volume_bars: int = 0
    negative_volume_bars: int = 0
    off_grid_price_values: int | None = None       # from the loader; None = loader stats unavailable
    duplicate_rows_dropped: int | None = None
    out_of_order_rows: int | None = None
    load_stats: dict[str, Any] | None = None
    outlier_rule: str = ""
    n_outlier_bars: int = 0
    outlier_bars: list[dict[str, Any]] = field(default_factory=list)
    max_abs_open_gap_ticks_contiguous: int = 0
    suspected_rolls: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def ok(self) -> bool:
        """True when nothing structural was flagged (no warnings)."""
        return not self.warnings


def _hhmm(minute: int) -> str:
    return f"{int(minute) // 60:02d}:{int(minute) % 60:02d}"


def validate_bars(bars: Bars, outlier_mult: float = 10.0, outlier_window: int = 390,
                  gap_seconds: int = GAP_FLAT_SECONDS, max_list: int = 200) -> DataQualityReport:
    """Structural validation of a bar series (see :class:`DataQualityReport`).

    Coverage is measured in distinct clock minutes that contain at least one bar, against 1380
    Globex minutes (18:00-17:00 ET) and 390 RTH minutes per trading day; it is exact for bars of
    up to 60 s and approximate (by bar-open time) for coarser bars. Outliers are bars whose
    high-low range exceeds ``outlier_mult`` x the median range of the PREVIOUS ``outlier_window``
    bars (trailing, so the flag itself is causal).
    """
    rep = DataQualityReport(bars.symbol, bars.source, int(bars.bar_seconds), bool(bars.synthetic))
    rep.outlier_rule = (f"range > {outlier_mult:g} x median range of the previous {outlier_window} bars")
    n = len(bars)
    rep.n_bars = n
    stats = getattr(bars, "load_stats", None)
    if isinstance(stats, dict):
        rep.load_stats = dict(stats)
        rep.off_grid_price_values = int(stats.get("offgrid_price_values", 0))
        rep.duplicate_rows_dropped = int(stats.get("duplicate_rows_identical", 0)) + int(stats.get("duplicate_rows_conflicting", 0))
        rep.out_of_order_rows = int(stats.get("rows_out_of_order", 0))
        for key, msg in (("rows_bad_timestamp", "rows with unusable timestamps were dropped"),
                         ("rows_nonfinite", "rows with non-finite values were dropped"),
                         ("rows_negative_volume", "rows with negative volume were dropped"),
                         ("rows_bad_ohlc", f"rows with inconsistent OHLC ({stats.get('bad_ohlc_action')})"),
                         ("offgrid_price_values", "price values off the tick grid were rounded"),
                         ("duplicate_rows_conflicting", "CONFLICTING duplicate timestamps (last row kept)"),
                         ("duplicate_rows_identical", "identical duplicate rows dropped"),
                         ("rows_out_of_order", "rows were out of chronological order (stable-sorted)"),
                         ("rows_off_grid_timestamp", "bars not aligned to the bar-size time grid")):
            if stats.get(key, 0):
                rep.warnings.append(f"loader: {stats[key]} {msg}")
    if n == 0:
        rep.warnings.append("no bars")
        return rep
    ts, bs = bars.ts, int(bars.bar_seconds)
    rep.first_bar_utc, rep.last_bar_utc = _iso(ts[0]), _iso(ts[-1])
    rep.first_bar_et, rep.last_bar_et = _iso(ts[0], NY), _iso(ts[-1], NY)
    rep.zero_volume_bars = int((bars.v == 0).sum())
    rep.negative_volume_bars = int((bars.v < 0).sum())

    # ---- per trading day coverage
    td = trading_day(ts)
    et = et_minute_of_day(ts)
    rth = rth_mask(ts)
    per_bar = max(1, bs // 60)
    df = pd.DataFrame({"td": td, "minute": ts // 60, "rth": rth, "v": bars.v, "ts": ts, "et": et})
    g = df.groupby("td", sort=True)
    day = pd.DataFrame({
        "n_bars": g.size(),
        "minutes": g["minute"].nunique() * per_bar,
        "rth_minutes": df[df["rth"]].groupby("td")["minute"].nunique() * per_bar,
        "rth_bars": g["rth"].sum(),
        "volume": g["v"].sum(),
        "first_ts": g["ts"].min(), "last_ts": g["ts"].max(),
    })
    day["rth_minutes"] = day["rth_minutes"].fillna(0).astype(np.int64)
    day["minutes"] = np.minimum(day["minutes"], EXPECTED_GLOBEX_MINUTES)
    day["rth_minutes"] = np.minimum(day["rth_minutes"], EXPECTED_RTH_MINUTES)
    rep.n_trading_days = int(len(day))
    rep.n_days_with_rth_bars = int((day["rth_minutes"] > 0).sum())
    rep.n_days_full_rth = int((day["rth_minutes"] >= EXPECTED_RTH_MINUTES).sum())
    rep.median_globex_coverage = round(float((day["minutes"] / EXPECTED_GLOBEX_MINUTES).median()), 4)
    rep.median_rth_coverage = round(float((day["rth_minutes"] / EXPECTED_RTH_MINUTES).median()), 4)
    holidays: dict[date, str] = {}
    for y in {d // 10000 for d in day.index}:
        holidays.update(us_market_holidays(int(y)))
    first_td, last_td = int(day.index[0]), int(day.index[-1])
    for d, r in day.iterrows():
        dd = _ymd_to_date(int(d))
        first_et, last_et = _iso(r["first_ts"], NY)[11:16], _iso(r["last_ts"], NY)[11:16]
        row = {"trading_day": int(d), "weekday": _WEEKDAYS[dd.weekday()], "n_bars": int(r["n_bars"]),
               "minutes_covered": int(r["minutes"]),
               "globex_coverage": round(float(r["minutes"]) / EXPECTED_GLOBEX_MINUTES, 4),
               "rth_minutes": int(r["rth_minutes"]),
               "rth_coverage": round(float(r["rth_minutes"]) / EXPECTED_RTH_MINUTES, 4),
               "first_bar_et": first_et, "last_bar_et": last_et, "volume": int(r["volume"])}
        rep.per_day.append(row)
        if r["rth_minutes"] < EXPECTED_RTH_MINUTES:
            rth_open_ts = int(pd.Timestamp(dd, tz=NY).timestamp()) + 9 * 3600 + 30 * 60
            if dd in holidays:
                reason = f"US holiday schedule: {holidays[dd]}"
            elif int(d) == first_td and int(ts[0]) > rth_open_ts:
                reason = "file starts after the RTH open of this day"
            elif int(d) == last_td and int(ts[-1]) + bs < rth_open_ts + EXPECTED_RTH_MINUTES * 60:
                reason = "file ends before the RTH close of this day"
            elif r["rth_minutes"] == 0:
                reason = "no RTH bars (unlisted holiday or missing data)"
            else:
                reason = "partial RTH data (early close, halt, illiquid minutes or missing data)"
            rep.incomplete_rth_days.append({"trading_day": int(d), "weekday": row["weekday"],
                                            "rth_minutes": int(r["rth_minutes"]),
                                            "rth_coverage": row["rth_coverage"], "reason": reason})

    # ---- gaps
    if n > 1:
        d_ts = np.diff(ts)
        tol = bs if bs >= 60 else 60
        gi = np.flatnonzero(d_ts > tol)
        closed = d_ts[gi] - bs
        same_day = td[gi] == td[gi + 1]
        in_rth = rth[gi] & rth[gi + 1] & same_day
        prev_wd = to_local(ts[gi]).weekday.to_numpy() if len(gi) else np.zeros(0, np.int64)
        kind = np.select(
            [in_rth, (closed >= 40 * 3600) & (prev_wd == 4), (~same_day) & (closed <= 2 * 3600 + 60),
             closed > gap_seconds],
            ["rth", "weekend", "maintenance", "holiday_or_outage"], default="intraday_small")
        rep.gap_counts = {k: int((kind == k).sum()) for k in ("rth", "maintenance", "weekend",
                                                             "holiday_or_outage", "intraday_small")}
        rep.gap_counts["total"] = int(len(gi))

        def _gap(i: int, k: str) -> dict[str, Any]:
            j = int(gi[i])
            return {"kind": k, "last_bar_before_utc": _iso(ts[j]), "first_bar_after_utc": _iso(ts[j + 1]),
                    "last_bar_before_et": _iso(ts[j], NY)[:16], "first_bar_after_et": _iso(ts[j + 1], NY)[:16],
                    "missing_seconds": int(closed[i]),
                    "missing_bars": int(closed[i] // bs) if bs >= 60 else None}

        rth_i = np.flatnonzero(kind == "rth")
        rep.n_rth_gaps = int(len(rth_i))
        rep.missing_rth_bars_in_gaps = int((closed[rth_i] // max(bs, 60)).sum())
        rep.rth_gaps = [_gap(int(i), "rth") for i in rth_i[:max_list]]
        odd = np.flatnonzero((kind == "holiday_or_outage") | (kind == "intraday_small"))
        rep.unscheduled_gaps = [_gap(int(i), str(kind[i])) for i in odd[:max_list]]
        maint = np.flatnonzero(kind == "maintenance")
        if len(maint):
            start = et_minute_of_day(ts[gi[maint]] + max(bs, 60))   # clock time the break begins
            vals, counts = np.unique(start, return_counts=True)
            mode = int(vals[np.argmax(counts)])
            rep.daily_break_start_et_mode = _hhmm(mode)
            if bs <= 60 and mode != 17 * 60:
                rep.warnings.append(
                    f"the daily break most often starts at {_hhmm(mode)} ET instead of 17:00 ET - the "
                    "timezone given to the loader (or the stamp convention) is probably wrong")
        contiguous = d_ts == bs
        if contiguous.any():
            rep.max_abs_open_gap_ticks_contiguous = int(np.abs(bars.o[1:] - bars.c[:-1])[contiguous].max())
        if rep.n_rth_gaps:
            rep.warnings.append(f"{rep.n_rth_gaps} gaps inside RTH ({rep.missing_rth_bars_in_gaps} missing minutes)")

    # ---- outliers (trailing median -> causal flag)
    rng = pd.Series((bars.h - bars.l).astype(np.float64))
    med = rng.rolling(outlier_window, min_periods=min(30, outlier_window)).median().shift(1)
    flag = ((rng > outlier_mult * med) & (med > 0)).to_numpy()
    rep.n_outlier_bars = int(flag.sum())
    if rep.n_outlier_bars:
        oi = np.flatnonzero(flag)
        ratio = (rng.to_numpy()[oi] / med.to_numpy()[oi])
        top = oi[np.argsort(-ratio, kind="stable")[:25]]
        inst = get_instrument(bars.symbol)
        rep.outlier_bars = [{"bar_utc": _iso(ts[i]), "bar_et": _iso(ts[i], NY)[:16],
                             "range_ticks": int(bars.h[i] - bars.l[i]),
                             "trailing_median_range_ticks": float(med.iloc[i]),
                             "ratio": round(float(rng.iloc[i] / med.iloc[i]), 1),
                             "open": inst.from_ticks(int(bars.o[i])), "high": inst.from_ticks(int(bars.h[i])),
                             "low": inst.from_ticks(int(bars.l[i])), "close": inst.from_ticks(int(bars.c[i])),
                             "volume": int(bars.v[i])} for i in sorted(top.tolist())]

    # ---- rolls
    try:
        rep.suspected_rolls = suspected_rolls(bars, gap_seconds=gap_seconds)
    except KeyError:
        rep.warnings.append("instrument unknown: roll detection skipped")
    for r in rep.suspected_rolls:
        rep.warnings.append(
            f"suspected contract roll ({'+'.join(r['evidence'])}) between {r['prev_bar_utc']} and "
            f"{r['next_bar_utc']}: jump {r['jump_points']:+.2f} points")
    if rep.zero_volume_bars:
        rep.warnings.append(f"{rep.zero_volume_bars} zero-volume bars")
    return rep


# --------------------------------------------------------------------------- empirical cross-checks
def aggregate_loose(fine: Bars, seconds: int, open_shift: int = 0) -> dict[str, np.ndarray]:
    """Aggregate ``fine`` bars into buckets of ``seconds`` WITHOUT any completeness requirement
    (used only for file-vs-file comparisons). ``open_shift`` is subtracted from the stamps first
    (pass ``fine.bar_seconds`` to treat the stamps as bar-close times)."""
    t = fine.ts - int(open_shift)
    key = t // seconds * seconds
    if len(key) == 0:
        z = np.zeros(0, np.int64)
        return {"ts": z, "o": z, "h": z, "l": z, "c": z, "v": z, "n": z}
    first = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    last = np.r_[first[1:], len(key)] - 1
    return {"ts": key[first], "o": fine.o[first], "h": np.maximum.reduceat(fine.h, first),
            "l": np.minimum.reduceat(fine.l, first), "c": fine.c[last],
            "v": np.add.reduceat(fine.v, first), "n": last - first + 1}


def detect_stamp_convention(coarse: Bars, fine: Bars) -> dict[str, Any]:
    """Decide empirically whether file timestamps mark the bar open or the bar close.

    Both inputs must carry the stamps EXACTLY as written in their files (i.e. loaded with
    ``stamp="open"``, no shifting). The fine bars are aggregated into coarse buckets under each
    of the four hypotheses {fine stamps open|close} x {coarse stamps open|close}; under the true
    pair the aggregate reproduces the coarse file's O/H/L/C (and volume), under a false one it
    almost never does. Returns match rates per hypothesis and the winner.
    """
    cs, fs = int(coarse.bar_seconds), int(fine.bar_seconds)
    if cs <= fs or cs % fs:
        raise ValueError("coarse bar size must be a proper multiple of the fine bar size")
    res: dict[str, Any] = {"coarse_bar_seconds": cs, "fine_bar_seconds": fs, "hypotheses": {}}
    best, best_rate = None, -1.0
    for fine_h in ("open", "close"):
        agg = aggregate_loose(fine, cs, fs if fine_h == "close" else 0)
        for coarse_h in ("open", "close"):
            c_open = coarse.ts - (cs if coarse_h == "close" else 0)
            _, ia, ib = np.intersect1d(c_open, agg["ts"], assume_unique=True, return_indices=True)
            name = f"fine_{fine_h}__coarse_{coarse_h}"
            if len(ia) == 0:
                res["hypotheses"][name] = {"n_compared": 0}
                continue
            eq = {k: (getattr(coarse, k)[ia] == agg[k][ib]) for k in ("o", "h", "l", "c", "v")}
            all4 = eq["o"] & eq["h"] & eq["l"] & eq["c"]
            rate = float(all4.mean())
            res["hypotheses"][name] = {
                "n_compared": int(len(ia)), "ohlc_all_match": round(rate, 4),
                "open_match": round(float(eq["o"].mean()), 4), "high_match": round(float(eq["h"].mean()), 4),
                "low_match": round(float(eq["l"].mean()), 4), "close_match": round(float(eq["c"].mean()), 4),
                "volume_match": round(float(eq["v"].mean()), 4)}
            if rate > best_rate:
                best, best_rate = name, rate
    rates = sorted((h.get("ohlc_all_match", 0.0) for h in res["hypotheses"].values()), reverse=True)
    res["best"] = best
    res["best_rate"] = round(best_rate, 4) if best is not None else None
    res["runner_up_rate"] = rates[1] if len(rates) > 1 else None
    if best is None:
        res["fine_stamp"] = res["coarse_stamp"] = None
        res["conclusive"] = False
    else:
        f, c = best.split("__")
        res["fine_stamp"], res["coarse_stamp"] = f.split("_")[1], c.split("_")[1]
        res["conclusive"] = bool(best_rate >= 0.8 and best_rate - (rates[1] if len(rates) > 1 else 0.0) >= 0.4)
    return res


def cross_resolution_check(minute: Bars, sec: Bars, offset_ticks: int = 80) -> dict[str, Any]:
    """Compare a 1-minute file against 1-second bars aggregated to minutes (both bar-open
    stamped), per UTC date. Minutes whose aggregated prices sit ``offset_ticks`` or more away
    from the minute bar cannot be the same contract - they expose a second contract month inside
    the 1-second file (the calendar spread is measured directly from them)."""
    inst = get_instrument(minute.symbol)
    cs = int(minute.bar_seconds)
    agg = aggregate_loose(sec, cs)
    _, ia, ib = np.intersect1d(minute.ts, agg["ts"], assume_unique=True, return_indices=True)
    out: dict[str, Any] = {"n_minutes_compared": int(len(ia)), "offset_threshold_ticks": int(offset_ticks)}
    if len(ia) == 0:
        return out
    d = {k: getattr(minute, k)[ia] - agg[k][ib] for k in ("o", "h", "l", "c")}
    all4 = (d["o"] == 0) & (d["h"] == 0) & (d["l"] == 0) & (d["c"] == 0)
    vol_eq = minute.v[ia] == agg["v"][ib]
    worst = np.maximum.reduce([np.abs(d[k]) for k in d])
    foreign = worst >= offset_ticks
    whole_bar_offset = np.minimum.reduce([d[k] for k in d]) >= offset_ticks     # all four prices lower
    whole_bar_offset |= np.maximum.reduce([d[k] for k in d]) <= -offset_ticks
    partial = (~all4) & (~foreign) & (agg["v"][ib] < minute.v[ia])
    dates = pd.to_datetime(minute.ts[ia], unit="s", utc=True).strftime("%Y-%m-%d").to_numpy()
    vr = agg["v"][ib] / np.maximum(minute.v[ia], 1)
    frame = pd.DataFrame({"date": dates, "match": all4, "vol": vol_eq, "foreign": foreign,
                          "whole": whole_bar_offset, "partial": partial, "dc": d["c"], "vr": vr})
    per = []
    for name, grp in frame.groupby("date", sort=True):
        per.append({"utc_date": name, "minutes": int(len(grp)), "ohlc_match": round(float(grp["match"].mean()), 4),
                    "volume_match": round(float(grp["vol"].mean()), 4),
                    "minutes_with_foreign_prints": int(grp["foreign"].sum()),
                    "minutes_entirely_offset": int(grp["whole"].sum()),
                    "median_volume_ratio_sec_over_min": round(float(grp["vr"].median()), 3)})
    clean_dates = [p["utc_date"] for p in per if p["minutes_with_foreign_prints"] == 0]
    clean = frame["date"].isin(clean_dates).to_numpy()
    signed_worst = np.where(np.abs(d["c"]) >= np.abs(d["o"]), d["c"], d["o"])
    frame["off"] = np.where(np.abs(signed_worst) >= offset_ticks, signed_worst, np.nan)
    for p in per:
        vals = frame.loc[(frame["date"] == p["utc_date"]) & frame["off"].notna(), "off"]
        p["median_other_contract_offset_points"] = (inst.from_ticks(int(round(float(vals.median())))) if len(vals) else None)
    whole_c = d["c"][whole_bar_offset]
    out.update({
        "ohlc_match_all_minutes": round(float(all4.mean()), 4),
        "volume_match_all_minutes": round(float(vol_eq.mean()), 4),
        "ohlc_match_excluding_contaminated_dates": (round(float(all4[clean].mean()), 4) if clean.any() else None),
        "n_minutes_excluding_contaminated_dates": int(clean.sum()),
        "contaminated_utc_dates": [p["utc_date"] for p in per if p["minutes_with_foreign_prints"] > 0],
        "minutes_with_foreign_contract_prints": int(foreign.sum()),
        "minutes_entirely_from_other_contract": int(whole_bar_offset.sum()),
        "calendar_spread_points_median_from_entirely_offset_minutes":
            (inst.from_ticks(int(round(float(np.median(whole_c))))) if len(whole_c) else None),
        "calendar_spread_points_range_from_entirely_offset_minutes":
            ([inst.from_ticks(int(whole_c.min())), inst.from_ticks(int(whole_c.max()))] if len(whole_c) else None),
        "median_volume_ratio_sec_over_min_when_entirely_offset":
            (round(float(np.median(vr[whole_bar_offset])), 3) if whole_bar_offset.any() else None),
        "mismatch_minutes_partial_second_coverage": int(partial.sum()),
        "mismatch_minutes_other": int(((~all4) & ~foreign & ~partial).sum()),
        "per_utc_date": per,
    })
    if whole_bar_offset.any():
        t = minute.ts[ia][whole_bar_offset]
        out["entirely_offset_first_utc"], out["entirely_offset_last_utc"] = _iso(t.min()), _iso(t.max())
    return out


def verified_minutes(minute: Bars, sec: Bars) -> np.ndarray:
    """Boolean mask over ``minute`` bars: True where the 1-second bars reproduce the minute's
    O/H/L/C exactly (so the seconds demonstrably describe the same contract and are complete
    enough to order intrabar events)."""
    agg = aggregate_loose(sec, int(minute.bar_seconds))
    ok = np.zeros(len(minute), dtype=bool)
    _, ia, ib = np.intersect1d(minute.ts, agg["ts"], assume_unique=True, return_indices=True)
    ok[ia] = ((minute.o[ia] == agg["o"][ib]) & (minute.h[ia] == agg["h"][ib])
              & (minute.l[ia] == agg["l"][ib]) & (minute.c[ia] == agg["c"][ib]))
    return ok


def _corr_rth(t: np.ndarray, ca: np.ndarray, cb: np.ndarray, consec: np.ndarray) -> float | None:
    m = consec & rth_mask(t[1:]) & rth_mask(t[:-1])
    ra, rb = np.diff(ca)[m], np.diff(cb)[m]
    if len(ra) < 3 or ra.std() == 0 or rb.std() == 0:
        return None
    return round(float(np.corrcoef(ra, rb)[0, 1]), 6)


def cross_symbol_consistency(a: Bars, b: Bars, big_diff_ticks: int = 20, max_list: int = 20) -> dict[str, Any]:
    """Sanity check of two instruments on the same index (MES vs ES): they must print nearly the
    same price every minute and their minute returns must be almost perfectly correlated.
    Prices are compared in index points expressed in ``a``'s ticks."""
    ia_inst, ib_inst = get_instrument(a.symbol), get_instrument(b.symbol)
    if a.bar_seconds != b.bar_seconds:
        raise ValueError("bar sizes differ")
    scale = float(ib_inst.tick_size) / float(ia_inst.tick_size)
    _, ia, ib = np.intersect1d(a.ts, b.ts, assume_unique=True, return_indices=True)
    out: dict[str, Any] = {"a": a.symbol, "b": b.symbol, "bars_a": len(a), "bars_b": len(b),
                           "common_bars": int(len(ia)), "only_in_a": int(len(a) - len(ia)),
                           "only_in_b": int(len(b) - len(ia))}
    if len(ia) < 3:
        return out
    ca, cb = a.c[ia].astype(np.float64), b.c[ib].astype(np.float64) * scale
    diff = ca - cb
    t = a.ts[ia]
    consec = np.diff(t) == a.bar_seconds
    ra, rb = np.diff(ca)[consec], np.diff(cb)[consec]
    big = np.flatnonzero(np.abs(diff) >= big_diff_ticks)
    calm = (np.abs(diff)[1:] < big_diff_ticks) & (np.abs(diff)[:-1] < big_diff_ticks)
    ra2, rb2 = np.diff(ca)[consec & calm], np.diff(cb)[consec & calm]
    out.update({
        "close_diff_ticks_median_abs": float(np.median(np.abs(diff))),
        "close_diff_ticks_mean_abs": round(float(np.abs(diff).mean()), 4),
        "close_diff_ticks_p99_abs": float(np.percentile(np.abs(diff), 99)),
        "close_diff_ticks_max_abs": float(np.abs(diff).max()),
        "share_within_1_tick": round(float((np.abs(diff) <= 1).mean()), 4),
        "share_within_2_ticks": round(float((np.abs(diff) <= 2).mean()), 4),
        "n_minute_returns": int(len(ra)),
        "minute_return_correlation": (round(float(np.corrcoef(ra, rb)[0, 1]), 6) if len(ra) > 2 and ra.std() > 0 and rb.std() > 0 else None),
        "minute_return_correlation_excluding_dislocated_bars":
            (round(float(np.corrcoef(ra2, rb2)[0, 1]), 6) if len(ra2) > 2 and ra2.std() > 0 and rb2.std() > 0 else None),
        "minute_return_correlation_rth_only": _corr_rth(t, ca, cb, consec),
        "n_bars_diff_ge_threshold": int(len(big)), "big_diff_threshold_ticks": int(big_diff_ticks),
        "big_diff_bars": [{"bar_utc": _iso(t[i]), f"{a.symbol}_close": ia_inst.from_ticks(int(a.c[ia][i])),
                           f"{b.symbol}_close": ib_inst.from_ticks(int(b.c[ib][i])),
                           "diff_points": float(diff[i]) * float(ia_inst.tick_size),
                           f"{a.symbol}_volume": int(a.v[ia][i]), f"{b.symbol}_volume": int(b.v[ib][i])}
                          for i in big[:max_list]],
    })
    oa, ob = a.o[ia].astype(np.float64), b.o[ib].astype(np.float64) * scale
    od = np.abs(oa - ob)
    out["open_diff_ticks_max_abs"] = float(od.max())
    out["n_opens_diff_ge_threshold"] = int((od >= big_diff_ticks).sum())
    return out
