"""Rule lab for cycle 040 (research/PREREGISTRATION_cycle_040.md): the main rule and its one-change variants on
daily bars, in two fill models.

- "futures": exactly the paper engine (decide at the close, fill at the next open, gap through the stop fills at the
  open, $7 a round trip, roll weeks skipped). For the base parameters it must give the paper engine's trades
  (tests/test_rule_lab.py).
- "cash": decide and fill at the same close (old index opens are copies of the previous close); a day whose low
  touches the stop exits at the stop minus 10% of the planned stop distance; cost 0.03% of the price a round trip.

Signals use bars up to the decision day only. One position at a time, long only, one unit.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from mesone.daily.pullback import rsi
from mesone.paper.engine import next_weekday, roll_week

FUT_COST_USD, CASH_COST_FRAC, CASH_STOP_SLIP = 7.0, 0.0003, 0.10


@dataclass(frozen=True)
class Params:
    entry: str = "rsi<10"          # rsi<10 | rsi<5 | rsi<15 | cum<35
    exit: str = "sma5"             # sma5 | rsi>70 | prev_high | sma5_or_10d
    stop_k: float = 1.5
    trend: int | None = 200        # 200 | 100 | 50 | None
    filt: str = "none"             # none | vol2x | crash10


BASE = Params()
OPTIONS = {
    "entry": {"E1": replace(BASE, entry="rsi<5"), "E2": replace(BASE, entry="rsi<15"), "E3": replace(BASE, entry="cum<35")},
    "exit": {"X1": replace(BASE, exit="rsi>70"), "X2": replace(BASE, exit="prev_high"), "X3": replace(BASE, exit="sma5_or_10d")},
    "stop": {"S1": replace(BASE, stop_k=1.0), "S2": replace(BASE, stop_k=2.0), "S3": replace(BASE, stop_k=3.0)},
    "trend": {"T1": replace(BASE, trend=100), "T2": replace(BASE, trend=50), "T3": replace(BASE, trend=None)},
    "filter": {"F1": replace(BASE, filt="vol2x"), "F2": replace(BASE, filt="crash10")},
}
GROUP_FIELD = {"entry": "entry", "exit": "exit", "stop": "stop_k", "trend": "trend", "filter": "filt"}


def signals(h: pd.DataFrame, p: Params) -> pd.DataFrame:
    c, hi, lo = h.c.astype(float).reset_index(drop=True), h.h.astype(float).reset_index(drop=True), h.l.astype(float).reset_index(drop=True)
    r2 = rsi(c)
    ur = (hi - lo).rolling(20, min_periods=20).median()
    th = {"rsi<10": r2 < 10, "rsi<5": r2 < 5, "rsi<15": r2 < 15, "cum<35": (r2 + r2.shift(1)) < 35}[p.entry]
    trend_ok = pd.Series(True, index=c.index) if p.trend is None else c > c.rolling(p.trend, min_periods=p.trend // 2).mean()
    if p.filt == "vol2x":
        vr = (ur / c) / (ur / c).rolling(250, min_periods=100).median()
        ok_f = ~(vr > 2.0)
    elif p.filt == "crash10":
        ok_f = ~(c / c.shift(5) - 1 < -0.10)
    else:
        ok_f = pd.Series(True, index=c.index)
    sma5 = c.rolling(5, min_periods=5).mean()
    ex = {"sma5": c > sma5, "sma5_or_10d": c > sma5, "rsi>70": r2 > 70, "prev_high": c > hi.shift(1)}[p.exit]
    return pd.DataFrame({"entry": (trend_ok & th & ur.notna() & ok_f).to_numpy(), "exit": ex.fillna(False).to_numpy(), "ur": ur.to_numpy()})


def simulate(h: pd.DataFrame, p: Params, mode: str, usd: float = 1.0, tick: float = 0.01, start: str = "0000",
             end: str = "9999", use_rolls: bool = True) -> list[dict]:
    """Trades whose decision day is in [start, end]. `h` columns date,o,h,l,c (complete daily bars, sorted)."""
    h = h.reset_index(drop=True)
    s = signals(h, p)
    d, o, hi, lo, c = h.date.to_numpy(), *(h[k].to_numpy(float) for k in "ohlc")
    ent, exs, ur = s.entry.to_numpy(), s.exit.to_numpy(), s.ur.to_numpy()
    fut = mode == "futures"
    rolls = fut and use_rolls
    out, pos, pending = [], None, None
    for j in range(len(h)):
        entered = False
        if pending is not None:                                       # futures only: fill at this open
            fill = o[j]
            stop = round(math.floor((fill - p.stop_k * pending["ur"]) / tick) * tick, 10)
            pos = {"decided": pending["decided"], "entry_date": d[j], "entry": fill, "stop": stop, "j0": j}
            pending, entered = None, True
        if pos is not None and not (not fut and pos["j0"] == j):
            x = None
            if fut and not entered and o[j] <= pos["stop"]:
                x = (o[j], "stop_gap")
            elif lo[j] <= pos["stop"]:
                x = (pos["stop"] if fut else pos["stop"] - CASH_STOP_SLIP * (pos["entry"] - pos["stop"]), "stop")
            elif exs[j] or (p.exit == "sma5_or_10d" and j - pos["j0"] >= 10):
                x = (c[j], "exit")
            elif rolls and roll_week(next_weekday(d[j])):
                x = (c[j], "roll_exit")
            if x is not None:
                if fut:
                    risk = (pos["entry"] - pos["stop"]) * usd + FUT_COST_USD; net = (x[0] - pos["entry"]) * usd - FUT_COST_USD
                else:
                    cost = CASH_COST_FRAC * pos["entry"]
                    risk = pos["entry"] - pos["stop"] + cost; net = x[0] - pos["entry"] - cost
                out.append({"decided": pos["decided"], "entry_date": pos["entry_date"], "exit_date": d[j], "reason": x[1],
                            "net": round(net, 6), "risk": round(risk, 6), "r": net / risk})
                pos = None
        if pos is None and pending is None and ent[j] and start <= d[j] <= end:
            if rolls and (roll_week(d[j]) or roll_week(next_weekday(d[j]))):
                continue
            if fut:
                pending = {"decided": d[j], "ur": ur[j]}
            else:
                fill = c[j]
                pos = {"decided": d[j], "entry_date": d[j], "entry": fill, "stop": fill - p.stop_k * ur[j], "j0": j}
    return out


def tom(h: pd.DataFrame, stop_k: float, mode: str, usd: float = 1.0, tick: float = 0.01, start: str = "0000", end: str = "9999") -> list[dict]:
    """Turn of the month (cycle 039 rule): decide at the close of the 3rd-to-last trading day; futures fill at the next
    open, cash at that close; stop stop_k x the 20-day median range; sell at the close of the 3rd trading day."""
    h = h.reset_index(drop=True).copy()
    h["month"] = h.date.str[:7]
    h["k_first"] = h.groupby("month").cumcount() + 1
    h["k_last"] = h.groupby("month").date.transform("count") - h.k_first + 1
    h.loc[h.month == h.month.iat[-1], "k_last"] = np.nan
    ur = (h.h - h.l).rolling(20, min_periods=20).median().to_numpy()
    o, lo, c = (h[k].to_numpy(float) for k in "olc")
    months, kf = h.month.to_numpy(), h.k_first.to_numpy()
    fut, out = mode == "futures", []
    for i in np.flatnonzero(h.k_last.to_numpy() == 3):
        if not np.isfinite(ur[i]) or not (start <= h.date.iat[i] <= end):
            continue
        nxt = np.flatnonzero((months > months[i]) & (kf == 3))
        if not len(nxt) or i + 1 >= len(h):
            continue
        xe = int(nxt[0]); e = i + 1 if fut else i
        fill = o[e] if fut else c[i]
        stop = round(math.floor((fill - stop_k * ur[i]) / tick) * tick, 10) if fut else fill - stop_k * ur[i]
        px = why = None
        for j in range(e if fut else i + 1, xe + 1):
            if fut and j > e and o[j] <= stop:
                px, why = o[j], "stop_gap"; break
            if lo[j] <= stop:
                px, why = (stop if fut else stop - CASH_STOP_SLIP * (fill - stop)), "stop"; break
        if px is None:
            j, px, why = xe, c[xe], "month_exit"
        if fut:
            risk, net = (fill - stop) * usd + FUT_COST_USD, (px - fill) * usd - FUT_COST_USD
        else:
            cost = CASH_COST_FRAC * fill; risk, net = fill - stop + cost, px - fill - cost
        out.append({"decided": h.date.iat[i], "exit_date": h.date.iat[j], "reason": why, "net": round(net, 6), "risk": round(risk, 6), "r": net / risk})
    return out


def stats_r(trades: list[dict]) -> dict:
    r = np.array([t["r"] for t in trades], float)
    if len(r) < 2:
        return {"trades": int(len(r)), "sum_r": round(float(r.sum()), 2) if len(r) else 0.0, "mean_r": None, "t": None, "win_pct": None, "max_dd_r": None}
    eq = np.r_[0, np.cumsum(r)]
    return {"trades": int(len(r)), "win_pct": round(100 * float((r > 0).mean()), 1), "mean_r": round(float(r.mean()), 4),
            "sum_r": round(float(r.sum()), 2), "t": round(float(r.mean() / r.std(ddof=1) * np.sqrt(len(r))), 3),
            "max_dd_r": round(float((np.maximum.accumulate(eq) - eq).max()), 2)}
