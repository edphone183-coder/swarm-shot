"""Features: causality (prefix invariance), agreement with slow loop-based references, sessions.

Synthetic bars come from ``mesone.core.synthetic.make_bars`` (SYNTHETIC, engineering tests only).
Tests on the local third-party 1-minute file are skipped when the file is absent and assert
structural properties only -- no performance numbers are produced or checked here.
"""
from __future__ import annotations

import functools
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from mesone.core.instruments import get_instrument
from mesone.core.synthetic import make_bars
from mesone.core.types import Bars
from mesone.features import (FEATURE_COLUMNS, PRICE_LEVEL_COLUMNS, FeatureParams, assert_causal,
                             compute_features)

REAL_FILE = Path(__file__).resolve().parents[1] / "data" / "raw" / "topstepx_github" / "MES_1min_20260120_20260415.csv"
NY = "America/New_York"


# ----------------------------------------------------------------------------- shared helpers
@functools.lru_cache(maxsize=None)
def synth(days: int, seed: int, rth_only: bool = False, start: str = "2024-01-08") -> Bars:
    """SYNTHETIC driftless bars (cached; never mutate the result)."""
    return make_bars(days=days, seed=seed, rth_only=rth_only, start=start)


@functools.lru_cache(maxsize=None)
def synth_feats(days: int, seed: int, rth_only: bool = False, start: str = "2024-01-08") -> pd.DataFrame:
    return compute_features(synth(days, seed, rth_only, start))


@functools.lru_cache(maxsize=None)
def _load_real() -> Bars | None:
    if not REAL_FILE.exists():
        return None
    df = pd.read_csv(REAL_FILE)
    ts = pd.to_datetime(df["datetime"], utc=True).astype("datetime64[s, UTC]").astype("int64").to_numpy()
    inst = get_instrument("MES")
    cols = [inst.to_ticks_array(df[k].to_numpy()) for k in ("open", "high", "low", "close")]
    # the stamp is ASSUMED to be the bar open here (the data module owns the real determination)
    return Bars("MES", ts, *cols, df["volume"].to_numpy(), 60, "topstepx_github(third-party, unverified)")


def real_bars() -> Bars:
    b = _load_real()
    if b is None:
        pytest.skip(f"real data file not present: {REAL_FILE}")
    return b


def mk(rows, start: str = "2024-01-09 08:30", vol: int = 100) -> Bars:
    """Hand-built 1-minute bars from (o, h, l, c[, v]) rows starting at an ET wall-clock time."""
    t0 = int(pd.Timestamp(start, tz=NY).timestamp())
    a = np.array([r[:4] for r in rows], dtype=np.int64)
    v = np.array([r[4] if len(r) > 4 else vol for r in rows], dtype=np.int64)
    return Bars("MES", t0 + 60 * np.arange(len(a)), a[:, 0], a[:, 1], a[:, 2], a[:, 3], v)


def concat(*parts: Bars) -> Bars:
    cat = lambda name: np.concatenate([getattr(p, name) for p in parts])
    return Bars(parts[0].symbol, cat("ts"), cat("o"), cat("h"), cat("l"), cat("c"), cat("v"))


def drop_bars(b: Bars, keep: np.ndarray) -> Bars:
    return Bars(b.symbol, b.ts[keep], b.o[keep], b.h[keep], b.l[keep], b.c[keep], b.v[keep], b.bar_seconds)


def with_gaps(b: Bars, seed: int) -> Bars:
    """Remove random single bars and a few multi-bar chunks (data holes)."""
    rng = np.random.default_rng(seed)
    keep = rng.random(len(b)) > 0.01
    for s in rng.integers(0, len(b) - 50, size=6):
        keep[s:s + int(rng.integers(2, 45))] = False
    return drop_bars(b, keep)


# ----------------------------------------------------------------------------- slow reference
def _labels(b: Bars):
    loc = pd.to_datetime(b.ts, unit="s", utc=True).tz_convert(NY)
    minute = (loc.hour * 60 + loc.minute).to_numpy()
    sh = loc + pd.Timedelta(hours=6)
    day = (sh.year * 10000 + sh.month * 100 + sh.day).to_numpy()
    return minute, day


def reference_row(b: Bars, i: int, minute: np.ndarray, day: np.ndarray) -> dict[str, float]:
    """Loop-based re-derivation of selected features from bars[0..i] ONLY (slices end at i)."""
    P = FeatureParams()
    ts = b.ts[:i + 1]
    o, h, l, c, v = (x[:i + 1].astype(float) for x in (b.o, b.h, b.l, b.c, b.v))
    m, d = minute[:i + 1], day[:i + 1]
    nan = float("nan")
    out: dict[str, float] = {}

    def tr(j: int) -> float:
        if j == 0 or ts[j] - ts[j - 1] > 60 + 300:
            return h[j] - l[j]
        return max(h[j] - l[j], abs(h[j] - c[j - 1]), abs(l[j] - c[j - 1]))

    atr = float(np.mean([tr(j) for j in range(i - 13, i + 1)])) if i >= 13 else nan
    out["atr14"] = atr
    a = atr if atr > 0 else nan
    if i >= 30 and ts[i] - ts[i - 30] <= 1800 + 300:
        net = c[i] - c[i - 30]
        path = sum(abs(c[j] - c[j - 1]) for j in range(i - 29, i + 1))
        out["trend30"] = net / a
        out["eff30"] = abs(net) / path if path > 0 else 0.0
    else:
        out["trend30"] = out["eff30"] = nan
    if i >= 29 and ts[i] - ts[i - 29] <= 29 * 60 + 300:
        out["linreg_slope30"] = float(np.polyfit(np.arange(30.0), c[i - 29:i + 1], 1)[0]) / a
    else:
        out["linreg_slope30"] = nan
    rng = h - l
    out["range_pctile"] = float(np.mean(rng[i - 390:i] <= rng[i])) if i >= 390 else nan

    def htf_closes(tf: int) -> list[float]:
        lo = max(0, i - 3000)                            # 3000 bars always hold > 9 completed hours
        bk = ts[lo:] // tf
        done = (bk + 1) * tf <= ts[i] + 60               # bucket fully in the past at the close of bar i
        return pd.Series(c[lo:][done]).groupby(bk[done]).last().sort_index().tolist()

    for label, tf in (("htf5", 300), ("htf15", 900), ("htf60", 3600)):
        hc = htf_closes(tf)
        out[f"{label}_trend"] = (hc[-1] - hc[-5]) / a if len(hc) >= 5 else nan
        if label == "htf15":
            if len(hc) >= 9:
                den = sum(abs(hc[k] - hc[k - 1]) for k in range(len(hc) - 8, len(hc)))
                out["htf15_eff"] = abs(hc[-1] - hc[-9]) / den if den > 0 else 0.0
            else:
                out["htf15_eff"] = nan

    today = d == d[i]
    tp = (h + l + c) / 3.0
    out["vwap_dev_atr"] = (c[i] - np.sum(tp[today] * v[today]) / np.sum(v[today])) / a
    rth = (m >= 570) & (m < 960)
    if rth[i]:
        sel = today & rth
        out["rth_vwap_dev_atr"] = (c[i] - np.sum(tp[sel] * v[sel]) / np.sum(v[sel])) / a
        out["mins_to_rth_close"] = 960.0 - (m[i] + 1)
        out["mins_remaining_expected_range"] = atr * math.sqrt(960.0 - (m[i] + 1))
    else:
        out["rth_vwap_dev_atr"] = out["mins_to_rth_close"] = out["mins_remaining_expected_range"] = nan

    days = sorted(set(d.tolist()))
    prior_days = [x for x in days if x < d[i]][-P.relvol_days:]
    means = [float(np.mean(v[(d == x) & (m == m[i])])) for x in prior_days if np.any((d == x) & (m == m[i]))]
    out["rel_volume"] = v[i] / np.mean(means) if len(means) >= P.relvol_min_days and np.mean(means) > 0 else nan

    rth_days = [x for x in days if x < d[i] and np.any((d == x) & rth)]
    if rth_days:
        sel = (d == rth_days[-1]) & rth
        out["pdh_dist"] = (c[i] - h[sel].max()) / a
        out["pdl_dist"] = (c[i] - l[sel].min()) / a
        out["pdc_dist"] = (c[i] - c[sel][-1]) / a
    else:
        out["pdh_dist"] = out["pdl_dist"] = out["pdc_dist"] = nan
    on = today & ((m >= 1080) | (m < 570))
    out["onh_dist"] = (c[i] - h[on].max()) / a if on.any() else nan
    out["onl_dist"] = (c[i] - l[on].min()) / a if on.any() else nan
    orb = today & (m >= 570) & (m < 600)
    if 600 <= m[i] < 1080 and orb.sum() >= P.or_min_bars:
        out["orh_dist"] = (c[i] - h[orb].max()) / a
        out["orl_dist"] = (c[i] - l[orb].min()) / a
    else:
        out["orh_dist"] = out["orl_dist"] = nan
    out["round25_dist"] = (c[i] - round(c[i] / 100.0) * 100.0) / a if c[i] % 100 != 50 else nan   # skip exact ties
    out["round100_dist"] = (c[i] - round(c[i] / 400.0) * 400.0) / a if c[i] % 400 != 200 else nan

    for k in (3, 10):
        highs, lows = [], []
        for p in range(i - k, max(k - 1, i - 400), -1):          # newest first; p + k <= i by construction
            if len(highs) < 2 and h[p] > h[p - k:p].max() and h[p] >= h[p + 1:p + k + 1].max():
                highs.append(p)
            if len(lows) < 2 and l[p] < l[p - k:p].min() and l[p] <= l[p + 1:p + k + 1].min():
                lows.append(p)
            if len(highs) == 2 and len(lows) == 2:
                break
        truncated = i > 400                                      # search window may hide older pivots
        if highs:
            out[f"last_swing_high_k{k}"] = h[highs[0]]
            out[f"bars_since_swing_high_k{k}"] = float(i - highs[0])
        elif not truncated:
            out[f"last_swing_high_k{k}"] = out[f"bars_since_swing_high_k{k}"] = nan
        if lows:
            out[f"last_swing_low_k{k}"] = l[lows[0]]
            out[f"bars_since_swing_low_k{k}"] = float(i - lows[0])
        elif not truncated:
            out[f"last_swing_low_k{k}"] = out[f"bars_since_swing_low_k{k}"] = nan
        if len(highs) == 2 and len(lows) == 2:
            hh, hl = h[highs[0]] > h[highs[1]], l[lows[0]] > l[lows[1]]
            lh, ll = h[highs[0]] < h[highs[1]], l[lows[0]] < l[lows[1]]
            out[f"structure_state_k{k}"] = 1.0 if (hh and hl) else (-1.0 if (lh and ll) else 0.0)
        elif not truncated:
            out[f"structure_state_k{k}"] = nan

    bull = (0.0, nan)
    bear = (0.0, nan)
    for g in range(i, max(1, i - P.fvg_lookback - 1), -1):
        if l[g] > h[g - 2] and (g == i or l[g + 1:i + 1].min() > h[g - 2]):
            bull = (l[g] - h[g - 2], l[g]); break
    for g in range(i, max(1, i - P.fvg_lookback - 1), -1):
        if h[g] < l[g - 2] and (g == i or h[g + 1:i + 1].max() < l[g - 2]):
            bear = (l[g - 2] - h[g], h[g]); break
    if i >= 2:
        out["fvg_bull_size_atr"] = bull[0] / a
        out["fvg_bull_dist_atr"] = (c[i] - bull[1]) / a
        out["fvg_bear_size_atr"] = bear[0] / a
        out["fvg_bear_dist_atr"] = (c[i] - bear[1]) / a
    r = h[i] - l[i]
    out["body_ratio"] = abs(c[i] - o[i]) / r if r > 0 else 0.0
    out["close_loc"] = (c[i] - l[i]) / r if r > 0 else 0.5
    out["upper_wick_ratio"] = (h[i] - max(o[i], c[i])) / r if r > 0 else 0.0
    out["lower_wick_ratio"] = (min(o[i], c[i]) - l[i]) / r if r > 0 else 0.0
    return out


def _check_against_reference(b: Bars, idxs) -> int:
    feats = compute_features(b)
    minute, day = _labels(b)
    compared = 0
    for i in idxs:
        ref = reference_row(b, int(i), minute, day)
        for k, want in ref.items():
            if k.startswith("round") and math.isnan(want):
                continue
            got = float(feats[k].iloc[int(i)])
            ok = (math.isnan(want) and math.isnan(got)) or math.isclose(got, want, rel_tol=1e-9, abs_tol=1e-9)
            assert ok, f"feature {k} at bar {i}: vectorised {got!r} != reference {want!r}"
            compared += 1
    return compared


# ----------------------------------------------------------------------------- frame contract
def test_frame_shape_dtypes_and_columns():
    b = synth(3, 1)
    f = compute_features(b)
    assert isinstance(f.index, pd.RangeIndex) and len(f) == len(b)
    assert tuple(f.columns) == FEATURE_COLUMNS
    assert all(dt.kind in "if" for dt in f.dtypes), "numeric columns only"
    for k in ("atr14", "atr60", "rv30", "range_pctile", "trend30", "eff30", "ema_fast_slow", "linreg_slope30",
              "htf5_trend", "htf15_trend", "htf60_trend", "htf15_eff", "vwap_dev_atr", "rth_vwap_dev_atr",
              "rel_volume", "et_minute", "mins_since_rth_open", "is_rth", "dow", "mins_to_rth_close",
              "pdh_dist", "pdl_dist", "pdc_dist", "onh_dist", "onl_dist", "orh_dist", "orl_dist",
              "round25_dist", "round100_dist", "fvg_bull_size_atr", "fvg_bear_size_atr",
              "body_ratio", "close_loc", "upper_wick_ratio", "lower_wick_ratio", "mins_remaining_expected_range"):
        assert k in f.columns, k
    for k in (3, 10):
        for stem in ("last_swing_high", "last_swing_low", "bars_since_swing_high", "bars_since_swing_low",
                     "structure_state"):
            assert f"{stem}_k{k}" in f.columns
    assert set(PRICE_LEVEL_COLUMNS) <= set(f.columns)


def test_no_fabricated_order_flow_columns():
    banned = ("cvd", "delta", "bid", "ask", "imbalance", "orderflow", "order_flow", "footprint")
    assert not [c for c in FEATURE_COLUMNS if any(x in c.lower() for x in banned)]


def test_warmup_is_nan_and_values_are_finite_or_nan():
    f = synth_feats(6, 2)
    assert f["atr14"].iloc[:13].isna().all() and f["atr14"].iloc[13:].notna().all()
    assert f["atr60"].iloc[:59].isna().all()
    assert f["trend30"].iloc[:30].isna().all() and f["range_pctile"].iloc[:390].isna().all()
    assert f["pdh_dist"].iloc[:1380].isna().all(), "no prior day exists during the first trading day"
    num = f.to_numpy(dtype=float)
    assert not np.isinf(num).any(), "infinite values are never emitted"
    s = f.dropna()
    assert ((s["eff30"] >= 0) & (s["eff30"] <= 1)).all() and ((s["range_pctile"] >= 0) & (s["range_pctile"] <= 1)).all()
    assert set(np.unique(f["structure_state_k3"].dropna())) <= {-1.0, 0.0, 1.0}
    for k in ("body_ratio", "close_loc", "upper_wick_ratio", "lower_wick_ratio"):
        assert f[k].between(0, 1).all()


@pytest.mark.parametrize("n", [0, 1, 2, 5, 20, 45])
def test_tiny_inputs_do_not_crash(n):
    f = compute_features(synth(1, 3).slice(0, n))
    assert len(f) == n and tuple(f.columns) == FEATURE_COLUMNS


def test_non_minute_bars_are_refused_explicitly():
    b = synth(1, 3)
    sec = Bars(b.symbol, b.ts, b.o, b.h, b.l, b.c, b.v, bar_seconds=1)
    with pytest.raises(NotImplementedError):
        compute_features(sec)


# ----------------------------------------------------------------------------- causality
@pytest.mark.parametrize("seed", [1, 2])
def test_causal_full_sessions_synthetic(seed):
    assert_causal(compute_features, synth(8, seed), n_checks=10, seed=seed)


def test_causal_rth_only_synthetic():
    assert_causal(compute_features, synth(12, 5, True), n_checks=10, seed=5)


@pytest.mark.parametrize("start", ["2024-03-04", "2024-10-28"])
def test_causal_across_dst_change(start):
    assert_causal(compute_features, synth(8, 4, False, start), n_checks=8, seed=4)


def test_causal_with_data_holes():
    assert_causal(compute_features, with_gaps(synth(8, 6), 6), n_checks=10, seed=6)


def test_causal_at_awkward_cut_points():
    """Cuts placed right after the open, at higher-timeframe boundaries, at the OR end and mid-session."""
    b = synth(6, 7)
    full = compute_features(b)
    et = full["et_minute"].to_numpy()
    cuts = []
    for target in (570, 571, 574, 585, 599, 600, 601, 630, 959, 960, 1019, 1080, 1081, 0):
        hits = np.flatnonzero(et == target)
        cuts += [int(hits[-1]) + 1, int(hits[len(hits) // 2]) + 1]
    for m in sorted(set(cuts)):
        part = compute_features(b.slice(0, m))
        a, w = part.to_numpy(dtype=float), full.iloc[:m].to_numpy(dtype=float)
        bad = ~np.isclose(a, w, rtol=1e-9, atol=1e-9, equal_nan=True)
        assert not bad.any(), f"leak at cut {m}: column {full.columns[np.argwhere(bad)[0][1]]}"


def test_causal_real_file():
    b = real_bars()
    assert_causal(compute_features, b, n_checks=5, seed=0)
    assert_causal(compute_features, b.slice(0, 20000), n_checks=6, seed=1)


# ----------------------------------------------------------------------------- assert_causal itself
def _leaky_centred_mean(b: Bars) -> pd.DataFrame:
    c = pd.Series(b.c.astype(float))
    return pd.DataFrame({"causal_mean": c.rolling(5).mean(), "leaky_centred": c.rolling(5, center=True).mean()})


def _leaky_unconfirmed_pivot(b: Bars) -> pd.DataFrame:
    h = pd.Series(b.h.astype(float))
    is_pivot = h == h.rolling(7, center=True, min_periods=1).max()      # flagged AT the pivot bar: needs 3 future bars
    return pd.DataFrame({"bar_range": (b.h - b.l).astype(np.int64),
                         "leaky_pivot": h.where(is_pivot).ffill()})


def _leaky_full_session_vwap(b: Bars) -> pd.DataFrame:
    from mesone.core.timeutil import trading_day
    td = trading_day(b.ts)
    pv = pd.Series(b.c * b.v).groupby(td).transform("sum")              # whole-day sums, known only at the close
    vv = pd.Series(b.v).groupby(td).transform("sum")
    return pd.DataFrame({"leaky_session_vwap": pv / vv})


def _leaky_int_flag(b: Bars) -> pd.DataFrame:
    nxt = np.r_[b.c[1:], b.c[-1]]
    return pd.DataFrame({"ok": b.v.astype(np.int64), "leaky_next_up": (nxt > b.c).astype(np.int64)})


@pytest.mark.parametrize("fn, column, n_checks", [
    (_leaky_centred_mean, "leaky_centred", 8),
    (_leaky_full_session_vwap, "leaky_session_vwap", 8),
    (_leaky_int_flag, "leaky_next_up", 8),
    # an unconfirmed pivot only leaks when a cut lands within k bars after a local high that is
    # exceeded later -- an INTERMITTENT leak, so it needs more cuts (see the dense test below)
    (_leaky_unconfirmed_pivot, "leaky_pivot", 60),
])
def test_assert_causal_catches_deliberate_leaks(fn, column, n_checks):
    b = synth(3, 9)
    with pytest.raises(AssertionError, match=rf"column '{column}' at index \d+"):
        assert_causal(fn, b, n_checks=n_checks, seed=0)


def test_dense_cuts_for_intermittent_leaks():
    """Pivots, gaps and session levels can only leak near specific bars, so random cuts are
    complemented by MANY cuts on a short series that spans the overnight session, the RTH open,
    the opening range and the RTH close."""
    b = synth(3, 9).slice(1380 + 700, 1380 + 700 + 1500)      # ~05:40 ET on day 2 to ~07:40 ET on day 3
    assert_causal(compute_features, b, n_checks=250, seed=1)
    with pytest.raises(AssertionError, match="leaky_pivot"):
        assert_causal(_leaky_unconfirmed_pivot, b, n_checks=250, seed=1)


def test_assert_causal_reports_first_leaking_index():
    b = synth(2, 9)
    try:
        assert_causal(_leaky_centred_mean, b, n_checks=1, seed=0)       # single cut at len - 1
    except AssertionError as exc:
        m = len(b) - 1
        # centred window of 5 at index m-2 needs bars m-4..m: the first index the prefix cannot know
        assert f"at index {m - 2} " in str(exc) and f"prefix length {m}" in str(exc)
    else:
        raise AssertionError("leak not detected")


def test_assert_causal_accepts_causal_functions_and_checks_shape():
    b = synth(2, 9)
    assert_causal(lambda x: pd.DataFrame({"c": x.c, "m": pd.Series(x.c.astype(float)).rolling(9).mean(),
                                          "nan": np.full(len(x), np.nan)}), b, n_checks=6, seed=3)
    with pytest.raises(AssertionError, match="one row per bar"):
        assert_causal(lambda x: pd.DataFrame({"c": x.c[:-1]}), b)


# ----------------------------------------------------------------------------- reference agreement
def test_matches_loop_reference_on_synthetic_full_sessions():
    b = synth(13, 3)        # 13 days so that rel_volume (>= 5 prior days) and prior-day levels are exercised
    rng = np.random.default_rng(0)
    idxs = np.r_[rng.integers(0, 450, 12), rng.integers(450, len(b), 110), len(b) - 1]
    assert _check_against_reference(b, idxs) > 4000


def test_matches_loop_reference_with_holes_and_rth_only():
    g = with_gaps(synth(8, 6), 6)
    rng = np.random.default_rng(1)
    _check_against_reference(g, rng.integers(0, len(g), 80))
    r = synth(8, 5, True)
    _check_against_reference(r, rng.integers(0, len(r), 80))


def test_matches_loop_reference_on_real_file():
    b = real_bars().slice(0, 15000)
    rng = np.random.default_rng(2)
    _check_against_reference(b, rng.integers(0, len(b), 80))


# ----------------------------------------------------------------------------- sessions / levels
@pytest.mark.parametrize("date", ["2024-01-10", "2024-07-10"])       # winter and summer time
def test_session_clock_features(date):
    b = mk([(20000, 20002, 19998, 20000)] * 480, start=f"{date} 09:00")
    f = compute_features(b)
    assert f["et_minute"].iloc[0] == 540 and f["is_rth"].iloc[0] == 0 and math.isnan(f["mins_to_rth_close"].iloc[0])
    i930, i1559, i1600 = 30, 30 + 389, 30 + 390
    assert f["et_minute"].iloc[i930] == 570 and f["is_rth"].iloc[i930] == 1
    assert f["mins_since_rth_open"].iloc[i930] == 0 and f["mins_to_rth_close"].iloc[i930] == 389
    assert f["mins_to_rth_close"].iloc[i1559] == 0 and f["is_rth"].iloc[i1600] == 0
    assert f["mins_remaining_expected_range"].iloc[i1559] == 0
    assert f["dow"].iloc[0] == 2                                      # both dates are Wednesdays
    want = f["atr14"].iloc[100] * math.sqrt(f["mins_to_rth_close"].iloc[100])
    assert math.isclose(f["mins_remaining_expected_range"].iloc[100], want)


def test_trading_day_weekday_rolls_at_1800_et():
    b = mk([(20000, 20002, 19998, 20000)] * 4, start="2024-01-07 17:58")   # Sunday evening
    b = Bars(b.symbol, b.ts + np.array([0, 0, 0, 0]), b.o, b.h, b.l, b.c, b.v)
    f = compute_features(b)
    assert list(f["dow"]) == [6, 6, 0, 0]          # 18:00 Sunday belongs to Monday's trading day


def test_opening_range_only_available_from_1000_et():
    b, f = synth(6, 2), synth_feats(6, 2)
    et = f["et_minute"].to_numpy()
    assert f["orh_dist"][(et < 600) | (et >= 1080)].isna().all()
    live = f["orh_dist"][(et >= 600) & (et < 1080)]
    assert live.notna().all() and len(live) > 0
    # the level itself is constant from 10:00 on and equals the max high of 09:30-09:59
    i = int(np.flatnonzero(et == 600)[2])
    j0 = i - 30
    assert (f["et_minute"].iloc[j0] == 570) and math.isclose(
        b.c[i] - f["orh_dist"].iloc[i] * f["atr14"].iloc[i], b.h[j0:i].max())


def test_opening_range_requires_enough_bars():
    rows = [(20000, 20003, 19997, 20000)] * 200
    full = mk(rows, start="2024-01-09 09:00")
    assert compute_features(full)["orh_dist"].iloc[70] == pytest.approx((20000 - 20003) / 6.0)
    late = mk(rows, start="2024-01-09 09:50")                          # only 10 OR bars exist
    assert compute_features(late)["orh_dist"].isna().all()


def test_overnight_levels_freeze_at_the_rth_open():
    b, f = synth(4, 8), synth_feats(4, 8)
    et = f["et_minute"].to_numpy()
    start = int(np.flatnonzero(et == 1080)[1])                         # second trading day's 18:00 bar
    open_ = start + int(np.flatnonzero(et[start:] == 570)[0])
    onh = b.c - f["onh_dist"].to_numpy() * f["atr14"].to_numpy()
    assert math.isclose(onh[open_ - 1], b.h[start:open_].max())
    assert np.allclose(onh[open_:open_ + 390], b.h[start:open_].max())  # frozen through RTH
    assert math.isclose(onh[start + 5], b.h[start:start + 6].max())    # running during the night


def test_rth_only_data_has_no_overnight_levels_and_gap_guards_trend():
    f = synth_feats(12, 5, True)
    assert f["onh_dist"].isna().all() and f["onl_dist"].isna().all()
    msr = f["mins_since_rth_open"].to_numpy()
    assert f["trend30"][msr < 30].isna().all(), "a 30-bar window spanning the overnight gap is not a 30-min trend"
    assert f["trend30"][msr >= 30].notna().all()
    assert f["vwap_dev_atr"].iloc[20:].sub(f["rth_vwap_dev_atr"].iloc[20:]).abs().max() < 1e-9


def test_atr_ignores_the_session_gap():
    day1 = mk([(20000, 20002, 19998, 20000)] * 30, start="2024-01-09 15:00")
    day2 = mk([(20400, 20402, 20398, 20400)] * 30, start="2024-01-10 09:30")   # 400-tick overnight jump
    f = compute_features(concat(day1, day2))
    assert f["atr14"].iloc[30] == 4.0 and f["atr14"].max() == 4.0


def test_swing_pivot_is_only_known_k_bars_later():
    rows = [(20000, 20002, 19998, 20000)] * 20
    rows += [(20000, 20030, 19999, 20010)]                              # bar 20: the swing high
    rows += [(20010, 20012, 20000, 20005)] * 15
    f = compute_features(mk(rows))
    for k in (3, 10):
        col = f[f"last_swing_high_k{k}"]
        assert col.iloc[:20 + k].isna().all(), "pivot must not be visible before bar p + k"
        assert col.iloc[20 + k] == 20030 and f[f"bars_since_swing_high_k{k}"].iloc[20 + k] == k


def test_structure_state_from_last_two_confirmed_pivots():
    def zigzag(points):
        rows, p = [], points[0]
        for q in points[1:]:
            step = (q - p) // 5
            for _ in range(5):
                rows.append((p, max(p, p + step) + 1, min(p, p + step) - 1, p + step)); p += step
        return rows
    up = compute_features(mk(zigzag([20000, 20050, 20020, 20080, 20050, 20110, 20080])))
    dn = compute_features(mk(zigzag([20000, 19950, 19980, 19920, 19950, 19890, 19920])))
    mixed = compute_features(mk(zigzag([20000, 20050, 20020, 20080, 19990, 20010])))   # higher high, lower low
    assert up["structure_state_k3"].iloc[-1] == 1 and dn["structure_state_k3"].iloc[-1] == -1
    assert mixed["structure_state_k3"].iloc[-1] == 0
    assert math.isnan(up["structure_state_k3"].iloc[10])               # not enough confirmed pivots yet


def test_fair_value_gap_lifecycle():
    flat = (20000, 20002, 19998, 20000)
    rows = [flat] * 20
    rows += [(20000, 20003, 19999, 20002), (20002, 20020, 20002, 20018), (20018, 20024, 20010, 20020)]  # gap 20003..20010
    rows += [(20020, 20024, 20012, 20020)] * 5                           # stays above the gap
    rows += [(20020, 20021, 20002, 20004)]                               # trades through the bottom: filled
    rows += [(20004, 20006, 20002, 20004)] * 3
    f = compute_features(mk(rows))
    g = 22
    atr = f["atr14"].to_numpy()
    assert f["fvg_bull_size_atr"].iloc[g - 1] == 0 and math.isnan(f["fvg_bull_dist_atr"].iloc[g - 1])
    assert math.isclose(f["fvg_bull_size_atr"].iloc[g] * atr[g], 7)      # 20010 - 20003
    assert math.isclose(f["fvg_bull_dist_atr"].iloc[g + 3] * atr[g + 3], 20020 - 20010)
    assert f["fvg_bull_size_atr"].iloc[g + 6] == 0, "a filled gap is no longer reported"
    assert (f["fvg_bear_size_atr"].iloc[13:g + 5] == 0).all() and f["fvg_bear_size_atr"].iloc[:13].isna().all()


def test_rel_volume_uses_strictly_prior_days():
    b = synth(9, 4)
    f = compute_features(b)
    v2 = b.v.copy()
    last_day_start = len(b) - 1380
    v2[last_day_start:] *= 7                                             # change TODAY's volume only
    f2 = compute_features(Bars(b.symbol, b.ts, b.o, b.h, b.l, b.c, v2))
    a, c = f["rel_volume"].to_numpy(), f2["rel_volume"].to_numpy()
    assert np.allclose(c[last_day_start:], 7 * a[last_day_start:])       # baseline unaffected by today
    assert np.allclose(a[:last_day_start], c[:last_day_start], equal_nan=True)
    assert np.isnan(a[:5 * 1380]).all() and np.isfinite(a[5 * 1380:]).all()   # needs >= 5 prior days


def test_htf_values_only_change_when_a_higher_timeframe_bar_completes():
    b, f = synth(3, 2), synth_feats(3, 2)
    raw = (f["htf15_trend"] * f["atr14"]).to_numpy()                     # back to ticks
    closes_at_boundary = ((b.ts + 60) % 900) == 0
    changed = np.r_[False, ~np.isclose(raw[1:], raw[:-1], equal_nan=True)]
    ok_session = np.r_[False, np.diff(b.ts) == 60]
    assert not (changed & ~closes_at_boundary & ok_session).any()
    assert (changed & closes_at_boundary).sum() > 100


# ----------------------------------------------------------------------------- performance
def test_speed_on_a_real_sized_series():
    b = synth(60, 1)                                                     # 82,800 bars, as large as the real file
    t0 = time.perf_counter()
    f = compute_features(b)
    assert len(f) == len(b)
    assert time.perf_counter() - t0 < 5.0
