# MES One — paper trading status

**PAPER TRADING — SIMULATED. No broker, no real orders, no money at risk.**  
**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.**

Updated 2026-12-19 00:38 EST. Rule: the 3:1 swing rule with the turbulent-market filter (cycle 009 `C_calm`), on daily
end-of-day futures prices from Yahoo Finance (third-party, delayed, unverified). One micro contract per
market, $7 per round trip. Decisions counted from the close of 2026-12-21; nothing before that is counted.

| Market | Days | Trades | Wins | Win rate | Net | Worst trade | Drawdown | Now |
|---|---|---|---|---|---|---|---|---|
| MNQ | 0 | 0 | 0 | — | $0.00 | — | $0.00 | flat |
| MES | 0 | 0 | 0 | — | $0.00 | — | $0.00 | flat |

Every decision and fill is in `ledger_<market>.json` (append-only log). Expect long flat spells: the rule
only buys in calm uptrends and stays out of contract-roll weeks. One micro Nasdaq contract risks several
hundred dollars per trade at current prices, more than the project's 0.5% limit on a $10,000 account.
