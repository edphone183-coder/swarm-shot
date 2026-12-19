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

from mesone.paper.engine import new_state, step, summary
from mesone.paper.fetch import ET, fetch_daily

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "paper"
MARKETS = {"MNQ": ("NQ=F", 2.0, 0.25), "MES": ("ES=F", 5.0, 0.25)}
START_DATE = "2026-12-21"          # first close at which a paper decision may be made; fixed, never moved


def main() -> int:
    DIR.mkdir(exist_ok=True)
    lines = []
    failed = False
    for m, (sym, usd, tick) in MARKETS.items():
        path = DIR / f"ledger_{m}.json"
        state = json.loads(path.read_text()) if path.exists() else new_state(m, sym, usd, tick, START_DATE)
        try:
            hist = fetch_daily(sym, tick)
        except Exception as e:
            failed = True
            lines.append(f"{m}: no data today ({e}); ledger unchanged")
            continue
        ev = step(state, hist)
        path.write_text(json.dumps(state, indent=1))
        for e in ev:
            lines.append(f"{m} {e['date']}: " + ("; ".join(e["actions"]) or "no action") + f" (close {e['c']})")
        if not ev:
            lines.append(f"{m}: no new completed day")
    write_status()
    print("\n".join(lines))
    return 1 if failed else 0


def write_status() -> None:
    now = dt.datetime.now(ET).strftime("%Y-%m-%d %H:%M %Z")
    out = ["# MES One — paper trading status", "",
           "**PAPER TRADING — SIMULATED. No broker, no real orders, no money at risk.**  ",
           "**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.**", "",
           f"Updated {now}. Rule: the 3:1 swing rule with the turbulent-market filter (cycle 009 `C_calm`), on daily",
           "end-of-day futures prices from Yahoo Finance (third-party, delayed, unverified). One micro contract per",
           f"market, $7 per round trip. Decisions counted from the close of {START_DATE}; nothing before that is counted.", "",
           "| Market | Days | Trades | Wins | Win rate | Net | Worst trade | Drawdown | Now |", "|---|---|---|---|---|---|---|---|---|"]
    for m in MARKETS:
        p = DIR / f"ledger_{m}.json"
        if not p.exists():
            continue
        st = json.loads(p.read_text()); s = summary(st)
        now_txt = ("long since " + s["open_position"]["entry_date"] + f" at {s['open_position']['entry']}, stop {s['open_position']['stop']}, "
                   f"target {s['open_position']['target']}") if s["open_position"] else (
                   "buying at next open" if s["pending_entry"] else "flat")
        wr = f"{s['win_rate']:.1%}" if s["win_rate"] is not None else "—"
        out.append(f"| {m} | {s['days_processed']} | {s['trades']} | {s['wins']} | {wr} | ${s['net_usd']:,.2f} | "
                   f"{'$%.2f' % s['worst_trade_usd'] if s['worst_trade_usd'] is not None else '—'} | ${s['max_drawdown_usd']:,.2f} | {now_txt} |")
    out += ["", "Every decision and fill is in `ledger_<market>.json` (append-only log). Expect long flat spells: the rule",
            "only buys in calm uptrends and stays out of contract-roll weeks. One micro Nasdaq contract risks several",
            "hundred dollars per trade at current prices, more than the project's 0.5% limit on a $10,000 account."]
    (DIR / "STATUS.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    sys.exit(main())
