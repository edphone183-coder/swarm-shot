"""Trade-level and day-level performance metrics.

Conventions
-----------
* A WIN is ``net_pnl_cents > 0`` AFTER costs. Breakevens (exactly 0) are neither wins nor losses
  and stay in the win-rate denominator.
* A trade's P&L belongs to the trading day (18:00 ET roll, see ``core.timeutil``) on which it
  was CLOSED (``exit_ts``). Grouping by weekday / ET hour uses the ENTRY time.
* Sharpe / Sortino / VaR are computed on DAILY P&L over the supplied list of trading days,
  zero-trade days included. They are never annualised from per-trade results.
* Undefined values are ``None`` (JSON ``null``), never 0 and never NaN. Every block carries ``n``.
* Money is reported in integer cents where exactness matters and in dollars (``*_usd``) for reading.
"""
from __future__ import annotations

import math
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd

from mesone.core.timeutil import iso_week, to_local, trading_day
from mesone.core.types import Trade

from .stats import probabilistic_sharpe, wilson_interval

OFFICIAL_TRADE_COUNT = 120_000
PRELIMINARY_TEXT = "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE"
ANNUALISATION = ("daily ratio x sqrt(252): assumes 252 trading days per year and serially "
                 "uncorrelated, identically distributed daily P&L")
MIN_DAYS_FOR_TAIL_RISK = 60
_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

__all__ = ["compute_metrics", "daily_pnl", "concentration_diagnostics", "incremental_concentration",
           "official_120k_winrate", "OFFICIAL_TRADE_COUNT", "PRELIMINARY_TEXT"]


# --------------------------------------------------------------------------- helpers
def _usd(cents: float | int | None) -> float | None:
    if cents is None:
        return None
    c = float(cents)
    return round(c / 100.0, 4) if math.isfinite(c) else None


def _f(x: Any) -> float | None:
    """Finite float or None."""
    if x is None:
        return None
    v = float(x)
    return v if math.isfinite(v) else None


def _clean(obj: Any) -> Any:
    """Recursively convert numpy scalars/arrays to plain Python and NaN/inf to None."""
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [_clean(v) for v in obj.tolist()]
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        v = float(obj)
        return v if math.isfinite(v) else None
    return obj


def _ordered(trades: Sequence[Trade]) -> list[Trade]:
    return sorted(trades, key=lambda t: (t.exit_ts, t.entry_ts))


def _days_arg(trading_days: Iterable[int] | None) -> np.ndarray | None:
    if trading_days is None:
        return None
    d = np.asarray(list(trading_days), dtype=np.int64)
    if d.size != np.unique(d).size:
        raise ValueError("trading_days contains duplicates")
    return np.sort(d)


def _exit_days(trades: Sequence[Trade]) -> np.ndarray:
    return trading_day(np.array([t.exit_ts for t in trades], dtype=np.int64)) if trades else np.zeros(0, np.int64)


# --------------------------------------------------------------------------- daily P&L
def daily_pnl(trades: Sequence[Trade], trading_days: Iterable[int] | None = None) -> pd.Series:
    """Net P&L in integer cents per trading day (index = YYYYMMDD int of the EXIT's trading day).

    With ``trading_days`` the result is re-indexed to that full list (zero-trade days = 0);
    a trade closing on a day outside the list raises ``ValueError`` (trades are never dropped).
    """
    days = _exit_days(trades)
    net = np.array([t.net_pnl_cents for t in trades], dtype=np.int64)
    s = pd.Series(net, index=days, dtype=np.int64).groupby(level=0).sum() if len(trades) else pd.Series(dtype=np.int64)
    s = s.sort_index()
    td = _days_arg(trading_days)
    if td is not None:
        missing = sorted(set(s.index.tolist()) - set(td.tolist()))
        if missing:
            raise ValueError(f"trades closed on trading days missing from trading_days: {missing[:5]}")
        s = s.reindex(td, fill_value=0).astype(np.int64)
    s.index.name = "trading_day"
    s.name = "net_pnl_cents"
    return s


def official_120k_winrate(wins: int, completed: int) -> dict[str, Any]:
    """The project's OFFICIAL win rate: ``wins / 120000`` -- always that denominator.

    Until 120,000 trades are completed the result is flagged preliminary and carries the banner
    text; the observed rate ``wins / completed`` is reported next to it for reference only.
    """
    if isinstance(wins, bool) or isinstance(completed, bool):
        raise ValueError("wins/completed must be integers")
    wins, completed = int(wins), int(completed)
    if wins < 0 or completed < 0 or wins > completed:
        raise ValueError(f"need 0 <= wins <= completed, got wins={wins}, completed={completed}")
    prelim = completed < OFFICIAL_TRADE_COUNT
    lo, hi = wilson_interval(wins, completed) if completed else (None, None)
    out: dict[str, Any] = {
        "official_winrate": wins / OFFICIAL_TRADE_COUNT,
        "denominator": OFFICIAL_TRADE_COUNT,
        "wins": wins,
        "completed": completed,
        "remaining_trades": max(0, OFFICIAL_TRADE_COUNT - completed),
        "observed_winrate": (wins / completed) if completed else None,
        "observed_wilson95": [lo, hi] if completed else None,
        "preliminary": prelim,
        "banner": PRELIMINARY_TEXT if prelim else None,
        "note": None,
    }
    if completed > OFFICIAL_TRADE_COUNT:
        out["note"] = ("more than 120000 trades supplied: the official figure should count wins among the "
                       "FIRST 120000 completed trades only; this value divides all wins by 120000")
    return out


# --------------------------------------------------------------------------- concentration
def _weekly(trades: Sequence[Trade]) -> pd.Series:
    if not trades:
        return pd.Series(dtype=np.int64)
    wk = iso_week(np.array([t.exit_ts for t in trades], dtype=np.int64))
    net = np.array([t.net_pnl_cents for t in trades], dtype=np.int64)
    return pd.Series(net, index=wk).groupby(level=0).sum().sort_index()


def concentration_diagnostics(trades: Sequence[Trade], trading_days: Iterable[int] | None = None) -> dict[str, Any]:
    """How much of the result depends on a handful of days or one week.

    A profit that disappears when the best few days are removed is fragile evidence.
    All ``net_excl_*`` values are total net minus the best k days (or the best ISO week).
    """
    traded = daily_pnl(trades)
    full = daily_pnl(trades, trading_days) if trading_days is not None else None
    weekly = _weekly(trades)
    n_days = int(len(traded))
    total = int(traded.sum()) if n_days else 0
    desc = np.sort(traded.to_numpy())[::-1] if n_days else np.zeros(0, np.int64)

    def excl(k: int) -> int | None:
        return int(total - desc[:k].sum()) if n_days >= k else None

    pos = desc[desc > 0].astype(np.float64)
    herf = float(np.sum((pos / pos.sum()) ** 2)) if pos.size else None
    out = {
        "n": n_days,
        "n_days_with_trades": n_days,
        "n_trading_days": int(len(full)) if full is not None else None,
        "n_weeks": int(len(weekly)),
        "net_cents": total,
        "net_usd": _usd(total),
        "net_excl_best_1_day_usd": _usd(excl(1)),
        "net_excl_best_3_days_usd": _usd(excl(3)),
        "net_excl_best_5_days_usd": _usd(excl(5)),
        "net_excl_best_3_days_cents": excl(3),
        "net_excl_best_week_usd": _usd(int(total - weekly.max())) if len(weekly) >= 1 else None,
        "best_day_usd": _usd(int(desc[0])) if n_days else None,
        "worst_day_usd": _usd(int(desc[-1])) if n_days else None,
        "median_day_with_trades_usd": _usd(float(np.median(desc))) if n_days else None,
        "median_day_all_days_usd": _usd(float(np.median(full.to_numpy()))) if full is not None and len(full) else None,
        "pct_profitable_days_with_trades": (100.0 * float(np.mean(desc > 0))) if n_days else None,
        "pct_profitable_days_all_days": (100.0 * float(np.mean(full.to_numpy() > 0)))
        if full is not None and len(full) else None,
        "pct_profitable_weeks": (100.0 * float(np.mean(weekly.to_numpy() > 0))) if len(weekly) else None,
        "top3_days_share_of_net": (float(desc[:3].sum()) / total) if n_days >= 3 and total > 0 else None,
        "herfindahl_positive_days": herf,
        "effective_number_of_positive_days": (1.0 / herf) if herf else None,
        "note": "shares are null when total net is not positive or there are fewer days than the exclusion needs",
    }
    return _clean(out)


def incremental_concentration(candidate_trades: Sequence[Trade], champion_trades: Sequence[Trade]) -> dict[str, Any]:
    """Is the candidate's improvement over the champion broad, or three lucky days?

    Daily incremental P&L = candidate day net - champion day net (union of days, missing = 0).
    Reports the total improvement and the improvement after removing the 3 best incremental days.
    """
    c = daily_pnl(candidate_trades)
    h = daily_pnl(champion_trades)
    days = sorted(set(c.index.tolist()) | set(h.index.tolist()))
    diff = (c.reindex(days, fill_value=0) - h.reindex(days, fill_value=0)).astype(np.int64)
    total = int(diff.sum()) if len(diff) else 0
    top = diff.sort_values(ascending=False).head(3)
    excl = int(total - top.sum()) if len(diff) >= 3 else None
    return _clean({
        "n": len(days),
        "incremental_net_cents": total,
        "incremental_net_usd": _usd(total),
        "incremental_net_excl_best3_days_cents": excl,
        "incremental_net_excl_best3_days_usd": _usd(excl),
        "best3_incremental_days": [{"trading_day": int(d), "cents": int(v)} for d, v in top.items()],
        "positive_after_exclusion": (excl > 0) if excl is not None else None,
        "note": None if excl is not None else "fewer than 3 days: exclusion undefined",
    })


# --------------------------------------------------------------------------- building blocks
def _group(keys: Sequence[Any], net: np.ndarray, r: np.ndarray, order: Sequence[Any] | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    karr = np.array([str(k) for k in keys], dtype=object)
    names = [str(k) for k in order] if order is not None else sorted(set(karr.tolist()))
    for name in names:
        m = karr == name
        n = int(m.sum())
        if n == 0:
            continue
        g = net[m]
        wins = int((g > 0).sum())
        lo, hi = wilson_interval(wins, n)
        gp, gl = int(g[g > 0].sum()), int(g[g < 0].sum())
        out[name] = {
            "n": n, "wins": wins, "losses": int((g < 0).sum()), "win_rate": wins / n,
            "wilson95_lo": lo, "wilson95_hi": hi, "net_usd": _usd(int(g.sum())),
            "expectancy_usd": _usd(float(g.mean())), "mean_r": float(r[m].mean()),
            "profit_factor": (gp / -gl) if gl < 0 else None,
        }
    return out


def _dist(x: np.ndarray) -> dict[str, Any]:
    if x.size == 0:
        return {"n": 0, "mean": None, "median": None, "p25": None, "p75": None, "max": None}
    return {"n": int(x.size), "mean": float(x.mean()), "median": float(np.median(x)),
            "p25": float(np.percentile(x, 25)), "p75": float(np.percentile(x, 75)), "max": float(x.max())}


def _max_dd(path: np.ndarray) -> tuple[int, float | None]:
    """Max peak-to-valley decline of an equity path: (cents, percent of the peak it fell from)."""
    if path.size == 0:
        return 0, None
    peak = np.maximum.accumulate(path)
    dd = peak - path
    with np.errstate(divide="ignore", invalid="ignore"):
        pct = np.where(peak > 0, dd / peak, np.nan)
    mp = float(np.nanmax(pct)) * 100.0 if np.any(np.isfinite(pct)) else None
    return int(dd.max()), mp


def _streaks(net: np.ndarray) -> tuple[int, int]:
    best_w = best_l = cur_w = cur_l = 0
    for v in net.tolist():
        cur_w = cur_w + 1 if v > 0 else 0
        cur_l = cur_l + 1 if v < 0 else 0
        best_w, best_l = max(best_w, cur_w), max(best_l, cur_l)
    return best_w, best_l


def _marked_path(ts: Sequence[Trade], start: int) -> tuple[np.ndarray, int, int]:
    """Equity path including unrealised P&L at each bar close while in a position."""
    parts: list[np.ndarray] = [np.array([start], dtype=np.int64)]
    eq = int(start)
    n_marks = incomplete = 0
    for t in ts:
        marks = np.asarray(t.marks_cents, dtype=np.int64)
        if marks.size != t.bars_held:
            incomplete += 1
        if marks.size:
            parts.append(eq + marks)
            n_marks += int(marks.size)
        eq += int(t.net_pnl_cents)
        parts.append(np.array([eq], dtype=np.int64))
    return np.concatenate(parts), n_marks, incomplete


def _daily_block(daily: pd.Series, days_source: str, n_days_with_trades: int) -> dict[str, Any]:
    x = daily.to_numpy().astype(np.float64)
    n = int(x.size)
    blk: dict[str, Any] = {
        "n": n, "n_days": n, "n_days_with_trades": n_days_with_trades, "trading_days_source": days_source,
        "basis": "daily net P&L in dollars at the traded size (ratio is identical for returns on fixed capital)",
        "mean_usd": None, "std_usd": None, "sharpe_daily": None, "sharpe_annualised": None,
        "sortino_daily": None, "sortino_annualised": None, "annualisation": ANNUALISATION,
        "skew": None, "kurtosis": None, "psr_vs_zero": None,
        "var95_usd": None, "es95_usd": None, "var_es_reason": None,
    }
    if n >= 1:
        blk["mean_usd"] = _usd(float(x.mean()))
    if n >= 2:
        sd = float(x.std(ddof=1))
        blk["std_usd"] = _usd(sd)
        if sd > 0:
            sr = float(x.mean()) / sd
            blk["sharpe_daily"] = sr
            blk["sharpe_annualised"] = sr * math.sqrt(252.0)
            m2 = float(np.mean((x - x.mean()) ** 2))
            if n >= 4 and m2 > 0:
                skew = float(np.mean((x - x.mean()) ** 3)) / m2 ** 1.5
                kurt = float(np.mean((x - x.mean()) ** 4)) / m2 ** 2
                blk["skew"], blk["kurtosis"] = skew, kurt
                try:
                    blk["psr_vs_zero"] = probabilistic_sharpe(sr, n, skew, kurt, 0.0)
                except ValueError:
                    blk["psr_vs_zero"] = None
        dn = math.sqrt(float(np.mean(np.minimum(x, 0.0) ** 2)))     # downside deviation vs 0, all days in the divisor
        if dn > 0:
            blk["sortino_daily"] = float(x.mean()) / dn
            blk["sortino_annualised"] = blk["sortino_daily"] * math.sqrt(252.0)
    if n >= MIN_DAYS_FOR_TAIL_RISK:
        q = float(np.quantile(x, 0.05))
        blk["var95_usd"] = _usd(-q)
        blk["es95_usd"] = _usd(-float(x[x <= q].mean()))
        blk["var_es_reason"] = "historical (empirical 5% quantile of daily P&L); positive number = loss"
    else:
        blk["var_es_reason"] = f"not computed: {n} trading days < {MIN_DAYS_FOR_TAIL_RISK} required"
    return blk


def _dd_duration(daily: pd.Series, start: int) -> dict[str, Any]:
    if len(daily) == 0:
        return {"n": 0, "max_trading_days": None, "current_trading_days": None,
                "basis": "end-of-day closed equity over the trading-day list"}
    eq = start + np.cumsum(daily.to_numpy().astype(np.int64))
    peak = np.maximum(np.maximum.accumulate(eq), start)
    under = eq < peak
    longest = cur = 0
    for u in under.tolist():
        cur = cur + 1 if u else 0
        longest = max(longest, cur)
    return {"n": int(len(daily)), "max_trading_days": int(longest), "current_trading_days": int(cur),
            "recovered_by_end": bool(cur == 0),
            "basis": "consecutive trading days with end-of-day closed equity below its prior peak"}


# --------------------------------------------------------------------------- main entry
def compute_metrics(trades: Sequence[Trade], start_equity_cents: int, label: str, category: str,
                    trading_days: Iterable[int] | None = None) -> dict[str, Any]:
    """Full analytics for a list of completed trades. Returns a JSON-serialisable dict.

    ``trading_days``: every trading day (YYYYMMDD int) of the evaluated period INCLUDING days
    without trades. Without it, only days with trades are known and the daily ratios are
    computed on those days alone (flagged in ``daily.trading_days_source``) -- that overstates
    activity-adjusted performance, so pass the real list whenever it exists.
    """
    if not isinstance(label, str) or not label:
        raise ValueError("label must be a non-empty string")
    if not isinstance(category, str) or not category:
        raise ValueError("category must be a non-empty string")
    if isinstance(start_equity_cents, bool) or not isinstance(start_equity_cents, (int, np.integer)):
        raise ValueError("start_equity_cents must be an integer number of cents")
    start = int(start_equity_cents)
    ts = _ordered(trades)
    n = len(ts)
    for t in ts:
        if t.plan.net_risk_cents <= 0 or t.plan.qty < 1:
            raise ValueError("trade with non-positive planned risk or quantity")

    net = np.array([t.net_pnl_cents for t in ts], dtype=np.int64)
    gross = np.array([t.gross_pnl_cents for t in ts], dtype=np.int64)
    cost = np.array([t.cost_cents for t in ts], dtype=np.int64)
    r = np.array([t.net_pnl_cents / t.plan.net_risk_cents for t in ts], dtype=np.float64)
    planned_rr = np.array([t.plan.planned_rr for t in ts], dtype=np.float64)
    wins_m, loss_m = net > 0, net < 0
    wins, losses = int(wins_m.sum()), int(loss_m.sum())
    lo, hi = wilson_interval(wins, n) if n else (None, None)
    prelim = n < OFFICIAL_TRADE_COUNT

    td = _days_arg(trading_days)
    traded_daily = daily_pnl(ts)
    if td is not None:
        daily = daily_pnl(ts, td)
        days_source = "argument (zero-trade days included)"
    else:
        daily = traded_daily
        days_source = "derived from trades: zero-trade days UNKNOWN and excluded (daily ratios overstated)"

    keys = [(t.entry_ts, t.exit_ts, t.signal.side, t.signal.strategy, t.plan.entry_ticks, t.signal.decision_idx)
            for t in ts]
    unique_trades = len(set(keys))

    gp, gl = int(net[wins_m].sum()), int(net[loss_m].sum())
    w, l = net[wins_m].astype(np.float64), net[loss_m].astype(np.float64)
    avg_w = float(w.mean()) if w.size else None
    avg_l = float(l.mean()) if l.size else None
    payoff = (avg_w / abs(avg_l)) if (avg_w is not None and avg_l is not None and avg_l != 0) else None

    # exits
    reasons = [t.exit_reason for t in ts]
    by_reason = _group(reasons, net, r)
    for v in by_reason.values():
        v["share"] = v["n"] / n
    planned_reward = np.array([t.plan.net_reward_cents for t in ts], dtype=np.float64)
    target_hits = int(sum(1 for x in reasons if x == "target"))

    # excursions in R (per-contract ticks relative to planned risk ticks)
    risk_ticks = np.array([t.plan.risk_ticks for t in ts], dtype=np.float64)
    mfe_r = np.array([t.mfe_ticks for t in ts], dtype=np.float64) / risk_ticks if n else np.zeros(0)
    mae_r = np.array([t.mae_ticks for t in ts], dtype=np.float64) / risk_ticks if n else np.zeros(0)

    amb = np.array([bool(t.ambiguous_same_bar) for t in ts], dtype=bool)

    # drawdowns
    closed_path = np.concatenate([[start], start + np.cumsum(net)]).astype(np.int64)
    cdd, cdd_pct = _max_dd(closed_path)
    mpath, n_marks, incomplete = _marked_path(ts, start)
    mdd, mdd_pct = _max_dd(mpath)
    lw, ll = _streaks(net)

    entry_ts = np.array([t.entry_ts for t in ts], dtype=np.int64)
    if n:
        loc = to_local(entry_ts)
        weekdays = [_WEEKDAYS[d] for d in loc.weekday]
        hours = [f"{h:02d}" for h in loc.hour]
    else:
        weekdays, hours = [], []
    bars_held = np.array([t.bars_held for t in ts], dtype=np.float64)

    out: dict[str, Any] = {
        "label": label,
        "category": category,
        "preliminary": prelim,
        "preliminary_text": PRELIMINARY_TEXT if prelim else None,
        "unique_trading_days": int(len(daily)) if td is not None else int(len(traded_daily)),
        "trading_days_with_trades": int(len(traded_daily)),
        "unique_trades": unique_trades,
        "duplicate_trades": n - unique_trades,
        "official_120k": official_120k_winrate(wins, n),
        "start_equity_cents": start,
        "end_equity_cents": int(start + net.sum()) if n else start,
        "counts": {"n": n, "completed": n, "wins": wins, "losses": losses, "breakevens": n - wins - losses},
        "win_rate": {"n": n, "value": (wins / n) if n else None, "wilson95_lo": lo, "wilson95_hi": hi,
                     "definition": "net P&L after costs > 0; breakevens remain in the denominator"},
        "pnl": {
            "n": n,
            "net_cents": int(net.sum()) if n else 0,
            "net_usd": _usd(int(net.sum())) if n else 0.0,
            "gross_profit_usd": _usd(gp), "gross_loss_usd": _usd(gl),
            "gross_profit_cents": gp, "gross_loss_cents": gl,
            "before_costs_usd": _usd(int(gross.sum())) if n else 0.0,
            "total_costs_usd": _usd(int(cost.sum())) if n else 0.0,
            "total_costs_cents": int(cost.sum()) if n else 0,
            "profit_factor": (gp / -gl) if gl < 0 else None,
            "definition": "gross profit / gross loss = sums of winning / losing trades' NET P&L (after costs)",
        },
        "expectancy": {
            "n": n,
            "usd_per_trade": _usd(float(net.mean())) if n else None,
            "cents_per_trade": float(net.mean()) if n else None,
            "r_per_trade": float(r.mean()) if n else None,
            "n_wins": wins, "n_losses": losses,
            "avg_win_usd": _usd(avg_w), "median_win_usd": _usd(float(np.median(w))) if w.size else None,
            "avg_loss_usd": _usd(avg_l), "median_loss_usd": _usd(float(np.median(l))) if l.size else None,
        },
        "reward_risk": {
            "n": n,
            "planned_rr_mean": float(planned_rr.mean()) if n else None,
            "planned_rr_min": float(planned_rr.min()) if n else None,
            "realised_payoff_ratio": payoff,
            "mean_realised_r": float(r.mean()) if n else None,
            "median_realised_r": float(np.median(r)) if n else None,
            "breakeven_win_rate_at_realised_payoff": (1.0 / (1.0 + payoff)) if payoff is not None else None,
            "definition": "planned RR = mean plan.planned_rr; realised payoff = avg win / |avg loss| (net)",
        },
        "exits": {
            "n": n,
            "by_reason": by_reason,
            "target_hit_rate": (target_hits / n) if n else None,
            "pct_planned_target_captured_all": (100.0 * float(net.sum()) / float(planned_reward.sum()))
            if n and planned_reward.sum() > 0 else None,
            "pct_planned_target_captured_winners": (100.0 * float(np.mean(net[wins_m] / planned_reward[wins_m])))
            if wins else None,
            "definition": "captured = net P&L / planned net reward (all trades: ratio of sums; winners: mean ratio)",
        },
        "excursions": {
            "n": n,
            "unit": "R = planned risk in ticks",
            "mfe_r": _dist(mfe_r), "mae_r": _dist(mae_r),
            "mfe_r_losers": _dist(mfe_r[loss_m]) if n else _dist(np.zeros(0)),
            "mae_r_winners": _dist(mae_r[wins_m]) if n else _dist(np.zeros(0)),
        },
        "ambiguity": {
            "n": n,
            "ambiguous_same_bar_count": int(amb.sum()),
            "share": (float(amb.mean())) if n else None,
            "net_usd_on_ambiguous": _usd(int(net[amb].sum())) if n else 0.0,
            "net_usd_excluding_ambiguous": _usd(int(net[~amb].sum())) if n else 0.0,
        },
        "drawdown": {
            "n": n,
            "closed": {"n": n, "max_cents": cdd, "max_usd": _usd(cdd), "max_pct": cdd_pct,
                       "basis": "equity after each closed trade; percent of the peak it fell from"},
            "marked": {"n": int(mpath.size), "max_cents": mdd, "max_usd": _usd(mdd), "max_pct": mdd_pct,
                       "n_marks": n_marks, "trades_with_incomplete_marks": incomplete,
                       "basis": "closed equity plus unrealised net P&L at each bar close while in a position"},
            "duration": _dd_duration(daily, start),
        },
        "streaks": {"n": n, "longest_win": lw if n else None, "longest_loss": ll if n else None},
        "holding": {"n": n, "avg_bars_held": float(bars_held.mean()) if n else None,
                    "median_bars_held": float(np.median(bars_held)) if n else None},
        "by_direction": _group(["long" if t.signal.side == 1 else "short" for t in ts], net, r),
        "by_strategy": _group([t.signal.strategy for t in ts], net, r),
        "by_weekday": _group(weekdays, net, r, order=_WEEKDAYS),
        "by_et_hour": _group(hours, net, r),
        "by_exit_reason": by_reason,
        "daily": _daily_block(daily, days_source, int(len(traded_daily))),
        "concentration": concentration_diagnostics(ts, td),
        "notes": [],
    }
    if incomplete:
        out["notes"].append(f"{incomplete} trade(s) have marks_cents shorter than bars_held: marked drawdown is understated")
    if n - unique_trades:
        out["notes"].append(f"{n - unique_trades} duplicate trade(s) detected (same entry/exit/side/strategy)")
    if td is None:
        out["notes"].append("trading_days not supplied: zero-trade days are unknown; daily Sharpe/Sortino are overstated")
    return _clean(out)
