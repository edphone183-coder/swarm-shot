# MES One — paper trading status

**PAPER TRADING — SIMULATED. No broker, no real orders, no money at risk.**  
**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.**

**Main version now: `rsi2_pullback`.** Shadow versions run beside it on the same days; see the learning rule below.

Updated 2026-12-19 07:54 EST. Main rule: the RSI(2) pullback rule (cycle 013: buys a dip in an uptrend, sells on the first bounce, protective stop at 1.5x the usual daily range since cycle 025; NOT 3:1), made main by the owner on 2026-12-19 after it held up on unseen real futures in cycle 022. On daily
end-of-day futures prices from Yahoo Finance (third-party, delayed, unverified). One micro contract per
market, $7 per round trip. Decisions counted from the close of 2026-12-21; nothing before that is counted.

| Market | Days | Trades | Wins | Win rate | Net at $7 | Net at real cost | Worst trade | Drawdown | Drawdown in risk units (breaker at 17) | Now |
|---|---|---|---|---|---|---|---|---|---|---|

## All versions on MNQ + MES (same days, same fees; the 3:1 versions differ in the entry filter, C_calm_wide in
the stop (2x ATR); the two RSI(2) versions differ only in the stop: 1.5x vs 2.0x the usual daily range)

| Version | Trades | Wins | Win rate | Net | Drawdown |
|---|---|---|---|---|---|
| `A_baseline` | 0 | 0 | — | $0.00 | $0.00 |
| `B_pullback` | 0 | 0 | — | $0.00 | $0.00 |
| `C_calm` | 0 | 0 | — | $0.00 | $0.00 |
| `D_pullback_calm` | 0 | 0 | — | $0.00 | $0.00 |
| `C_calm_wide` | 0 | 0 | — | $0.00 | $0.00 |
| `rsi2_pullback` (main) | 0 | 0 | — | $0.00 | $0.00 |
| `rsi2_pullback_2x` | 0 | 0 | — | $0.00 | $0.00 |
| `rsi2_pullback_meta` | 0 | 0 | — | $0.00 | $0.00 |
| `rsi2_pullback_cap2` | 0 | 0 | — | $0.00 | $0.00 |

## RSI(2) pullback (cycle 013, not 3:1) — MAIN VERSION

Buys a dip in an uptrend, sells on the first bounce, protective stop at 1.5x the usual daily range. It passed
its registered test on data after its 2008 publication (62-64% wins) and held up on unseen real futures in
cycle 022 (99 trades, 63.8-70% wins, profit on both markets; not statistically significant). Dow (MYM) and
Russell (M2K) were added on 2026-12-19 after it carried over to them in cycle 024.

| Market | Trades | Wins | Win rate | Net at $7 | Net at real cost | Drawdown | Now |
|---|---|---|---|---|---|---|---|

## Learning layer shadow (cycle 030): the main rule, but skipping signals the model expects to lose

Gradient boosting on seven decision-time inputs (RSI(2), trend distance, volatility regime, 5-day return, distance
from the 20-day low, VIX, VIX stretch), refitted every January on earlier trades including the main rule's own
closed paper trades. Walk-forward 2010–2026 it kept 61% of trades, all of the profit and half the drawdown, but
that was the better of two models tried (a lead, not proof). It can only skip entries.

| Market | Signals seen | Skipped | Trades | Wins | Net at $7 | Drawdown | Now |
|---|---|---|---|---|---|---|---|

## Position-cap shadow (cycles 032-033): the main rule with at most 2 positions open across the four markets

In 2003–2026 it halved the worst drawdown (20.5R to 10.5R) but made about 40% less. Not adopted; watched on paper.

| Market | Trades | Wins | Net at $7 | Drawdown | Now |
|---|---|---|---|---|---|

## Learning rule (fixed 2026-12-19, research/PREREGISTRATION_cycle_010.md)

Once a month the versions are compared on paper trades only (both markets pooled). The main version is
replaced by another only if that version has at least 50 closed paper trades, the main one too, and the
other has more net profit, at least the same win rate, and no larger drawdown. Past results are never changed.
The RSI(2) rule is one of the compared versions. The owner can also choose the main version directly.

Switches so far: 2026-12-19: C_calm -> rsi2_pullback (owner's choice); 2026-12-19: rsi2_pullback (2.0x stop) -> rsi2_pullback (1.5x stop) (owner's choice)

Every decision and fill is in the `ledger_<market>*.json` files (append-only logs; `ledger_<market>.json` is
C_calm's). Expect flat spells: both rules buy only in uptrends and stay out of contract-roll weeks. One micro
contract risks several hundred dollars per trade at current prices (RSI(2): about $760 MES, $1,500 MNQ),
more than 2% of a $10,000 account.

Circuit breaker (research/PREREGISTRATION_cycle_018.md): a version stops taking new entries in a market once its
drawdown there reaches 17 times the risk of one trade (its worst since 2015). Only the owner can lift it.
