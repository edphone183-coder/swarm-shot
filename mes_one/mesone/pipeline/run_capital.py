"""Cycle 021: capital, sizing and risk reality for a $10,000 simulated account (research/PREREGISTRATION_cycle_021.md)."""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from mesone.capital import account as A
from mesone.daily.data import DailyBars, load_qqq, load_spy
from mesone.daily.swing import COST_USD, simulate
from mesone.paper.engine import new_state, step

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_021"
CACHE = ROOT / "data" / "raw" / "yahoo_futures_daily"            # git-ignored; third-party data stays local
BUDGETS = (0.005, 0.01, 0.02, 0.05, 0.10, 0.25)
START = 10_000.0


def futures(sym: str) -> pd.DataFrame:
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / f"{sym.replace('=', '_')}.csv"
    if not p.exists():
        from mesone.paper.fetch import fetch_daily
        fetch_daily(sym, 0.25).to_csv(p, index=False)
    return pd.read_csv(p, dtype={"date": str})


def trade_list(b: DailyBars, market: str) -> list:
    out = []
    for t in simulate(b, "C_calm"):
        d = pd.Timestamp(b.date[t.exited])
        out.append((pd.Timestamp(b.date[t.decided]), A.Trade(market, t.r, d.year, d.year * 100 + d.month), t))
    return out


def scorecard(rows: list, risk: float) -> dict:
    R = np.array([a.r for _, a, _ in rows]); usd = R * risk
    months = pd.Series(usd).groupby([a.month for _, a, _ in rows]).sum()
    years = pd.Series(usd).groupby([a.year for _, a, _ in rows]).sum()
    eq = np.r_[0, usd.cumsum()]; under = np.maximum.accumulate(eq) - eq
    streak = cur = 0
    for x in R:
        cur = cur + 1 if x < 0 else 0; streak = max(streak, cur)
    wins, losses = usd[usd > 0], usd[usd <= 0]
    srt = np.sort(usd)[::-1]
    late = []
    for d, a, t in rows:
        pass
    return {"trades": len(R), "win_pct": round(100 * float((R > 0).mean()), 1),
            "avg_winner": round(float(wins.mean()), 0), "avg_loser": round(float(losses.mean()), 0),
            "realised_rr": round(float(wins.mean() / -losses.mean()), 2), "profit_factor": round(float(wins.sum() / -losses.sum()), 2),
            "expectancy_per_trade": round(float(usd.mean()), 0), "expectancy_r": round(float(R.mean()), 3),
            "net": round(float(usd.sum()), 0), "worst_trade": round(float(usd.min()), 0), "worst_trade_r": round(float(R.min()), 2),
            "worst_losing_streak": streak, "worst_month": round(float(months.min()), 0), "worst_year": round(float(years.min()), 0),
            "profitable_months_pct": round(100 * float((months > 0).mean()), 1), "profitable_years_pct": round(100 * float((years > 0).mean()), 1),
            "net_without_best_1": round(float(usd.sum() - srt[:1].sum()), 0), "net_without_best_5": round(float(usd.sum() - srt[:5].sum()), 0),
            "net_without_best_10": round(float(usd.sum() - srt[:10].sum()), 0),
            "net_without_best_month": round(float(usd.sum() - months.max()), 0),
            "net_without_best_3_months": round(float(usd.sum() - months.nlargest(3).sum()), 0),
            "max_drawdown": round(float(under.max()), 0), "trades_under_water_pct": round(100 * float((under[1:] > 0).mean()), 1),
            "net_at_10_per_trade": round(float(usd.sum() - 3 * len(R)), 0), "net_at_14_per_trade": round(float(usd.sum() - 7 * len(R)), 0)}


def late_entry(b: DailyBars, risk: float) -> dict:
    """Enter one day late: decision shifted by one day (signal must still hold), same rule otherwise."""
    from mesone.daily import swing as S
    f = S.features(b); ok = S.entry_ok(f, "C_calm")
    shifted = np.r_[False, ok[:-1]] & ok
    orig = S.entry_ok
    try:
        S.entry_ok = lambda f_, v: shifted
        tr = S.simulate(b, "C_calm")
    finally:
        S.entry_ok = orig
    R = np.array([t.r for t in tr])
    return {"trades": len(R), "win_pct": round(100 * float((R > 0).mean()), 1), "net": round(float((R * risk).sum()), 0), "expectancy_r": round(float(R.mean()), 3)}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    res: dict = {}
    fut = {"MES": ("ES=F", 5.0), "MNQ": ("NQ=F", 2.0)}
    risk_today, recent = {}, {}
    for m, (sym, usd) in fut.items():
        h = futures(sym)
        res.setdefault("data", {})[m] = {"source": f"Yahoo Finance {sym} daily (third-party, unverified)", "first": h.date.iat[0],
                                         "last": h.date.iat[-1], "rows": len(h),
                                         "sha256": hashlib.sha256((CACHE / f"{sym.replace('=', '_')}.csv").read_bytes()).hexdigest()}
        b = DailyBars(m, h.date.to_numpy("datetime64[D]"), *(h[k].to_numpy(float) for k in "ohlc"), usd, 0.25)
        risk_today[m] = round(float(np.median([t.risk_usd for t in simulate(b, "C_calm")])), 2)
        st = new_state(m, sym, usd, 0.25, h.date.iat[0])
        step(st, h, use_rolls=True)
        net = np.array([t["net_usd"] for t in st["trades"]])
        rr = np.array([t["net_usd"] / t["risk_usd"] for t in st["trades"]])
        e = np.r_[0, net.cumsum()]
        recent[m] = {"from": st["trades"][0]["entry_date"] if st["trades"] else None, "to": h.date.iat[-1], "trades": len(net),
                     "wins": int((net > 0).sum()), "win_pct": round(100 * float((net > 0).mean()), 1) if len(net) else None,
                     "net_usd_1_contract": round(float(net.sum()), 2), "sum_r": round(float(rr.sum()), 2),
                     "max_drawdown_usd": round(float((np.maximum.accumulate(e) - e).max()), 2),
                     "ended_at": pd.Series([t["reason"] for t in st["trades"]]).value_counts().to_dict()}
    res["risk_per_contract_today"] = risk_today
    res["recent_real_futures_check"] = recent
    rows = {"MNQ": trade_list(load_qqq(), "MNQ"), "MES": trade_list(load_spy(), "MES")}
    res["scorecard_all_years"] = {m: scorecard(r, risk_today[m]) for m, r in rows.items()}
    res["scorecard_2015_on"] = {m: scorecard([x for x in r if x[0].year >= 2015], risk_today[m]) for m, r in rows.items()}
    res["late_entry_one_day"] = {m: late_entry(b, risk_today[m]) for m, b in (("MNQ", load_qqq()), ("MES", load_spy()))}
    merged = sorted([x for r in rows.values() for x in r], key=lambda x: x[0])
    res["historical_replay_from_2000"] = {f"{b:.1%}": A.replay([a for _, a, _ in merged], START, b, risk_today) for b in BUDGETS}
    later = [x for x in merged if x[0].year >= 2015]
    res["historical_replay_from_2015"] = {f"{b:.1%}": A.replay([a for _, a, _ in later], START, b, risk_today) for b in BUDGETS}
    yrs15 = {"MNQ": (pd.Timestamp("2024-01-10") - pd.Timestamp("2015-01-01")).days / 365.25,
             "MES": (pd.Timestamp("2019-11-14") - pd.Timestamp("2015-01-01")).days / 365.25}
    per_year = sum(sum(1 for x in later if x[1].market == m) / yrs15[m] for m in yrs15)
    n12 = int(round(per_year))
    pools = {"trades_2015_on": later, "all_years": merged,
             "bad_stretch_2011_02_to_2016_07": [x for x in merged if pd.Timestamp("2011-02-01") <= x[0] <= pd.Timestamp("2016-07-31")]}
    mc = {}
    for scen, pool in list(pools.items()) + [("costs_doubled", later), ("win_rate_minus_5_points", later)]:
        r = np.array([a.r for _, a, _ in pool]); mk = np.array([a.market for _, a, _ in pool])
        extra = COST_USD if scen == "costs_doubled" else 0.0
        if scen == "win_rate_minus_5_points":
            rng = np.random.default_rng(7); wins = np.flatnonzero(r > 0)
            k = int(round(0.05 * len(r))); r = r.copy(); r[rng.choice(wins, k, replace=False)] = -1.0
        mc[scen] = {"real_trades_behind_it": len(pool),
                    **{f"{b:.1%}": A.monte_carlo(r, mk, risk_today, b, n12, n_paths=1_000_000, extra_cost=extra) for b in BUDGETS}}
        print(f"MC {scen} done {time.time() - t0:.0f}s", flush=True)
    res["monte_carlo_12_months"] = {"trades_per_12_months": n12, "paths_per_cell": 1_000_000, **mc}
    demonstrated = {m: res["scorecard_2015_on"][m]["net"] / (yrs15[m] if m in yrs15 else 1) for m in ("MNQ", "MES")}
    res["capital_for_30k_month"] = {
        "hypothetical_monthly_returns": {f"{p}%": round(30_000 / (p / 100)) for p in (1, 2, 3, 5, 10, 15, 20, 30)},
        "demonstrated_2015_on_per_contract_per_year_today_dollars": {m: round(v) for m, v in demonstrated.items()},
        "contracts_needed_for_360k_per_year": {m: round(360_000 / v) for m, v in demonstrated.items()},
        "worst_drawdown_2015_on_per_contract": {m: res["scorecard_2015_on"][m]["max_drawdown"] for m in ("MNQ", "MES")}}
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if k != "monte_carlo_12_months"}, indent=1, default=str))
    print(json.dumps(res["monte_carlo_12_months"]["trades_2015_on"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
