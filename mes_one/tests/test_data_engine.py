"""Sessions, causal resampling, validation/roll detection and same-bar resolution.
Unit tests use SYNTHETIC bars (mesone.core.synthetic) or hand-built arrays; tests on the real
third-party files skip when those files are absent."""
import json

import numpy as np
import pandas as pd
import pytest

from mesone.core.instruments import get_instrument
from mesone.core.simulator import run_backtest
from mesone.core.synthetic import make_bars
from mesone.core.timeutil import trading_day
from mesone.core.types import Bars, ExecConfig, Signal
from mesone.data import (SESSION_NAMES, can_enter_mask, cross_symbol_consistency, detect_stamp_convention,
                         force_flat_mask, last_completed_htf_index, load_default, load_seconds, load_topstepx_csv,
                         resample, resolve_same_bar, roll_segment_ids, rth_mask, same_bar_study, session_flags,
                         session_labels, suspected_rolls, us_market_holidays, validate_bars, verified_minutes)
from mesone.data.loaders import TOPSTEPX_STAMP, find_raw_file
from mesone.data.quality import cross_resolution_check, third_friday


def et(text: str) -> int:
    return int(pd.Timestamp(text, tz="America/New_York").timestamp())


def utc(text: str) -> int:
    return int(pd.Timestamp(text, tz="UTC").timestamp())


def label(text: str) -> str:
    return str(session_labels(np.array([et(text)]))[0])


def flat_bars(ts, price=20000, symbol="MES", bar_seconds=60) -> Bars:
    ts = np.asarray(ts, dtype=np.int64)
    p = np.full(len(ts), price, dtype=np.int64)
    return Bars(symbol, ts, p, p + 2, p - 2, p, np.full(len(ts), 10), bar_seconds, "synthetic:flat", True)


@pytest.fixture(scope="module")
def syn():
    return make_bars(days=5, seed=1)                      # SYNTHETIC full 23h sessions


# =============================================================================== sessions
@pytest.mark.parametrize("when,expected", [
    ("2026-01-14 09:29", "us_premarket"), ("2026-01-14 09:30", "rth_open"), ("2026-01-14 09:59", "rth_open"),
    ("2026-01-14 10:00", "rth_morning"), ("2026-01-14 11:30", "rth_midday"), ("2026-01-14 14:00", "rth_afternoon"),
    ("2026-01-14 15:30", "rth_close"), ("2026-01-14 15:59", "rth_close"), ("2026-01-14 16:00", "post_close"),
    ("2026-01-14 16:59", "post_close"), ("2026-01-14 17:00", "maintenance"), ("2026-01-14 17:59", "maintenance"),
    ("2026-01-14 18:00", "asia"), ("2026-01-14 23:30", "asia"), ("2026-01-14 08:00", "us_premarket"),
    ("2026-01-14 07:59", "london"),
    ("2026-01-16 17:30", "maintenance"), ("2026-01-17 12:00", "maintenance"),      # Friday close, Saturday
    ("2026-01-18 17:59", "maintenance"), ("2026-01-18 18:00", "asia"),             # Sunday re-open
])
def test_session_label_boundaries(when, expected):
    assert label(when) == expected


def test_london_open_is_0300_et_when_clocks_agree():
    for day in ("2026-01-14", "2026-04-06", "2026-07-15", "2026-11-10"):     # both winter / both summer
        assert label(f"{day} 02:59") == "asia" and label(f"{day} 03:00") == "london"


def test_us_uk_dst_mismatch_weeks_move_london_open_to_0400_et():
    # US springs forward 2026-03-08, UK on 2026-03-29: in between 08:00 London is 04:00 ET
    for day in ("2026-03-09", "2026-03-16", "2026-03-27"):
        assert label(f"{day} 03:00") == "asia" and label(f"{day} 03:59") == "asia"
        assert label(f"{day} 04:00") == "london"
    assert label("2026-03-06 03:00") == "london"          # Friday before the US change
    assert label("2026-03-30 03:00") == "london"          # Monday after the UK change
    # autumn: UK falls back 2026-10-25, US on 2026-11-01
    assert label("2026-10-27 03:30") == "asia" and label("2026-10-27 04:00") == "london"
    assert label("2026-10-23 03:00") == "london" and label("2026-11-02 03:00") == "london"
    # sanity of the premise, straight from zoneinfo
    assert pd.Timestamp("2026-03-16 08:00", tz="Europe/London").tz_convert("America/New_York").hour == 4


def test_tokyo_session_has_no_dst():
    winter, summer = utc("2026-01-15 00:00"), utc("2026-07-15 00:00")       # 09:00 JST on both dates
    f = session_flags(np.array([winter, summer, winter - 60, utc("2026-01-15 06:30")]))
    assert list(f["tokyo_cash"]) == [True, True, False, False]              # 09:00-15:30 JST, fixed in UTC
    assert list(f["tokyo_minute"][:2]) == [540, 540]
    assert list(f["et_minute"][:2]) == [19 * 60, 20 * 60]                    # ...but 19:00 EST vs 20:00 EDT
    assert list(session_labels(np.array([winter, summer]))) == ["asia", "asia"]


def test_rth_mask_follows_et_across_dst():
    ts = np.array([utc("2026-01-14 14:29"), utc("2026-01-14 14:30"), utc("2026-01-14 20:59"), utc("2026-01-14 21:00"),
                   utc("2026-07-14 13:29"), utc("2026-07-14 13:30"), utc("2026-07-14 19:59"), utc("2026-07-14 20:00")])
    assert list(rth_mask(ts)) == [False, True, True, False, False, True, True, False]


def test_labels_cover_every_bar_and_agree_with_rth_mask(syn):
    lab = session_labels(syn.ts)
    assert set(lab) <= set(SESSION_NAMES) and "maintenance" not in set(lab)
    assert np.array_equal(np.char.startswith(lab, "rth_"), rth_mask(syn.ts))
    assert {"asia", "london", "us_premarket", "rth_open", "rth_midday", "post_close"} <= set(lab)


def test_can_enter_mask():
    ts = np.array([et(f"2026-01-14 {t}") for t in ("09:29", "09:30", "15:30", "15:31", "16:30", "17:30", "18:00", "03:00")])
    assert list(can_enter_mask(ts)) == [False, True, True, False, False, False, False, False]
    assert list(can_enter_mask(ts, rth_only=False)) == [True, True, True, False, False, False, True, True]
    assert list(can_enter_mask(ts, last_entry_et="11:00")) == [False, True, False, False, False, False, False, False]
    with pytest.raises(ValueError):
        can_enter_mask(ts, last_entry_et="25:00")


def test_force_flat_mask_time_rule():
    ts = np.array([et(f"2026-01-14 {t}") for t in ("03:00", "09:30", "15:54", "15:55", "15:56", "16:59")]
                  + [et("2026-01-14 18:00"), et("2026-01-14 18:01")])
    assert list(force_flat_mask(ts, gap_seconds=10**9)) == [False, False, False, True, True, True, False, False]
    assert list(force_flat_mask(ts, flat_et="15:00", gap_seconds=10**9))[:3] == [False, False, True]


def test_force_flat_true_on_last_bar_before_any_gap_over_30_minutes():
    t0 = et("2026-01-14 10:00")
    ts = np.array([t0, t0 + 60, t0 + 120,                 # contiguous
                   t0 + 120 + 1800,                        # exactly 30 min later: not a gap
                   t0 + 120 + 1800 + 1860,                 # 31 min later: gap
                   t0 + 120 + 1800 + 1920])
    assert list(force_flat_mask(ts)) == [False, False, False, True, False, False]
    assert list(force_flat_mask(ts, gap_seconds=600)) == [False, False, True, True, False, False]


def test_force_flat_covers_every_break_in_full_session_data(syn):
    ff = force_flat_mask(syn.ts)
    before_gap = np.flatnonzero(np.diff(syn.ts) > 1800)
    assert len(before_gap) == 4 and ff[before_gap].all()                     # 4 breaks between 5 sessions
    hourly = resample(syn, 3600)
    assert force_flat_mask(hourly.ts).sum() < len(hourly)                    # coarse bars are not all "gaps"


def test_simulated_positions_never_span_a_gap(syn):
    """Integration with the core simulator: with the masks applied every trade lives on
    contiguous bars, i.e. it never crosses the maintenance break (where a roll jump would sit)."""
    sigs = [Signal(i, 1 if (i // 97) % 2 == 0 else -1, "probe",
                   int(syn.c[i]) - (1 if (i // 97) % 2 == 0 else -1) * 400) for i in range(50, len(syn) - 5, 97)]
    cfg = ExecConfig(max_hold_bars=100000, max_risk_ticks=1000)
    res = run_backtest(syn, sigs, cfg, get_instrument("MES"), can_enter=can_enter_mask(syn.ts, rth_only=False),
                       force_flat=force_flat_mask(syn.ts))
    assert len(res.trades) >= 5
    for t in res.trades:
        assert t.exit_ts - t.entry_ts == 60 * t.bars_held
        assert trading_day(np.array([t.entry_ts]))[0] == trading_day(np.array([t.exit_ts]))[0]
    free = run_backtest(syn, sigs, cfg, get_instrument("MES"))               # without masks trades do span breaks
    assert any(t.exit_ts - t.entry_ts != 60 * t.bars_held for t in free.trades)


# =============================================================================== resampling
def _minute_day(start="2026-01-14 09:00", n=120) -> Bars:
    ts = et(start) + 60 * np.arange(n)
    c = 20000 + np.arange(n)
    return Bars("MES", ts, c - 1, c + 3, c - 4, c, np.arange(1, n + 1), 60, "synthetic:ramp", True)


def test_resample_aggregates_exactly():
    b = _minute_day()
    r = resample(b, 300)
    assert r.bar_seconds == 300 and len(r) == 24 and r.ts[0] == b.ts[0]
    assert (r.o[0], r.h[0], r.l[0], r.c[0], r.v[0]) == (b.o[0], b.h[:5].max(), b.l[:5].min(), b.c[4], b.v[:5].sum())
    assert np.all(np.diff(r.ts) == 300)
    with pytest.raises(ValueError):
        resample(b, 90)


def test_resample_emits_only_complete_bars():
    b = _minute_day(n=118)                                 # last bucket (10:55-11:00) has only 3 of 5 minutes
    assert len(resample(b, 300)) == 23
    keep = np.ones(len(b), bool)
    keep[7] = False                                        # a missing minute inside 09:05-09:10
    holed = Bars("MES", b.ts[keep], b.o[keep], b.h[keep], b.l[keep], b.c[keep], b.v[keep], 60, "synthetic", True)
    r = resample(holed, 300)
    assert len(r) == 22 and (b.ts[5] not in r.ts)
    loose = resample(holed, 300, min_coverage=0.8)
    assert len(loose) == 23 and (b.ts[5] in loose.ts)
    assert et("2026-01-14 10:55") not in loose.ts         # an unfinished trailing bucket is never emitted


def test_htf_bar_is_not_visible_before_it_completes():
    b = _minute_day()                                      # 09:00 .. 10:59
    htf = resample(b, 900)
    idx = last_completed_htf_index(b, htf)
    at = lambda hhmm: int(np.flatnonzero(b.ts == et(f"2026-01-14 {hhmm}"))[0])   # noqa: E731
    i = at("10:07")
    assert htf.ts[idx[i]] == et("2026-01-14 09:45")       # the 10:00-10:15 bar is still forming at 10:07
    assert htf.ts[idx[i]] + 900 <= b.ts[i] + 60
    assert htf.ts[idx[at("10:13")]] == et("2026-01-14 09:45")
    assert htf.ts[idx[at("10:14")]] == et("2026-01-14 10:00")   # complete once the 10:14 bar has closed
    assert idx[at("09:13")] == -1 and idx[at("09:14")] == 0
    # the visible HTF bar never contains information from after the base bar
    for k in range(len(b)):
        if idx[k] >= 0:
            assert htf.h[idx[k]] <= b.h[: k + 1].max() and htf.c[idx[k]] in b.c[: k + 1]


def test_resample_and_htf_index_are_prefix_invariant(syn):
    full = resample(syn, 900)
    full_idx = last_completed_htf_index(syn, full)
    for n in (37, 500, 1379, 1380, 1381, 2000, 3333, len(syn) - 1):
        part = syn.slice(0, n)
        r = resample(part, 900)
        m = len(r)
        assert m <= len(full)
        for name in ("ts", "o", "h", "l", "c", "v"):
            assert np.array_equal(getattr(r, name), getattr(full, name)[:m])
        assert np.array_equal(last_completed_htf_index(part, r), full_idx[:n])


def test_resample_session_anchored_daily_and_4h(syn):
    daily = resample(syn, 86400)
    assert len(daily) == 5 and np.array_equal(trading_day(daily.ts), np.unique(trading_day(syn.ts)))
    assert all(pd.Timestamp(t, unit="s", tz="UTC").tz_convert("America/New_York").hour == 18 for t in daily.ts)
    assert daily.v.sum() == syn.v.sum() and daily.h[0] == syn.h[:1380].max()
    assert len(resample(syn, 4 * 3600)) == 5 * 6           # 5 full 4h buckets + the truncated 14:00-17:00 one
    idx = last_completed_htf_index(syn, daily)
    assert idx[1379] == -1 and idx[1380] == 0              # yesterday's bar appears with the next session's first bar


# =============================================================================== validation
def test_validate_clean_synthetic_sessions(syn):
    rep = validate_bars(syn)
    assert rep.n_bars == len(syn) and rep.n_trading_days == 5 and rep.n_days_full_rth == 5
    assert rep.median_globex_coverage == 1.0 and rep.median_rth_coverage == 1.0
    assert rep.gap_counts["rth"] == 0 and rep.gap_counts["maintenance"] == 4 and rep.n_rth_gaps == 0
    assert rep.daily_break_start_et_mode == "17:00" and rep.incomplete_rth_days == []
    assert rep.suspected_rolls == [] and rep.synthetic
    assert all(d["minutes_covered"] == 1380 and d["rth_minutes"] == 390 for d in rep.per_day)
    json.dumps(rep.to_dict())                              # plain JSON-serialisable


def test_validate_finds_rth_gap_zero_volume_and_outlier(syn):
    i0 = int(np.flatnonzero(rth_mask(syn.ts))[100])
    keep = np.ones(len(syn), bool)
    keep[i0:i0 + 10] = False
    h, v = syn.h.copy(), syn.v.copy()
    j = i0 + 200
    h[j] += 2000
    v[i0 + 50] = 0
    b = Bars("MES", syn.ts[keep], syn.o[keep], h[keep], syn.l[keep], syn.c[keep], v[keep], 60, "synthetic:holed", True)
    rep = validate_bars(b)
    assert rep.n_rth_gaps == 1 and rep.missing_rth_bars_in_gaps == 10 and rep.rth_gaps[0]["missing_bars"] == 10
    assert rep.zero_volume_bars == 1 and rep.n_days_full_rth == 4
    assert rep.incomplete_rth_days[0]["rth_minutes"] == 380
    assert pd.Timestamp(int(syn.ts[j]), unit="s", tz="UTC").strftime("%Y-%m-%dT%H:%M:%S+0000") in \
        {o["bar_utc"] for o in rep.outlier_bars}
    assert any("gaps inside RTH" in w for w in rep.warnings)


def test_validate_flags_wrong_timezone_via_break_time(syn):
    shifted = Bars("MES", syn.ts + 3600, syn.o, syn.h, syn.l, syn.c, syn.v, 60, "synthetic:shifted", True)
    rep = validate_bars(shifted)
    assert rep.daily_break_start_et_mode == "18:00"
    assert any("timezone" in w for w in rep.warnings)


def test_validate_picks_up_loader_statistics(tmp_path):
    p = tmp_path / "MES_1min_x.csv"
    p.write_text("datetime,open,high,low,close,volume\n2026-01-20T14:30:00,100,101,99,100.1,5\n"
                 "2026-01-20T14:30:00,100,101,99,100.1,5\n2026-01-20T14:31:00,100,101,99,100,0\n")
    rep = validate_bars(load_topstepx_csv(p, "MES"))
    assert rep.duplicate_rows_dropped == 1 and rep.zero_volume_bars == 1
    assert rep.off_grid_price_values == 2                  # counted over the rows as read (both copies)
    assert validate_bars(flat_bars([])).warnings == ["no bars"]


def test_calendar_helpers():
    from datetime import date
    h = us_market_holidays(2026)
    assert h[date(2026, 4, 3)] == "Good Friday" and h[date(2026, 2, 16)] == "Presidents' Day"
    assert h[date(2026, 11, 26)] == "Thanksgiving" and date(2026, 7, 3) in h      # 4 July 2026 is a Saturday
    assert third_friday(2026, 3) == date(2026, 3, 20) and third_friday(2024, 3) == date(2024, 3, 15)


# ----- roll detection on SYNTHETIC data spanning the June 2024 expiry (third Friday = 2024-06-21).
# (June, not March: core.synthetic.make_bars drifts by one hour across a DST change.)
@pytest.fixture(scope="module")
def roll_base():
    return make_bars(days=20, seed=4, start="2024-06-03")


def _with_jump(b: Bars, at_et: str, ticks: int, vol_factor: float = 1.0) -> tuple[Bars, int]:
    k = int(np.searchsorted(b.ts, et(at_et)))
    add = np.where(np.arange(len(b)) >= k, ticks, 0)
    v = np.where(np.arange(len(b)) >= k, np.maximum((b.v * vol_factor).astype(np.int64), 1), b.v)
    return Bars(b.symbol, b.ts, b.o + add, b.h + add, b.l + add, b.c + add, v, 60, "synthetic:jump", True), k


def test_no_roll_reported_on_continuous_synthetic_series(roll_base):
    assert suspected_rolls(roll_base) == []
    assert roll_segment_ids(roll_base).max() == 0


def test_roll_jump_inside_window_is_detected_at_the_right_bar(roll_base):
    b, k = _with_jump(roll_base, "2024-06-16 18:00", 200)          # Sunday re-open before expiry week
    rolls = suspected_rolls(b)
    assert len(rolls) == 1
    r = rolls[0]
    assert r["next_idx"] == k and r["prev_idx"] == k - 1 and r["jump_ticks"] == 200 and r["jump_points"] == 50.0
    assert r["evidence"] == ["price_jump"] and r["break_kind"] == "weekend" and r["expiry_date"] == "2024-06-21"
    seg = roll_segment_ids(b)
    assert seg[k - 1] == 0 and seg[k] == 1 and seg[-1] == 1
    assert force_flat_mask(b.ts)[k - 1]                              # nobody holds a position across it
    assert validate_bars(b).suspected_rolls == rolls


def test_jump_outside_roll_window_is_not_called_a_roll_without_volume_evidence(roll_base):
    b, _ = _with_jump(roll_base, "2024-06-09 18:00", 200)           # 12 days before expiry: a plain gap
    assert suspected_rolls(b) == []
    b2, k = _with_jump(roll_base, "2024-06-09 18:00", 200, vol_factor=0.02)   # ...but with collapsing volume
    rolls = suspected_rolls(b2)
    assert [r["next_idx"] for r in rolls] == [k] and rolls[0]["evidence"] == ["price_jump", "volume_shift"]
    small, _ = _with_jump(roll_base, "2024-06-16 18:00", 20)        # 5 points: below the 0.2% threshold
    assert suspected_rolls(small) == []


def test_data_hole_inside_trading_hours_is_not_a_roll_candidate(roll_base):
    b, k = _with_jump(roll_base, "2024-06-18 12:00", 200)
    keep = np.ones(len(b), bool)
    keep[k - 120:k] = False                                         # 2-hour hole before the jump, mid-session
    holed = Bars("MES", b.ts[keep], b.o[keep], b.h[keep], b.l[keep], b.c[keep], b.v[keep], 60, "synthetic", True)
    assert suspected_rolls(holed) == []


# ----- stamp-convention detection and cross checks on synthetic data
def test_detect_stamp_convention_recovers_known_conventions():
    m = make_bars(days=2, seed=9, rth_only=True)
    five = resample(m, 300)
    d = detect_stamp_convention(five, m)
    assert (d["fine_stamp"], d["coarse_stamp"], d["conclusive"]) == ("open", "open", True) and d["best_rate"] == 1.0
    five_close = Bars("MES", five.ts + 300, five.o, five.h, five.l, five.c, five.v, 300, "synthetic", True)
    assert detect_stamp_convention(five_close, m)["coarse_stamp"] == "close"
    m_close = Bars("MES", m.ts + 60, m.o, m.h, m.l, m.c, m.v, 60, "synthetic", True)
    d2 = detect_stamp_convention(five, m_close)
    assert (d2["fine_stamp"], d2["coarse_stamp"]) == ("close", "open")
    with pytest.raises(ValueError):
        detect_stamp_convention(m, five)


def test_cross_resolution_check_exposes_foreign_contract_prints():
    m = make_bars(days=1, seed=2, rth_only=True)
    five = resample(m, 300)
    assert cross_resolution_check(five, m)["ohlc_match_all_minutes"] == 1.0 and verified_minutes(five, m).all()
    add = np.where((np.arange(len(m)) >= 100) & (np.arange(len(m)) < 150), -204, 0)     # 10 buckets, 51 points lower
    mixed = Bars("MES", m.ts, m.o + add, m.h + add, m.l + add, m.c + add, m.v, 60, "synthetic", True)
    x = cross_resolution_check(five, mixed)
    assert x["minutes_entirely_from_other_contract"] == 10
    assert x["calendar_spread_points_median_from_entirely_offset_minutes"] == 51.0
    v = verified_minutes(five, mixed)
    assert v.sum() == len(five) - 10 and not v[20:30].any()


def test_cross_symbol_consistency_on_identical_series():
    a = make_bars(days=1, seed=3, rth_only=True)
    b = Bars("ES", a.ts, a.o, a.h, a.l, a.c, a.v, 60, "synthetic", True)
    c = cross_symbol_consistency(a, b)
    assert c["minute_return_correlation"] == 1.0 and c["close_diff_ticks_max_abs"] == 0.0 and c["only_in_a"] == 0


# =============================================================================== same bar
def _sec(rows, t0=1_800_000_000) -> Bars:
    """rows: (second offset, low, high) around a 20000 open; SYNTHETIC hand-built seconds."""
    off, lo, hi = (np.array(x, dtype=np.int64) for x in zip(*rows))
    return Bars("MES", t0 + off, lo, hi, lo, hi, np.ones(len(off), np.int64), 1, "synthetic:sec", True)


T0 = 1_800_000_000          # a multiple of 60


def test_resolve_same_bar_orders_stop_and_target():
    stop_first = _sec([(0, 19999, 20001), (5, 19992, 19996), (30, 20020, 20026)])
    assert resolve_same_bar(stop_first, T0, 1, 19992, 20024) == "stop"
    assert resolve_same_bar(stop_first, T0, -1, 20024, 19993) == "target"      # mirror: short reaches 19992 first
    target_first = _sec([(0, 19999, 20001), (5, 20010, 20025), (30, 19990, 19996)])
    assert resolve_same_bar(target_first, T0, 1, 19992, 20024) == "target"
    assert resolve_same_bar(target_first, T0, -1, 20024, 19993) == "stop"


def test_resolve_same_bar_other_outcomes_and_fill_rule():
    both = _sec([(0, 19999, 20001), (7, 19990, 20030)])
    assert resolve_same_bar(both, T0, 1, 19992, 20024) == "ambiguous"
    quiet = _sec([(0, 19999, 20001), (40, 19995, 20024)])
    assert resolve_same_bar(quiet, T0, 1, 19992, 20024) == "neither"           # touch of the target is not a fill
    assert resolve_same_bar(quiet, T0, 1, 19992, 20024, through_ticks=0) == "target"
    assert resolve_same_bar(quiet, T0, 1, 19995, 20024) == "stop"              # stop triggers AT the level
    assert resolve_same_bar(quiet, T0 + 60, 1, 19992, 20024) == "no_data"      # nothing in the next minute
    late = _sec([(0, 19999, 20001), (61, 19000, 19000)])
    assert resolve_same_bar(late, T0, 1, 19992, 20024) == "neither"            # second 61 belongs to the next minute
    with pytest.raises(ValueError):
        resolve_same_bar(quiet, T0, 0, 19992, 20024)
    with pytest.raises(ValueError):
        resolve_same_bar(quiet, T0, 1, 20024, 19992)


def test_resolve_same_bar_matches_brute_force():
    rng = np.random.default_rng(0)                       # SYNTHETIC random walks, used only to cross-check the code
    for trial in range(200):
        steps = rng.integers(-6, 7, size=60).cumsum() + 20000
        lo, hi = steps - rng.integers(0, 3, 60), steps + rng.integers(0, 3, 60)
        keep = rng.random(60) < 0.8
        keep[0] = True
        sec = Bars("MES", T0 + np.arange(60)[keep], lo[keep], hi[keep], lo[keep], hi[keep], np.ones(keep.sum(), np.int64), 1, "synthetic", True)
        side = 1 if trial % 2 == 0 else -1
        stop, target = 20000 - side * 8, 20000 + side * 24
        expected = "neither"
        for a, b_ in zip(lo[keep], hi[keep]):
            s_hit = (a <= stop) if side == 1 else (b_ >= stop)
            t_hit = (b_ >= target + 1) if side == 1 else (a <= target - 1)
            if s_hit or t_hit:
                expected = "ambiguous" if (s_hit and t_hit) else ("stop" if s_hit else "target")
                break
        assert resolve_same_bar(sec, T0, side, stop, target) == expected


def _study_fixture():
    """Three RTH minutes at 20000; minute 1 spans stop AND target of an 8-tick bracket."""
    t0 = et("2026-01-14 10:00")
    ts = t0 + 60 * np.arange(4)
    o = np.array([20000, 20000, 20000, 20000])
    h = np.array([20002, 20030, 20002, 20002])
    l = np.array([19998, 19990, 19998, 19998])
    c = np.array([20000, 20000, 20000, 20000])
    minute = Bars("MES", ts, o, h, l, c, np.full(4, 10), 60, "synthetic:study", True)
    rows = []
    for k in range(4):
        base = 60 * k
        if k == 1:      # open 20000, DOWN to 19990 first, then up to 20030, close 20000
            rows += [(base, 20000, 20000, 20000, 20000), (base + 10, 20000, 20000, 19990, 19990),
                     (base + 30, 19990, 20030, 19990, 20030), (base + 50, 20030, 20030, 20000, 20000)]
        else:
            rows += [(base, 20000, 20002, 19998, 20000)]
    a = np.array(rows, dtype=np.int64)
    sec = Bars("MES", t0 + a[:, 0], a[:, 1], a[:, 2], a[:, 3], a[:, 4], np.ones(len(a), np.int64), 1, "synthetic:sec", True)
    return minute, sec


def test_same_bar_study_counts_and_resolution():
    minute, sec = _study_fixture()
    assert verified_minutes(minute, sec).all()
    out = same_bar_study(minute, sec, risk_ticks_list=(8,), rr=3.0, max_hold_bars=10)
    r = out["by_risk"]["8"]
    # longs opened at minute 0 and at minute 1 both meet stop (19992) and target (20024) inside minute 1;
    # the seconds show the low came first -> stop first. Shorts: target (19976) is never reached, stop 20008 is.
    assert r["long"]["same_bar"] == 2 and r["long"]["sec_stop_first"] == 2 and r["long"]["sec_target_first"] == 0
    assert r["long"]["same_bar_on_entry_bar"] == 1
    assert r["short"]["same_bar"] == 0 and r["short"]["resolved_stop"] == 2
    for side in ("long", "short"):
        a = r[side]
        assert a["brackets"] == 4 == a["resolved_stop"] + a["resolved_target"] + a["unresolved"] + a["same_bar"]
    assert out["overall"]["stop_first_share_of_decided"] == 1.0 and out["sample"]["distinct_same_bar_minutes"] == 1
    assert out == same_bar_study(minute, sec, risk_ticks_list=(8,), rr=3.0, max_hold_bars=10)   # deterministic
    json.dumps(out)


def test_same_bar_study_requires_verified_seconds_and_respects_gaps():
    minute, sec = _study_fixture()
    bad = Bars("MES", sec.ts, sec.o, sec.h + 1, sec.l, sec.c, sec.v, 1, "synthetic:sec", True)   # highs disagree
    out = same_bar_study(minute, bad, risk_ticks_list=(8,), max_hold_bars=10)
    assert out["by_risk"]["8"]["long"]["no_verified_seconds"] == 2 and out["overall"]["sec_stop_first"] == 0
    assert out["overall"]["stop_first_share_of_decided"] is None
    ts = minute.ts.copy()
    ts[1:] += 600                                         # a hole after minute 0: its bracket must not cross it
    gapped = Bars("MES", ts, minute.o, minute.h, minute.l, minute.c, minute.v, 60, "synthetic", True)
    g = same_bar_study(gapped, sec, risk_ticks_list=(8,), max_hold_bars=10)["by_risk"]["8"]["long"]
    assert g["same_bar"] == 1 and g["unresolved"] == 3


# =============================================================================== real files
@pytest.fixture(scope="module")
def real():
    try:
        return {"MES": load_default("MES"), "ES": load_default("ES"), "SEC": load_seconds("MES")}
    except FileNotFoundError:
        pytest.skip("local third-party CSV files are not present")


def test_real_files_load_clean(real):
    m, s = real["MES"], real["SEC"]
    assert m.bar_seconds == 60 and s.bar_seconds == 1 and len(m) > 80_000 and len(s) > 500_000
    assert m.ts[0] == utc("2026-01-20 13:27:00") and np.all(m.ts % 60 == 0)
    st = m.load_stats
    assert st["rows_out"] == st["rows_read"] and st["offgrid_price_values"] == 0
    assert st["duplicate_rows_identical"] + st["duplicate_rows_conflicting"] + st["rows_out_of_order"] == 0


def test_real_timestamps_mark_the_bar_open(real):
    d = detect_stamp_convention(real["MES"], real["SEC"])
    assert d["best"] == "fine_open__coarse_open" and d["conclusive"] and TOPSTEPX_STAMP == "open"
    h = d["hypotheses"]
    assert h["fine_open__coarse_open"]["ohlc_all_match"] > 0.94
    assert max(h[k]["ohlc_all_match"] for k in h if k != "fine_open__coarse_open") < 0.25
    five = load_topstepx_csv(find_raw_file("MES", "5min"), "MES", 300)
    ours = resample(real["MES"], 300)                      # the vendor's own 5-minute file agrees with ours
    _, ia, ib = np.intersect1d(five.ts, ours.ts, return_indices=True)
    assert len(ia) > 16_000
    for name in ("o", "h", "l", "c", "v"):
        assert np.array_equal(getattr(five, name)[ia], getattr(ours, name)[ib])


def test_real_validation_and_roll(real):
    rep = validate_bars(real["MES"])
    assert rep.n_trading_days == 63 and rep.n_days_full_rth == 60 and rep.n_rth_gaps == 0
    assert rep.daily_break_start_et_mode == "17:00" and rep.zero_volume_bars == 0
    assert {d["trading_day"] for d in rep.incomplete_rth_days} == {20260216, 20260403, 20260416}
    rolls = suspected_rolls(real["MES"])
    assert len(rolls) == 1 and rolls[0]["next_bar_utc"].startswith("2026-03-15T22:00")
    assert rolls[0]["jump_ticks"] == 144 and rolls[0]["evidence"] == ["price_jump"]
    assert force_flat_mask(real["MES"].ts)[rolls[0]["prev_idx"]]
    es = suspected_rolls(real["ES"])
    assert len(es) == 1 and es[0]["next_bar_utc"] == rolls[0]["next_bar_utc"] and es[0]["jump_ticks"] == 138
    x = cross_resolution_check(real["MES"], real["SEC"])
    assert x["contaminated_utc_dates"] == ["2026-03-15", "2026-03-18"]
    assert x["calendar_spread_points_median_from_entirely_offset_minutes"] == 51.0
    assert x["ohlc_match_excluding_contaminated_dates"] > 0.99


def test_real_mes_es_consistency(real):
    c = cross_symbol_consistency(real["MES"], real["ES"])
    assert c["minute_return_correlation"] > 0.98 and c["close_diff_ticks_median_abs"] <= 1.0
    assert c["share_within_2_ticks"] > 0.99


def test_real_same_bar_study_and_report(real, tmp_path):
    from mesone.data.report import build_report, render_markdown
    rep = build_report(manifest_dir=tmp_path)
    sb = rep["same_bar_study"]
    for v in sb["by_risk"].values():
        for side in ("long", "short"):
            a = v[side]
            assert a["brackets"] == a["resolved_stop"] + a["resolved_target"] + a["unresolved"] + a["same_bar"]
            assert a["same_bar"] == a["sec_stop_first"] + a["sec_target_first"] + a["sec_ambiguous"] + a["no_verified_seconds"]
    assert sb["overall"]["same_bar_cases_with_verified_seconds"] > 0
    assert set(rep["datasets"]) == {"MES_1min", "ES_1min", "MES_1sec", "ES_1sec"}
    assert rep["timestamp_convention"]["conclusion"]["one_minute_files_stamp"] == "open"
    md = render_markdown(json.loads(json.dumps(rep, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))))
    assert "bar OPEN" in md and "Contract roll" in md
