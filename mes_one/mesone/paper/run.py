"""Daily paper-trading run (simulation only).

    python -m mesone.paper.run

Fetches end-of-day prices, advances each market's ledger by the completed days it has not processed,
and writes paper/ledger_<market>.json and paper/STATUS.md. Never places an order anywhere.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

from mesone.daily.swing import PAPER_VARIANTS as VARIANTS
from mesone.paper.engine import RULE, new_state, step, summary
from mesone.paper.fetch import ET, fetch_daily
from mesone.paper.learn import load_main, review
from mesone.paper import pullback_engine as rsi2

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "paper"
MARKETS = {"MNQ": ("NQ=F", 2.0, 0.25), "MES": ("ES=F", 5.0, 0.25)}
# Realistic cost per round trip, for reporting beside the official $7: NinjaTrader free-plan fees for a micro
# contract ($1.88: commission, exchange/NFA and clearing, from its published schedule, Aug 2026, unverified)
# plus one tick of slippage on entry and on exit. The trading rule itself still plans with $7.
REAL_COST = {"MNQ": 1.88 + 2 * 0.50, "MES": 1.88 + 2 * 1.25}
START_DATE = "2026-12-21"          # first close at which a paper decision may be made; fixed, never moved


def main() -> int:
    DIR.mkdir(exist_ok=True)
    lines = []
    failed = False
    for m, (sym, usd, tick) in MARKETS.items():
        try:
            hist = fetch_daily(sym, tick)
        except Exception as e:
            failed = True
            lines.append(f"{m}: no data today ({e}); ledgers unchanged")
            continue
        for v in VARIANTS:
            path = ledger_path(m, v)
            state = json.loads(path.read_text()) if path.exists() else new_state(m, sym, usd, tick, START_DATE, v)
            ev = step(state, hist)
            path.write_text(json.dumps(state, indent=1))
            if v == load_main(DIR)["main"]:
                for e in ev:
                    lines.append(f"{m} {e['date']}: " + ("; ".join(e["actions"]) or "no action") + f" (close {e['c']})")
                if not ev:
                    lines.append(f"{m}: no new completed day")
        # cycle 013 win-often comparison: its own ledger, never eligible to become the main 3:1 version
        path = ledger_path(m, rsi2.NAME)
        state = json.loads(path.read_text()) if path.exists() else rsi2.new_state(m, sym, usd, tick, START_DATE)
        for e in rsi2.step(state, hist):
            if e["actions"]:
                lines.append(f"{m} {e['date']} [RSI(2) comparison]: " + "; ".join(e["actions"]))
        path.write_text(json.dumps(state, indent=1))
    if not failed:
        note = review(DIR, MARKETS, VARIANTS)
        if note:
            lines.append(note)
    write_status()
    print("\n".join(lines))
    return 1 if failed else 0


def ledger_path(m: str, v: str) -> Path:
    # the main version's ledger keeps its original file name; shadow versions get their own
    return DIR / (f"ledger_{m}.json" if v == RULE else f"ledger_{m}_{v}.json")


def write_status() -> None:
    now = dt.datetime.now(ET).strftime("%Y-%m-%d %H:%M %Z")
    out = ["# MES One — paper trading status", "",
           "**PAPER TRADING — SIMULATED. No broker, no real orders, no money at risk.**  ",
           "**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.**", "",
           f"Updated {now}. Rule: the 3:1 swing rule with the turbulent-market filter (cycle 009 `C_calm`), on daily",
           "end-of-day futures prices from Yahoo Finance (third-party, delayed, unverified). One micro contract per",
           f"market, $7 per round trip. Decisions counted from the close of {START_DATE}; nothing before that is counted.", "",
           "| Market | Days | Trades | Wins | Win rate | Net at $7 | Net at real cost | Worst trade | Drawdown | Drawdown in risk units (breaker at 17) | Now |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    main = load_main(DIR)["main"]
    out.insert(5, f"**Main version now: `{main}`.** Shadow versions run beside it on the same days; see the learning rule below.\n")
    for m in MARKETS:
        p = ledger_path(m, main)
        if not p.exists():
            continue
        st = json.loads(p.read_text()); s = summary(st)
        now_txt = ("PAUSED by the circuit breaker (owner review needed); " if s["paused"] else "") + ("long since " + s["open_position"]["entry_date"] + f" at {s['open_position']['entry']}, stop {s['open_position']['stop']}, "
                   f"target {s['open_position']['target']}") if s["open_position"] else (
                   "buying at next open" if s["pending_entry"] else "flat")
        wr = f"{s['win_rate']:.1%}" if s["win_rate"] is not None else "—"
        real = s["net_usd"] + s["trades"] * (7.0 - REAL_COST[m])
        out.append(f"| {m} | {s['days_processed']} | {s['trades']} | {s['wins']} | {wr} | ${s['net_usd']:,.2f} | ${real:,.2f} (${REAL_COST[m]:.2f}) | "
                   f"{'$%.2f' % s['worst_trade_usd'] if s['worst_trade_usd'] is not None else '—'} | ${s['max_drawdown_usd']:,.2f} | {s['drawdown_r']:.1f}R | {now_txt} |")
    out += ["", "## Shadow versions (same days, same fees; they differ in the entry filter, and C_calm_wide in the stop: 2x ATR)", "",
            "| Version | Trades | Wins | Win rate | Net | Drawdown |", "|---|---|---|---|---|---|"]
    from mesone.paper.learn import pooled
    for v in VARIANTS:
        s = pooled(DIR, MARKETS, v)
        wr = f"{s['win_rate']:.1%}" if s["win_rate"] is not None else "—"
        out.append(f"| `{v}`{' (main)' if v == main else ''} | {s['trades']} | {s['wins']} | {wr} | ${s['net_usd']:,.2f} | ${s['max_drawdown_usd']:,.2f} |")
    out += ["", "## Win-often comparison: RSI(2) pullback (cycle 013, not 3:1, not eligible to become main)", "",
            "Buys a dip in an uptrend, sells on the first bounce, protective stop at 2x the usual daily range. It passed",
            "its registered test on data after its 2008 publication (62-64% wins) but made far less than the 3:1 rule.", "",
            "| Market | Trades | Wins | Win rate | Net at $7 | Net at real cost | Drawdown | Now |", "|---|---|---|---|---|---|---|---|"]
    for m in MARKETS:
        p = ledger_path(m, rsi2.NAME)
        if not p.exists():
            continue
        st = json.loads(p.read_text()); s = summary(st)
        wr = f"{s['win_rate']:.1%}" if s["win_rate"] is not None else "—"
        now_txt = (f"long since {s['open_position']['entry_date']} at {s['open_position']['entry']}, stop {s['open_position']['stop']}"
                   if s["open_position"] else ("buying at next open" if s["pending_entry"] else "flat"))
        real = s["net_usd"] + s["trades"] * (7.0 - REAL_COST[m])
        out.append(f"| {m} | {s['trades']} | {s['wins']} | {wr} | ${s['net_usd']:,.2f} | ${real:,.2f} | ${s['max_drawdown_usd']:,.2f} | {now_txt} |")
    hist = load_main(DIR)["history"]
    out += ["", "## Learning rule (fixed 2026-12-19, research/PREREGISTRATION_cycle_010.md)", "",
            "Once a month the versions are compared on paper trades only (both markets pooled). The main version is",
            "replaced by another only if that version has at least 50 closed paper trades, the main one too, and the",
            "other has more net profit, at least the same win rate, and no larger drawdown. Past results are never changed.",
            "", "Switches so far: " + ("; ".join(f"{h['date']}: {h['from']} -> {h['to']}" for h in hist) if hist else "none.")]
    out += ["", "Every decision and fill is in `ledger_<market>.json` (append-only log). Expect long flat spells: the rule",
            "only buys in calm uptrends and stays out of contract-roll weeks. One micro Nasdaq contract risks several",
            "hundred dollars per trade at current prices, more than the project's 0.5% limit on a $10,000 account.",
            "", "Circuit breaker (research/PREREGISTRATION_cycle_018.md): a version stops taking new entries in a market once its",
            "drawdown there reaches 17 times the risk of one trade (its worst since 2015). Only the owner can lift it."]
    (DIR / "STATUS.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    sys.exit(main())
