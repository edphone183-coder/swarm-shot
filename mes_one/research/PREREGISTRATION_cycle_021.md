# Pre-registration — Cycle 021: capital, sizing and risk reality for $10,000 (directive sections 18, 19, 21, 22, 32)

Written 2026-12-19, before these measurements. No trading rule is chosen or changed here; this measures what the
current main paper rule (C_calm, 3:1) can do for a $10,000 simulated account under hard risk limits.

## Inputs

- Trades: C_calm on daily QQQ→MNQ (1999–2024) and SPY→MES (2000–2019), as per-trade results in units of risk (R),
  after $7. Seen data: these years were used throughout the project.
- Today's risk per contract: the median risk of C_calm entries on the last two years of real NQ/ES futures daily
  prices (Yahoo, fetched 2026-12-19, third-party, not stored in the repository); if there were none, the median stop
  distance as a share of price at 2015+ entries times today's contract value (ES 7,215 × $5; NQ 27,371 × $2).

## Account rules (`mesone/capital/account.py`)

Whole contracts only. Contracts = floor(risk budget / risk per contract), capped by margin (placeholder $2,500 MES,
$3,500 MNQ per contract, at most 50% of equity). Zero contracts → the trade is REJECTED and counted. Risk budgets:
0.5% (current engine default), 1%, 2%, 5%, 10% and 25% of current equity (25% is labelled reckless, for comparison
only). One position per market. The account is "out of business" when equity falls below $5,000: with the 50% margin cap it can no longer open even one MES contract.

## Measurements

1. Champion scorecard (C_calm, per market, per contract, today's dollars): trades, win rate, average winner/loser,
   realised R:R, profit factor, expectancy, worst trade, worst losing streak, worst calendar month and year,
   share of profitable months and years, profit after removing the best 1/5/10 trades and best 1/3 months,
   time under water, cost sensitivity ($7, $10, $14) and entering one day late.
2. Historical replay of the real trade order with a $10,000 account at each budget.
3. Monte Carlo: 1,000,000 paths per budget per scenario, 12 months, block bootstrap (blocks of 5 consecutive trades)
   of the real trade list; trades per year as observed in 2015 onward. Scenarios: 2015-onward trades; all years;
   the 2011-02 to 2016-07 losing stretch only; costs doubled; win rate reduced by 5 points (wins turned into
   full losses at random). Reported: percentiles of ending equity, probabilities of losing money, of being out of
   business, of 10/20/30/50% drawdowns, of reaching $20k/$50k/$100k, and of a month-12 profit of at least $30,000;
   share of trades rejected. Resampled paths are NOT new market evidence; the number of real trades behind them is
   reported.
4. Capital required for $30,000 a month at hypothetical monthly returns, and at the rule's demonstrated return.
