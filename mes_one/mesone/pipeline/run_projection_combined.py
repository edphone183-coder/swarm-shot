"""Combined-book money simulation: the main rule (RSI(2) pullback), the turn-of-month shadow (3x stop), and both.

    python -I -c "import sys; sys.path.insert(0, '<mes_one>'); from mesone.pipeline.run_projection_combined import main; raise SystemExit(main())"

RESAMPLED REAL TRADES - NOT NEW MARKET EVIDENCE. Descriptive only; decides nothing.

- Trades: rule_lab.simulate (main rule, BASE) and rule_lab.tom (3.0x stop), futures fill model, four index micros, 2000-2026.
- Dollars at today's size: R x today's risk per contract, where today's risk is the median planned risk of the trades
  decided in the last two years, per market and engine (as in cycles 034/035).
- Sizing (cycle 035, unchanged): contracts = min(floor(f x balance / risk), floor((balance - 0.5 x start) / (2 x risk))),
  f = 2%; zero contracts = skipped. Wiped out = balance below $100 (then the path stops trading).
- Block bootstrap by calendar month: each simulated month is one real month of 2004-01..2026-11 drawn with replacement,
  carrying every trade of the book that EXITED in that month, in exit-date order, so the two engines' joint timing and
  overlap inside a month are kept. A trade is sized from the balance at its entry: the balance at the start of the
  simulated month plus the trades of the same month that exited before its entry day (a trade entered in the previous
  calendar month - every turn-of-month trade - is sized from the balance at the start of the month).
- Positions in different markets (and of the two engines) may be open at the same time; each is sized on its own;
  open risk on other positions is not subtracted. Balance and drawdown are on closed trades only.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "projection_combined"
MARKETS = {"MES": ("ES=F", 5.0, 0.25), "MNQ": ("NQ=F", 2.0, 0.25), "MYM": ("YM=F", 0.5, 1.0), "M2K": ("RTY=F", 5.0, 0.10)}
MKT_ORDER = tuple(MARKETS)
SEED, N_PATHS = 2041, 2_000
FRAC, GAP_MULT, FLOOR_SHARE, OUT_LINE = 0.02, 2.0, 0.5, 100.0      # cycle 035
STARTS = (10_000.0, 25_000.0, 50_000.0, 100_000.0)
HORIZONS = {"1_year": 12, "5_years": 60, "10_years": 120}            # months
POOL_FIRST, POOL_LAST = "2004-01", "2026-11"                        # 2026-12 is still running
RISK_TODAY_FROM = "2024-12-19"                                      # last two years before 2026-12-19
BOOKS = {"main_rule": ("rsi2",), "turn_of_month": ("tom3x",), "both": ("rsi2", "tom3x")}


def contracts(balance, start, risk, frac=FRAC):
    """Cycle 035 sizing: 2% budget and the half-start floor guard (a loss of 2x planned risk cannot cross the floor)."""
    balance = np.asarray(balance, float); risk = np.asarray(risk, float)
    n = np.minimum(np.floor(frac * balance / risk), np.floor(np.maximum(balance - FLOOR_SHARE * start, 0.0) / (GAP_MULT * risk)))
    return np.maximum(n, 0.0)


def load_trades() -> pd.DataFrame:
    from mesone.pipeline import rule_lab
    from mesone.pipeline.run_rsi2_markets_news import history
    rows = []
    for m, (sym, usd, tick) in MARKETS.items():
        h, _ = history(sym, tick)
        h = h.reset_index(drop=True)
        nxt = dict(zip(h.date.iloc[:-1], h.date.iloc[1:]))          # futures fill at the next session's open
        for t in rule_lab.simulate(h, rule_lab.BASE, "futures", usd, tick, start="2000-01-01"):
            rows.append({**t, "engine": "rsi2", "market": m})
        for t in rule_lab.tom(h, 3.0, "futures", usd, tick, start="2000-01-01"):
            rows.append({**t, "entry_date": nxt[t["decided"]], "engine": "tom3x", "market": m})
    df = pd.DataFrame(rows)[["engine", "market", "decided", "entry_date", "exit_date", "reason", "net", "risk", "r"]]
    risk_today = df[df.decided >= RISK_TODAY_FROM].groupby(["engine", "market"]).risk.median()
    df["risk_today"] = [risk_today[(e, m)] for e, m in zip(df.engine, df.market)]
    df["usd_today"] = df.r * df.risk_today
    df["exit_month"] = df.exit_date.str[:7]
    return df.sort_values(["exit_date", "entry_date", "engine", "market"]).reset_index(drop=True)


def pool_months() -> list[str]:
    return [str(p) for p in pd.period_range(POOL_FIRST, POOL_LAST, freq="M")]


def month_arrays(df: pd.DataFrame, months: list[str]) -> dict:
    """Padded per-month arrays for one book: $ per contract, risk per contract, market, and which earlier exits
    precede each trade's entry (dep[m, k, j] = trade j of month m exited before trade k entered)."""
    g = {m: d for m, d in df.groupby("exit_month")}
    k_max = max(1, max((len(d) for d in g.values()), default=1))
    nm = len(months)
    usd = np.zeros((nm, k_max)); risk = np.full((nm, k_max), np.inf); mkt = np.full((nm, k_max), -1, np.int64)
    dep = np.zeros((nm, k_max, k_max), bool)
    for i, mo in enumerate(months):
        d = g.get(mo)
        if d is None:
            continue
        n = len(d)
        usd[i, :n] = d.usd_today.to_numpy(); risk[i, :n] = d.risk_today.to_numpy()
        mkt[i, :n] = [MKT_ORDER.index(x) for x in d.market]
        ex, en = d.exit_date.to_numpy(), d.entry_date.to_numpy()
        dep[i, :n, :n] = (ex[None, :] < en[:, None]) & np.tri(n, k=-1, dtype=bool)
    return {"usd": usd, "risk": risk, "mkt": mkt, "dep": dep, "k_max": k_max}


def simulate(arr: dict, idx: np.ndarray, start: float) -> dict:
    """idx: (paths x months) indices into the pool months. Snapshots at each horizon."""
    paths, n_months = idx.shape
    bal = np.full(paths, start); peak = bal.copy(); max_dd = np.zeros(paths)
    out = np.zeros(paths, bool); taken = np.zeros(paths, np.int64); by_mkt = np.zeros(len(MKT_ORDER), np.int64)
    snaps, want = {}, {v: k for k, v in HORIZONS.items()}
    usd, risk, mkt, dep, K = arr["usd"], arr["risk"], arr["mkt"], arr["dep"], arr["k_max"]
    for t in range(n_months):
        mi = idx[:, t]
        base = bal.copy(); gains = np.zeros((paths, K))
        for k in range(K):
            rk = risk[mi, k]
            if not np.isfinite(rk).any():
                break
            entry_bal = base + (dep[mi, k, :] * gains).sum(axis=1)
            n = contracts(entry_bal, start, rk)
            n[out] = 0.0
            g = n * usd[mi, k]
            gains[:, k] = g; bal = bal + g
            on = n > 0
            taken += on
            np.add.at(by_mkt, mkt[mi[on], k], 1)
            np.maximum(peak, bal, out=peak)
            np.maximum(max_dd, 1.0 - bal / peak, out=max_dd)
            out |= bal < OUT_LINE
        if t + 1 in want:
            yrs = (t + 1) / 12
            snaps[want[t + 1]] = {
                "pct_wiped_out": round(100 * float(out.mean()), 2),
                "pct_below_start": round(100 * float((bal < start).mean()), 1),
                "pct_ever_traded": round(100 * float((taken > 0).mean()), 1),
                "end_p5": round(float(np.percentile(bal, 5)), 0), "end_p50": round(float(np.percentile(bal, 50)), 0),
                "end_p95": round(float(np.percentile(bal, 95)), 0),
                "median_profit_per_year": round(float((np.median(bal) - start) / yrs), 0),
                "median_worst_drop_pct_of_peak": round(100 * float(np.median(max_dd)), 1),
                "p95_worst_drop_pct_of_peak": round(100 * float(np.percentile(max_dd, 95)), 1),
                "median_trades_taken_per_year": round(float(np.median(taken)) / yrs, 1),
                "trades_taken_by_market_all_paths": {m: int(c) for m, c in zip(MKT_ORDER, by_mkt)},
            }
    return snaps


def max_concurrent(d: pd.DataFrame) -> int:
    ev = sorted([(e, 0) for e in d.entry_date] + [(x, 1) for x in d.exit_date])   # same day: entry (open) before exit (close)
    cur = best = 0
    for _, kind in ev:
        cur += 1 if kind == 0 else -1
        best = max(best, cur)
    return best


def book_facts(d: pd.DataFrame, years: float) -> dict:
    return {"real_trades_in_pool": int(len(d)), "trades_per_year": round(len(d) / years, 1),
            "trades_per_year_by_market": {m: round(int((d.market == m).sum()) / years, 1) for m in MKT_ORDER},
            "mean_r": round(float(d.r.mean()), 4), "win_pct": round(100 * float((d.r > 0).mean()), 1),
            "usd_per_year_one_contract_each_today": round(float(d.usd_today.sum()) / years, 0),
            "max_open_positions_at_once": max_concurrent(d),
            "worst_r": round(float(d.r.min()), 3)}


def fmt_usd(x: float) -> str:
    return ("−$" if x < 0 else "$") + f"{abs(x):,.0f}"


def report(res: dict) -> str:
    rt = res["risk_today_per_contract"]
    L = ["RESAMPLED REAL TRADES — NOT NEW MARKET EVIDENCE", "",
         "# Combined book: main rule + turn-of-month, 1 / 5 / 10 years", "",
         "Script `mesone/pipeline/run_projection_combined.py`, raw numbers `results.json`, log `run.log`. Descriptive only:",
         "it changes no rule, no paper setting and no risk limit.", "",
         "## Read this first", "",
         "- **The turn-of-month engine is a paper shadow, not the main rule.** It was confirmed in cycle 040 and runs in",
         "  paper as a shadow only; the main rule is still the RSI(2) pullback.",
         "- **The 2000–2026 futures years were used to choose and confirm both engines** (the turn-of-month stop was picked",
         "  on 1962–1987 cash data, but its confirmation and the main rule's whole history use these same futures years).",
         "  Resampling them again is not a fresh test: expect less in the future than shown here.",
         "- **Concurrent positions across markets are allowed**: each engine holds at most one position per market, both",
         "  engines can be in the same market at once, and each position is sized on its own from the balance at its entry",
         "  (open risk on other positions is not subtracted). Balance and drops are on closed trades only.",
         f"- Sizing is cycle 035's, unchanged: contracts = min(floor(2% × balance / risk), floor((balance − 0.5 × start) /",
         "  (2 × risk))); zero contracts = the trade is skipped. Wiped out = balance below $100.",
         f"- Method: {res['paths']:,} paths, seed {res['seed']}, block bootstrap by calendar month over {res['pool_months']} real months",
         f"  ({res['pool'][0]} to {res['pool'][1]}); every trade that exited in a drawn month comes with it, in exit-date",
         "  order. The same month sequence is used for every book and start. M2K data starts in 2017, so most drawn months",
         "  hold only MES, MNQ and MYM trades.", "",
         "## Today's risk per contract (median planned risk, trades decided in the last two years)", "",
         "| Engine | MES | MNQ | MYM | M2K | Smallest balance that can take one contract at 2% |", "|---|---:|---:|---:|---:|---:|"]
    for e in ("rsi2", "tom3x"):
        v = rt[e]
        L.append(f"| {'main rule (RSI(2))' if e == 'rsi2' else 'turn-of-month 3x'} | " + " | ".join(fmt_usd(v[m]) for m in MKT_ORDER)
                 + f" | {fmt_usd(min(v.values()) / FRAC)} |")
    L += ["", "## Trades a year (real trades in the pool months, 2004-01 to 2026-11)", "",
          "| Book | Trades a year | Mean R | Wins | $ a year at one contract each, today's size | Most positions open at once |",
          "|---|---:|---:|---:|---:|---:|"]
    for b, f in res["books"].items():
        L.append(f"| {b} | {f['trades_per_year']} | {f['mean_r']:+.3f} | {f['win_pct']}% | {fmt_usd(f['usd_per_year_one_contract_each_today'])} | {f['max_open_positions_at_once']} |")
    L += ["", "## Results", "",
          "| Book | Start | Ever trades (10 yrs) | Trades taken a year (median) | Wiped out (10 yrs) | % down after 1 yr | % down after 5 yrs | % down after 10 yrs | Median profit a year (5 yrs) | Median worst drop (5 yrs) | 5th / 50th / 95th pct after 5 yrs |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for c in res["cells"]:
        h1, h5, h10 = (c["horizons"][k] for k in HORIZONS)
        L.append(f"| {c['book']} | {fmt_usd(c['start'])} | {h10['pct_ever_traded']}% | {h5['median_trades_taken_per_year']} | {h10['pct_wiped_out']}% | "
                 f"{h1['pct_below_start']}% | {h5['pct_below_start']}% | {h10['pct_below_start']}% | {fmt_usd(h5['median_profit_per_year'])} | "
                 f"{h5['median_worst_drop_pct_of_peak']}% | {fmt_usd(h5['end_p5'])} / {fmt_usd(h5['end_p50'])} / {fmt_usd(h5['end_p95'])} |")
    L += ["", "Every horizon (1, 5 and 10 years, with 5th/50th/95th percentiles, 95th-percentile worst drop and trades by",
          "market) is in `results.json`.", "", "## Notes (computed from the results)", ""]
    L += [f"- {n}" for n in res["notes"]]
    return "\n".join(L) + "\n"


def notes(res: dict) -> list[str]:
    out = []
    rt = res["risk_today_per_contract"]
    for e, name in (("rsi2", "main rule"), ("tom3x", "turn-of-month")):
        need = min(rt[e].values()) / FRAC
        out.append(f"The {name} needs at least {fmt_usd(need)} before 2% of the balance covers its cheapest contract; "
                   f"below that every trade is skipped. MNQ needs {fmt_usd(rt[e]['MNQ'] / FRAC)}.")
    never = [f"{c['book']} at {fmt_usd(c['start'])}" for c in res["cells"] if c["horizons"]["10_years"]["pct_ever_traded"] == 0.0]
    if never:
        out.append("Never takes a single trade in 10 years (all paths): " + "; ".join(never) + ".")
    ten = [c for c in res["cells"] if c["start"] == 10_000.0]
    mnq10 = sum(c["horizons"]["10_years"]["trades_taken_by_market_all_paths"]["MNQ"] for c in ten)
    out.append(f"MNQ trades taken by any $10,000 book over 10 years, all paths: {mnq10}.")
    for s in STARTS:
        cs = {c["book"]: c["horizons"]["5_years"] for c in res["cells"] if c["start"] == s}
        if all(v["pct_ever_traded"] > 0 for v in cs.values()):
            out.append(f"{fmt_usd(s)} after 5 years, median profit a year: main rule {fmt_usd(cs['main_rule']['median_profit_per_year'])}, "
                       f"turn-of-month {fmt_usd(cs['turn_of_month']['median_profit_per_year'])}, both {fmt_usd(cs['both']['median_profit_per_year'])}; "
                       f"% down: {cs['main_rule']['pct_below_start']}% / {cs['turn_of_month']['pct_below_start']}% / {cs['both']['pct_below_start']}%; "
                       f"median worst drop: {cs['main_rule']['median_worst_drop_pct_of_peak']}% / {cs['turn_of_month']['median_worst_drop_pct_of_peak']}% / "
                       f"{cs['both']['median_worst_drop_pct_of_peak']}%.")
    out.append("Adding the turn-of-month book does not split the risk budget: each engine takes its own 2% per position from the "
               f"same balance (up to {res['books']['both']['max_open_positions_at_once']} positions open at once in the real data), so the "
               "combined book earns more and also drops further; it is not a lower-risk version of the main rule.")
    worst = min(b["worst_r"] for b in res["books"].values())
    out.append(f"0% wiped out holds partly by construction: the floor guard keeps half the start unless one loss exceeds 2x its "
               f"planned risk, and the worst real trade in the pool was {worst:+.2f}R. A gap through the stop, a halted market or "
               "the edge not being real can still lose money.")
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    df = load_trades()
    months = pool_months()
    years = len(months) / 12
    pool = df[df.exit_month.isin(months)]
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(months), size=(N_PATHS, max(HORIZONS.values())))
    res = {"label": "RESAMPLED REAL TRADES - NOT NEW MARKET EVIDENCE", "seed": SEED, "paths": N_PATHS,
           "pool": [months[0], months[-1]], "pool_months": len(months), "sizing": {"frac": FRAC, "floor_share": FLOOR_SHARE,
           "gap_mult": GAP_MULT, "wiped_out_below": OUT_LINE}, "horizons_months": HORIZONS,
           "risk_today_per_contract": {e: {m: round(float(df[(df.engine == e) & (df.market == m)].risk_today.iat[0]), 2) for m in MKT_ORDER}
                                       for e in ("rsi2", "tom3x")},
           "real_trades_2000_2026": {e: int((df.engine == e).sum()) for e in ("rsi2", "tom3x")},
           "books": {}, "cells": []}
    for b, engines in BOOKS.items():
        d = pool[pool.engine.isin(engines)]
        res["books"][b] = book_facts(d, years)
        arr = month_arrays(d, months)
        for s in STARTS:
            res["cells"].append({"book": b, "start": s, "horizons": simulate(arr, idx, s)})
            print(b, s, json.dumps(res["cells"][-1]["horizons"]["5_years"]), f"{time.time() - t0:.1f}s", flush=True)
    res["notes"] = notes(res)
    (OUT / "results.json").write_text(json.dumps(res, indent=1))
    (OUT / "REPORT.md").write_text(report(res))
    print("\n".join(res["notes"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
