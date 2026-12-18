"""Causal feature computation for 1-minute futures bars.

Binding conventions
-------------------
* Row ``i`` describes the market at the CLOSE of bar ``i`` and depends on bars ``0..i`` only.
  ``tests/test_features.py`` proves this by prefix invariance (``assert_causal``) on synthetic
  and (when present) real bars.
* Distances are in ticks or in ATR units (``atr14`` of the same row). Signed distances are
  always ``(close - level) / atr14``: positive = the close is ABOVE the level.
* NaN means "not available yet" (warm-up, level not formed, outside the session a quantity is
  defined for). Nothing is forward-filled across information that does not exist.
* Rolling windows are counted in BARS. Short-horizon path statistics (``trend30``, ``eff30``,
  ``rv30``, ``linreg_slope30``) are NaN whenever the window spans a data/session gap of more
  than ``max_gap_slack_seconds`` -- a "30-minute trend" measured across the daily maintenance
  break or a weekend is not a 30-minute trend.
* No order-flow quantities are produced: delta / CVD / bid-ask cannot be recovered from OHLCV
  candles and are deliberately absent.

All defaults in ``FeatureParams`` are conventional textbook values chosen a priori. None was
tuned against the local data file.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from mesone.core.instruments import get_instrument
from mesone.core.timeutil import et_minute_of_day, to_local, trading_day
from mesone.core.types import Bars

RTH_OPEN_MIN = 9 * 60 + 30      # 09:30 ET
RTH_CLOSE_MIN = 16 * 60         # 16:00 ET
DAY_START_MIN = 18 * 60         # 18:00 ET (start of the CME trading day)


@dataclass(frozen=True)
class FeatureParams:
    """Feature definitions (a-priori defaults, not fitted)."""
    atr_fast: int = 14
    atr_slow: int = 60
    rv_window: int = 30
    range_pctile_window: int = 390
    trend_window: int = 30
    ema_fast: int = 20
    ema_slow: int = 60
    htf_trend_bars: int = 4          # htf*_trend = change over this many COMPLETED higher-timeframe bars
    htf_eff_bars: int = 8            # htf15_eff = Kaufman ER over this many completed 15-min bars
    relvol_days: int = 10
    relvol_min_days: int = 5         # fewer prior days with that minute -> NaN
    or_minutes: int = 30
    or_min_bars: int = 25            # an opening range built from fewer bars is not exposed
    swing_ks: tuple[int, ...] = (3, 10)
    fvg_lookback: int = 60
    max_gap_slack_seconds: int = 300


#: Columns holding absolute prices (ticks). They are non-stationary: fine for strategies and the
#: journal, but a model should use the ``*_dist*`` twins instead.
PRICE_LEVEL_COLUMNS: tuple[str, ...] = tuple(
    f"last_swing_{hl}_k{k}" for k in FeatureParams().swing_ks for hl in ("high", "low"))


# --------------------------------------------------------------------------- helpers
def _shift(x: np.ndarray, d: int, fill: float = np.nan) -> np.ndarray:
    """out[i] = x[i - d] (d >= 0); the first d entries are ``fill``."""
    n = len(x)
    out = np.full(n, fill, dtype=np.float64)
    if d < n:
        out[d:] = x[:n - d]
    return out


def _shift_bool(x: np.ndarray, d: int) -> np.ndarray:
    n = len(x)
    out = np.zeros(n, dtype=bool)
    if d < n:
        out[d:] = x[:n - d]
    return out


def _group_start(key: np.ndarray) -> np.ndarray:
    """Index of the first row of the contiguous run of equal ``key`` that row i belongs to."""
    n = len(key)
    new = np.ones(n, dtype=bool)
    new[1:] = key[1:] != key[:-1]
    return np.maximum.accumulate(np.where(new, np.arange(n), 0))


def _group_cumsum(x: np.ndarray, gstart: np.ndarray) -> np.ndarray:
    """Cumulative sum restarting at each group start (exact for integer input)."""
    cs = np.cumsum(x)
    base = np.where(gstart > 0, cs[np.maximum(gstart - 1, 0)], 0)
    return cs - base


def _ffill(x: np.ndarray) -> np.ndarray:
    return pd.Series(x).ffill().to_numpy()


def _safe_div(num: np.ndarray, den: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        out = num / den
    out[~np.isfinite(out)] = np.nan
    return out


def _htf(ts: np.ndarray, c: np.ndarray, bar_seconds: int, tf: int) -> tuple[np.ndarray, np.ndarray]:
    """Closes of higher-timeframe buckets and, per base bar, the newest COMPLETED bucket.

    A bucket ``[T, T + tf)`` is complete at base bar ``i`` iff bar ``i`` closes at or after
    ``T + tf``. Hence the bucket of bar ``i`` itself counts only when ``(ts[i] + bar_seconds)``
    lands exactly on the bucket boundary; otherwise the newest completed bucket is the previous
    one that holds data. Returns ``(bucket_close, last_completed_bucket_index)`` (-1 = none).
    """
    n = len(ts)
    bucket = ts // tf
    new = np.ones(n, dtype=bool)
    new[1:] = bucket[1:] != bucket[:-1]
    kidx = np.cumsum(new) - 1
    starts = np.flatnonzero(new)
    last_idx = np.r_[starts[1:] - 1, n - 1]
    hclose = c[last_idx]
    complete = ((ts + bar_seconds) % tf) == 0
    return hclose, np.where(complete, kidx, kidx - 1)


def _swings(h: np.ndarray, l: np.ndarray, k: int) -> dict[str, np.ndarray]:
    """Fractal pivots with k bars each side. A pivot at bar p is exposed from bar p + k on.

    Swing high at p: h[p] > max(h[p-k..p-1]) and h[p] >= max(h[p+1..p+k]) (on a plateau the
    earliest bar is the pivot). Swing low is the exact mirror.
    """
    n = len(h)
    idx = np.arange(n, dtype=np.float64)
    out: dict[str, np.ndarray] = {}
    for name, x, sign in (("high", h, 1.0), ("low", l, -1.0)):
        s = pd.Series(sign * x)                       # work with maxima for both sides
        right_max = s.rolling(k).max().to_numpy()     # bars i-k+1 .. i
        left_max = s.shift(1).rolling(k).max().shift(k).to_numpy()   # bars i-2k .. i-k-1
        cand = _shift(sign * x, k)                    # the candidate pivot bar i-k
        with np.errstate(invalid="ignore"):
            conf = (cand > left_max) & (cand >= right_max)
        price = np.where(conf, sign * cand, np.nan)
        ev = np.flatnonzero(conf)                     # bars at which a pivot becomes KNOWN
        out[f"last_{name}"] = _ffill(price)
        prev = np.full(n, np.nan)                     # the confirmed pivot before the newest one
        if len(ev):
            marker = np.full(n, np.nan)
            marker[ev] = np.arange(len(ev), dtype=np.float64)
            which = _ffill(marker)                    # ordinal of the newest confirmed pivot
            ok = np.isfinite(which) & (which >= 1)
            prev[ok] = price[ev][which[ok].astype(np.int64) - 1]
        out[f"prev_{name}"] = prev
        pivot_idx = _ffill(np.where(conf, idx - k, np.nan))
        out[f"bars_since_{name}"] = idx - pivot_idx
    return out


def _fvg(h: np.ndarray, l: np.ndarray, lookback: int) -> dict[str, np.ndarray]:
    """Most recent UNFILLED 3-candle fair value gap created within ``lookback`` bars.

    Bullish gap created at bar g when l[g] > h[g-2]; zone = [h[g-2], l[g]]. It is unfilled at
    bar i while every low after g stays above the zone bottom. Bearish is the mirror
    (h[g] < l[g-2]; zone = [h[g], l[g-2]]; unfilled while every later high stays below the top).
    Returns zone size (ticks, 0 when none) and the zone edge nearest to price (NaN when none).
    """
    n = len(h)
    res: dict[str, np.ndarray] = {}
    for name, hi, lo in (("bull", h, l), ("bear", -l, -h)):   # mirrored prices turn bear into bull
        new = np.zeros(n, dtype=bool)
        if n > 2:
            new[2:] = lo[2:] > hi[:-2]
        top = lo.astype(np.float64)                 # near edge (zone top) of a bullish gap
        bot = _shift(hi.astype(np.float64), 2)      # far edge (zone bottom)
        size = np.zeros(n)
        edge = np.full(n, np.nan)
        found = np.zeros(n, dtype=bool)
        runmin = np.full(n, np.inf)                 # min low over bars i-d+1 .. i
        lof = lo.astype(np.float64)
        for d in range(0, lookback + 1):
            if d > 0:
                runmin = np.minimum(runmin, _shift(lof, d - 1, np.inf))
            g_bot = _shift(bot, d)
            with np.errstate(invalid="ignore"):
                ok = _shift_bool(new, d) & ~found & (runmin > g_bot)
            if ok.any():
                g_top = _shift(top, d)
                size[ok] = g_top[ok] - g_bot[ok]
                edge[ok] = g_top[ok]
                found |= ok
        size[:2] = np.nan
        res[f"{name}_size"] = size
        res[f"{name}_edge"] = edge if name == "bull" else -edge
    return res


# --------------------------------------------------------------------------- main entry
def compute_features(bars: Bars, params: FeatureParams | None = None) -> pd.DataFrame:
    """One row per bar (RangeIndex aligned with ``bars``), numeric columns, NaN in warm-up.

    Strictly causal: row ``i`` uses bars ``0..i`` only. See the module docstring for conventions
    and ``docs`` in each section below for exact definitions.
    """
    p = params or FeatureParams()
    if bars.bar_seconds != 60:
        raise NotImplementedError(
            f"compute_features is defined for 1-minute bars only (got bar_seconds={bars.bar_seconds}); "
            "window lengths and session logic are expressed in minutes")
    n = len(bars)
    bs = bars.bar_seconds
    ts = bars.ts
    o = bars.o.astype(np.float64)
    h = bars.h.astype(np.float64)
    l = bars.l.astype(np.float64)
    c = bars.c.astype(np.float64)
    v = bars.v.astype(np.float64)
    f: dict[str, np.ndarray] = {}
    idx = np.arange(n)

    def span_ok(w: int) -> np.ndarray:
        ok = np.zeros(n, dtype=bool)
        if n > w:
            ok[w:] = (ts[w:] - ts[:-w]) <= w * bs + p.max_gap_slack_seconds
        return ok

    # ---- volatility ---------------------------------------------------------------
    # True range; the previous close is used only when the previous bar is adjacent in time,
    # so the maintenance break / weekend gap does not inflate ATR.
    pc = _shift(c, 1)
    adjacent = np.zeros(n, dtype=bool)
    if n > 1:
        adjacent[1:] = np.diff(ts) <= bs + p.max_gap_slack_seconds
    tr = h - l
    with np.errstate(invalid="ignore"):
        tr_gap = np.maximum(tr, np.maximum(np.abs(h - pc), np.abs(l - pc)))
    tr = np.where(adjacent, tr_gap, tr)
    atr14 = pd.Series(tr).rolling(p.atr_fast).mean().to_numpy()
    atr60 = pd.Series(tr).rolling(p.atr_slow).mean().to_numpy()
    atr = np.where(atr14 > 0, atr14, np.nan)        # normaliser (NaN when unusable)
    f["atr14"] = atr14
    f["atr60"] = atr60

    dc = c - pc
    w = p.trend_window
    f["rv30"] = np.where(span_ok(p.rv_window),
                         pd.Series(dc).rolling(p.rv_window).std(ddof=1).to_numpy(), np.nan)
    rng = h - l
    rank = pd.Series(rng).rolling(p.range_pctile_window + 1).rank(method="max").to_numpy()
    f["range_pctile"] = (rank - 1.0) / p.range_pctile_window   # share of the PRIOR window <= this range

    # ---- trend --------------------------------------------------------------------
    ok_w = span_ok(w)
    net = c - _shift(c, w)
    path = pd.Series(np.abs(dc)).rolling(w).sum().to_numpy()
    f["trend30"] = np.where(ok_w, _safe_div(net, atr), np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        eff = np.where(path > 0, np.abs(net) / path, 0.0)
    f["eff30"] = np.where(ok_w & np.isfinite(net) & np.isfinite(path), eff, np.nan)
    cs = pd.Series(c)
    ema_f = cs.ewm(span=p.ema_fast, adjust=False, min_periods=p.ema_fast).mean().to_numpy()
    ema_s = cs.ewm(span=p.ema_slow, adjust=False, min_periods=p.ema_slow).mean().to_numpy()
    f["ema_fast_slow"] = _safe_div(ema_f - ema_s, atr)
    f["ema20_dist_atr"] = _safe_div(c - ema_f, atr)
    slope = np.full(n, np.nan)
    if n >= w:
        x = np.arange(w, dtype=np.float64)
        wts = (x - x.mean()) / np.sum((x - x.mean()) ** 2)
        slope[w - 1:] = np.lib.stride_tricks.sliding_window_view(c, w) @ wts
    ok_w1 = span_ok(w - 1)
    f["linreg_slope30"] = np.where(ok_w1, _safe_div(slope, atr), np.nan)   # ATR per bar

    # ---- higher timeframes (completed bars only) -----------------------------------
    for label, tf in (("htf5", 300), ("htf15", 900), ("htf60", 3600)):
        hclose, lk = _htf(ts, c, bs, tf) if n else (np.zeros(0), np.zeros(0, dtype=np.int64))
        back = lk - p.htf_trend_bars
        okb = back >= 0
        chg = np.full(n, np.nan)
        chg[okb] = hclose[lk[okb]] - hclose[back[okb]]
        f[f"{label}_trend"] = _safe_div(chg, atr)
        if label == "htf15":
            m = p.htf_eff_bars
            cum = np.r_[0.0, np.cumsum(np.abs(np.diff(hclose)))] if n else np.zeros(0)
            b2 = lk - m
            ok2 = b2 >= 0
            e = np.full(n, np.nan)
            num = np.abs(hclose[lk[ok2]] - hclose[b2[ok2]])
            den = cum[lk[ok2]] - cum[b2[ok2]]
            with np.errstate(divide="ignore", invalid="ignore"):
                e[ok2] = np.where(den > 0, num / den, 0.0)
            f["htf15_eff"] = e

    # ---- session clock ------------------------------------------------------------
    et_min = et_minute_of_day(ts) if n else np.zeros(0, dtype=np.int64)
    td = trading_day(ts) if n else np.zeros(0, dtype=np.int64)
    is_rth = (et_min >= RTH_OPEN_MIN) & (et_min < RTH_CLOSE_MIN)
    gstart = _group_start(td) if n else np.zeros(0, dtype=np.int64)
    new_day = np.ones(n, dtype=bool)
    if n > 1:
        new_day[1:] = td[1:] != td[:-1]
    day_idx = np.cumsum(new_day) - 1
    n_days = int(day_idx[-1]) + 1 if n else 0

    # ---- volume -------------------------------------------------------------------
    tp3v = (bars.h + bars.l + bars.c) * bars.v          # exact int64: 3 * typical price * volume
    cum_v = _group_cumsum(bars.v, gstart) if n else np.zeros(0)
    cum_pv = _group_cumsum(tp3v, gstart) if n else np.zeros(0)
    vwap = _safe_div(cum_pv.astype(np.float64), 3.0 * cum_v.astype(np.float64))
    f["vwap_dev_atr"] = _safe_div(c - vwap, atr)
    rv_v = np.where(is_rth, bars.v, 0)
    rv_pv = np.where(is_rth, tp3v, 0)
    rcum_v = _group_cumsum(rv_v, gstart) if n else np.zeros(0)
    rcum_pv = _group_cumsum(rv_pv, gstart) if n else np.zeros(0)
    rth_vwap = np.where(is_rth, _safe_div(rcum_pv.astype(np.float64), 3.0 * rcum_v.astype(np.float64)), np.nan)
    f["rth_vwap_dev_atr"] = _safe_div(c - rth_vwap, atr)

    # relative volume: same ET minute over the strictly PRIOR trading days
    relv = np.full(n, np.nan)
    if n:
        sums = np.zeros((n_days, 1440))
        cnts = np.zeros((n_days, 1440))
        np.add.at(sums, (day_idx, et_min), v)
        np.add.at(cnts, (day_idx, et_min), 1.0)
        with np.errstate(divide="ignore", invalid="ignore"):
            per_day = np.where(cnts > 0, sums / cnts, np.nan)
        prior = (pd.DataFrame(per_day).shift(1)
                 .rolling(p.relvol_days, min_periods=p.relvol_min_days).mean().to_numpy())
        base = prior[day_idx, et_min]
        relv = _safe_div(v, np.where(base > 0, base, np.nan))
    f["rel_volume"] = relv

    # ---- session / time -----------------------------------------------------------
    f["et_minute"] = et_min.astype(np.int64)
    f["mins_since_rth_open"] = np.where(is_rth, et_min - RTH_OPEN_MIN, np.nan).astype(np.float64)
    f["is_rth"] = is_rth.astype(np.int64)
    dow = ((to_local(ts) + pd.Timedelta(hours=6)).dayofweek.to_numpy().astype(np.int64)
           if n else np.zeros(0, dtype=np.int64))
    f["dow"] = dow                                         # weekday of the TRADING day, Mon=0
    # minutes left in RTH once this bar has completed (the decision time)
    mins_to_close = np.where(is_rth, RTH_CLOSE_MIN - (et_min + 1), np.nan).astype(np.float64)
    f["mins_to_rth_close"] = mins_to_close

    # ---- structure ----------------------------------------------------------------
    pdh = np.full(n, np.nan); pdl = np.full(n, np.nan); pdc = np.full(n, np.nan)
    if is_rth.any():
        g = (pd.DataFrame({"d": day_idx[is_rth], "h": h[is_rth], "l": l[is_rth], "c": c[is_rth]})
             .groupby("d").agg(h=("h", "max"), l=("l", "min"), c=("c", "last")))
        rdays = g.index.to_numpy()
        pos = np.searchsorted(rdays, day_idx, side="left") - 1     # newest RTH session strictly before today
        okp = pos >= 0
        pdh[okp] = g["h"].to_numpy()[pos[okp]]
        pdl[okp] = g["l"].to_numpy()[pos[okp]]
        pdc[okp] = g["c"].to_numpy()[pos[okp]]
    f["pdh_dist"] = _safe_div(c - pdh, atr)
    f["pdl_dist"] = _safe_div(c - pdl, atr)
    f["pdc_dist"] = _safe_div(c - pdc, atr)

    overnight = (et_min >= DAY_START_MIN) | (et_min < RTH_OPEN_MIN)
    if n:
        grp = pd.Series(day_idx)
        onh = pd.Series(np.where(overnight, h, -np.inf)).groupby(grp.to_numpy()).cummax().to_numpy()
        onl = pd.Series(np.where(overnight, l, np.inf)).groupby(grp.to_numpy()).cummin().to_numpy()
        onh = np.where(np.isfinite(onh), onh, np.nan)
        onl = np.where(np.isfinite(onl), onl, np.nan)
    else:
        onh = np.zeros(0); onl = np.zeros(0)
    f["onh_dist"] = _safe_div(c - onh, atr)
    f["onl_dist"] = _safe_div(c - onl, atr)

    orh = np.full(n, np.nan); orl = np.full(n, np.nan)
    or_end = RTH_OPEN_MIN + p.or_minutes
    in_or = (et_min >= RTH_OPEN_MIN) & (et_min < or_end)
    if in_or.any():
        d_h = np.full(n_days, -np.inf); d_l = np.full(n_days, np.inf); d_n = np.zeros(n_days)
        np.maximum.at(d_h, day_idx[in_or], h[in_or])
        np.minimum.at(d_l, day_idx[in_or], l[in_or])
        np.add.at(d_n, day_idx[in_or], 1.0)
        good = d_n >= p.or_min_bars
        d_h = np.where(good, d_h, np.nan); d_l = np.where(good, d_l, np.nan)
        avail = (et_min >= or_end) & (et_min < DAY_START_MIN)     # only from 10:00 ET, same trading day
        orh = np.where(avail, d_h[day_idx], np.nan)
        orl = np.where(avail, d_l[day_idx], np.nan)
    f["orh_dist"] = _safe_div(c - orh, atr)
    f["orl_dist"] = _safe_div(c - orl, atr)

    try:
        ticks_per_point = int(round(1.0 / float(get_instrument(bars.symbol).tick_size)))
    except KeyError as exc:
        raise KeyError(f"round-number features need a known instrument: {exc}") from None
    for pts in (25, 100):
        step = pts * ticks_per_point
        f[f"round{pts}_dist"] = _safe_div(c - np.rint(c / step) * step, atr)

    # ---- swing pivots (confirmed only) ----------------------------------------------
    for k in p.swing_ks:
        sw = _swings(h, l, k)
        f[f"last_swing_high_k{k}"] = sw["last_high"]
        f[f"last_swing_low_k{k}"] = sw["last_low"]
        f[f"bars_since_swing_high_k{k}"] = sw["bars_since_high"]
        f[f"bars_since_swing_low_k{k}"] = sw["bars_since_low"]
        f[f"swing_high_dist_k{k}"] = _safe_div(c - sw["last_high"], atr)
        f[f"swing_low_dist_k{k}"] = _safe_div(c - sw["last_low"], atr)
        known = (np.isfinite(sw["last_high"]) & np.isfinite(sw["prev_high"])
                 & np.isfinite(sw["last_low"]) & np.isfinite(sw["prev_low"]))
        with np.errstate(invalid="ignore"):
            up = (sw["last_high"] > sw["prev_high"]) & (sw["last_low"] > sw["prev_low"])
            dn = (sw["last_high"] < sw["prev_high"]) & (sw["last_low"] < sw["prev_low"])
        f[f"structure_state_k{k}"] = np.where(known, np.where(up, 1.0, np.where(dn, -1.0, 0.0)), np.nan)

    # ---- fair value gaps ------------------------------------------------------------
    fv = _fvg(h, l, p.fvg_lookback)
    f["fvg_bull_size_atr"] = _safe_div(fv["bull_size"], atr)
    f["fvg_bull_dist_atr"] = _safe_div(c - fv["bull_edge"], atr)
    f["fvg_bear_size_atr"] = _safe_div(fv["bear_size"], atr)
    f["fvg_bear_dist_atr"] = _safe_div(c - fv["bear_edge"], atr)

    # ---- candle shape of the bar that just completed ---------------------------------
    pos_rng = rng > 0
    safe_rng = np.where(pos_rng, rng, 1.0)
    f["body_ratio"] = np.where(pos_rng, np.abs(c - o) / safe_rng, 0.0)
    f["close_loc"] = np.where(pos_rng, (c - l) / safe_rng, 0.5)
    f["upper_wick_ratio"] = np.where(pos_rng, (h - np.maximum(o, c)) / safe_rng, 0.0)
    f["lower_wick_ratio"] = np.where(pos_rng, (np.minimum(o, c) - l) / safe_rng, 0.0)

    # ---- achievability ---------------------------------------------------------------
    f["mins_remaining_expected_range"] = atr14 * np.sqrt(mins_to_close)

    return pd.DataFrame(f, index=pd.RangeIndex(n))


FEATURE_COLUMNS: tuple[str, ...] = tuple(
    compute_features(Bars("MES", *(np.zeros(0, dtype=np.int64),) * 6)).columns)
