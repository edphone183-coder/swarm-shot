"""What size would the paper-traded rule need to earn a given amount per month? (cycle 012 note)

Uses the frozen C_calm daily swing rule (mesone/daily/swing.py) on the QQQ->MNQ and SPY->MES daily proxies,
one contract of each ("one set"), at the official $7 and at the realistic NinjaTrader cost from
mesone/paper/run.py. No rule is changed or fitted here: this only scales results already reported in
cycle 009. Linear scaling ignores fills at size, margin calls and slippage growth, so it flatters big sizes.
"""
from __future__ import annotations

import sys

import pandas as pd

from mesone.daily.data import load_qqq, load_spy
from mesone.daily.swing import COST_USD, simulate
from mesone.paper.run import REAL_COST

RULE = "C_calm"
TARGET_PER_MONTH = 30_000.0
MAX_DD_SHARE = 0.25  # largest drop an account is assumed to survive, as a share of the account
ERAS = {"2000-2014": (2000, 2014), "2015-latest": (2015, 2026)}


def market_trades(cost_for: dict[str, float]) -> dict[str, tuple[pd.DataFrame, pd.Timestamp, pd.Timestamp]]:
    out = {}
    for b, mkt in ((load_qqq(), "MNQ"), (load_spy(), "MES")):
        rows = [{"exit": pd.Timestamp(b.date[t.exited]), "net": t.net_usd + COST_USD - cost_for[mkt]}
                for t in simulate(b, RULE)]
        out[mkt] = (pd.DataFrame(rows), pd.Timestamp(b.date[0]), pd.Timestamp(b.date[-1]))
    return out


def era_stats(per_mkt: dict, y0: int, y1: int) -> dict:
    """Per-year net summed over markets, each divided by the years of data it really has in the era.
    The worst drop of a set is the sum of each market's worst drop (an upper bound: they may not coincide)."""
    lo, hi = pd.Timestamp(f"{y0}-01-01"), pd.Timestamp(f"{y1}-12-31")
    per_year = dd = 0.0
    n = wins = 0
    covered = []
    for mkt, (d, first, last) in per_mkt.items():
        a, z = max(lo, first), min(hi, last)
        if z <= a:
            continue
        e = d[(d.exit >= a) & (d.exit <= z)]
        eq = e.net.cumsum()
        dd += float((eq.cummax().clip(lower=0) - eq).max()) if len(e) else 0.0
        per_year += float(e.net.sum()) / ((z - a).days / 365.25)
        n += len(e)
        wins += int((e.net > 0).sum())
        covered.append(f"{mkt} {a:%Y-%m}..{z:%Y-%m}")
    return {"trades": n, "win_pct": 100 * wins / max(n, 1), "per_year": per_year, "max_dd": dd,
            "covered": ", ".join(covered)}


def scale_line(s: dict) -> str:
    if s["per_year"] <= 0:
        return "loses money: no size reaches the target"
    sets = 12 * TARGET_PER_MONTH / s["per_year"]
    dd = sets * s["max_dd"]
    return f"{sets:,.0f} sets; worst drop about ${dd:,.0f}; account about ${dd / MAX_DD_SHARE:,.0f}"


def main() -> int:
    out = ["# Cycle 012 note: what would $30,000 a month take?", "",
           f"Rule: frozen `{RULE}` daily swing (3:1 after costs), one MNQ + one MES = one set. "
           "Daily QQQ/SPY proxies; dollars per contract track the price level of each year. "
           f"Account size assumes the worst drop must stay within {MAX_DD_SHARE:.0%} of the account. "
           "Straight-line scaling, so it flatters large sizes.", ""]
    for label, cost in (("official $7", {"MNQ": COST_USD, "MES": COST_USD}), ("realistic cost", dict(REAL_COST))):
        d = market_trades(cost)
        out += [f"## {label} (MNQ ${cost['MNQ']:.2f}, MES ${cost['MES']:.2f} per round trip)", "",
                "| Years | Data used | Trades | Win % | Net per year per set | Worst drop per set | Size for $30k/month |",
                "|---|---|---|---|---|---|---|"]
        for era, (y0, y1) in ERAS.items():
            s = era_stats(d, y0, y1)
            out.append(f"| {era} | {s['covered']} | {s['trades']} | {s['win_pct']:.1f} | ${s['per_year']:,.0f} | ${s['max_dd']:,.0f} | {scale_line(s)} |")
        out.append("")
    text = "\n".join(out)
    print(text)
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w") as fh:
            fh.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
