# MES One — paper trading status

**PAPER TRADING — SIMULATED. No broker, no real orders, no money at risk.**  
**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.**

**Main version now: `C_calm`.** Shadow versions run beside it on the same days; see the learning rule below.

Updated 2026-12-19 03:27 EST. Rule: the 3:1 swing rule with the turbulent-market filter (cycle 009 `C_calm`), on daily
end-of-day futures prices from Yahoo Finance (third-party, delayed, unverified). One micro contract per
market, $7 per round trip. Decisions counted from the close of 2026-12-21; nothing before that is counted.

| Market | Days | Trades | Wins | Win rate | Net at $7 | Net at real cost | Worst trade | Drawdown | Drawdown in risk units (breaker at 17) | Now |
|---|---|---|---|---|---|---|---|---|---|---|
| MNQ | 0 | 0 | 0 | — | $0.00 | $0.00 ($2.88) | — | $0.00 | 0.0R | flat |
| MES | 0 | 0 | 0 | — | $0.00 | $0.00 ($4.38) | — | $0.00 | 0.0R | flat |

## Shadow versions (same days, same fees; they differ in the entry filter, and C_calm_wide in the stop: 2x ATR)

| Version | Trades | Wins | Win rate | Net | Drawdown |
|---|---|---|---|---|---|
| `A_baseline` | 0 | 0 | — | $0.00 | $0.00 |
| `B_pullback` | 0 | 0 | — | $0.00 | $0.00 |
| `C_calm` (main) | 0 | 0 | — | $0.00 | $0.00 |
| `D_pullback_calm` | 0 | 0 | — | $0.00 | $0.00 |
| `C_calm_wide` | 0 | 0 | — | $0.00 | $0.00 |

## Win-often comparison: RSI(2) pullback (cycle 013, not 3:1, not eligible to become main)

Buys a dip in an uptrend, sells on the first bounce, protective stop at 2x the usual daily range. It passed
its registered test on data after its 2008 publication (62-64% wins) but made far less than the 3:1 rule.

| Market | Trades | Wins | Win rate | Net at $7 | Net at real cost | Drawdown | Now |
|---|---|---|---|---|---|---|---|

## Learning rule (fixed 2026-12-19, research/PREREGISTRATION_cycle_010.md)

Once a month the versions are compared on paper trades only (both markets pooled). The main version is
replaced by another only if that version has at least 50 closed paper trades, the main one too, and the
other has more net profit, at least the same win rate, and no larger drawdown. Past results are never changed.

Switches so far: none.

Every decision and fill is in `ledger_<market>.json` (append-only log). Expect long flat spells: the rule
only buys in calm uptrends and stays out of contract-roll weeks. One micro Nasdaq contract risks several
hundred dollars per trade at current prices, more than the project's 0.5% limit on a $10,000 account.

Circuit breaker (research/PREREGISTRATION_cycle_018.md): a version stops taking new entries in a market once its
drawdown there reaches 17 times the risk of one trade (its worst since 2015). Only the owner can lift it.
