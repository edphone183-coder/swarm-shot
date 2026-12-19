# Cycle 013 — a published win-often rule: RSI(2) pullback

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only. Daily QQQ/SPY proxies for MNQ/MES, one contract.
Registered before running: `research/PREREGISTRATION_cycle_013.md` (commit `b65a258`). Rule as published by Connors &
Alvarez (2008), plus a protective stop at 2x the usual daily range (the project never trades without one).

## Results at $7 per round trip

| Market | Period | Trades | Win % | Net | Avg win | Avg loss | Worst drawdown | 3:1 C_calm, same years: trades / win % / net / drawdown |
|---|---|---|---|---|---|---|---|---|
| QQQ→MNQ | 2000–2008 (before publication) | 58 | 63.8 | −$812 | $44 | −$117 | $868 | 118 / 21.2 / −$1,719 / $1,852 |
| QQQ→MNQ | **2009–2024 (after publication)** | 156 | **64.1** | **+$3,325** | $162 | −$230 | $1,646 | 309 / 29.1 / +$14,939 / $3,012 |
| SPY→MES | 2000–2008 (before publication) | 53 | 67.9 | +$494 | $50 | −$76 | $307 | 86 / 24.4 / +$794 / $698 |
| SPY→MES | **2009–2019 (after publication)** | 109 | **62.4** | **+$231** | $84 | −$134 | $1,751 | 218 / 27.1 / +$2,063 / $2,696 |

At the realistic cost (MNQ $2.88, MES $4.38) after publication: QQQ +$3,968, SPY +$517.

## Verdict against the registered marks (after publication, $7)

1. Net above $0 on both: yes (+$3,325, +$231).
2. Win rate at least 60% on both: yes (64.1%, 62.4%).
3. Drawdown no larger than C_calm's on the same market and years: yes ($1,646 ≤ $3,012; $1,751 ≤ $2,696).

**PASSED: worth paper trading beside C_calm.** It is added to the paper run as a comparison ledger
(`paper/ledger_<market>_rsi2_pullback.json`, `mesone/paper/pullback_engine.py`, tested to match the backtest). It is
not 3:1 and is not one of the versions the monthly learning rule may make the main one.

What the pass does not say: it made far less money than the 3:1 rule (QQQ +$3,325 vs +$14,939), and less per unit of
drawdown. Its win rate is high because each win is smaller than each loss (avg win $162, avg loss −$230 on QQQ).
SPY after publication is barely above zero. 265 real trades after publication, so the win rate is known only to
roughly ±6 points (95%).

## 100,000 trades and a $1,000 account (RESAMPLED — not new market evidence)

The real after-2009 trades of each rule (both markets) were drawn at random, with replacement, 100,000 times. This
only reshuffles the same trades; it creates no new market observations, and its win rate equals the real sample's.

| Rule | Real trades | Win % (100k resampled) | Average per trade |
|---|---|---|---|
| RSI(2) win-often | 265 | 63.4 | +0.08 × the risk |
| C_calm 3:1 | 527 | 28.3 | +0.10 × the risk |

Accounts trading one MES contract at December 2026 risk per trade (about $1,490 for RSI(2)'s 2x stop, $746 for
C_calm's 1x stop), 20,000 resampled paths each, "wiped out" = equity reaches $0 (a broker would close it earlier):

| Rule | Start | 1 year: wiped out / median end | 3 years: wiped out / median end |
|---|---|---|---|
| RSI(2) | $1,000 | 57% / $0 | 67% / $0 |
| RSI(2) | $10,000 | 0% / $11,183 | 3% / $13,505 |
| C_calm 3:1 | $1,000 | 74% / $0 | 82% / $0 |
| C_calm 3:1 | $10,000 | 3% / $11,231 | 18% / $13,962 |

A $1,000 account cannot carry one micro contract on either rule: a single stop costs about as much as the account,
and brokers usually require more than $1,000 of margin to hold a micro contract overnight.

## Champion

Unchanged: NO-TRADE remains the champion; the paper-traded main version stays C_calm 3:1.
