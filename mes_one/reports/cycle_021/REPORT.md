# Cycle 021 — Capital, sizing and risk reality for a $10,000 simulated account

Registered before running: `research/PREREGISTRATION_cycle_021.md`. Code: `mesone/capital/account.py`,
`mesone/pipeline/run_capital.py` (committed in `5dd4158` before the run and not changed since). Raw numbers:
`results.json`; console output: `run.log`. Tests: `tests/test_capital.py`.

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Everything here is simulated. Nothing was traded.
This cycle chooses and changes no trading rule. It measures what the current main paper rule (`C_calm`, 3:1)
can do for a $10,000 account when only whole contracts are allowed and hard risk limits apply.

## Headline

1. **On a $10,000 account, C_calm cannot take a single trade at 0.5%, 1% or 2% risk per trade.** One contract
   risks about $371 (MES) or $782 (MNQ) at today's prices, which is 3.7% to 7.8% of the account. That is the
   main bottleneck. It comes from the contract size, not from the rule.
2. **C_calm lost money on real futures in the most recent 17 months.** On real ES and NQ futures from
   2025-07-18 to 2026-12-18, the C_calm rule lost on both markets. These dates were never used to choose
   C_calm. MES: 31 trades, 22.6% wins, −$2,365.75 (−4.8R). MNQ: 33 trades, 18.2% wins, −$9,950.00 (−12.3R).
   Both are within the rule's past bad stretches; its worst was 39R in 2011–2016. Still, this is the newest
   unseen evidence, and it is negative.
3. **$30,000 net in month 12 from $10,000 is not supported.** Even at a reckless 10% risk per trade, using the
   rule's best era (2015 onward), the chance was 1.2% in a million resampled paths. With the same settings, the
   chance of falling below $5,000 was 6.4%, and of a 50% drawdown 28%. For the demonstrated 2015-onward profit
   to reach $360,000 a year at one-contract risk, it would take about **81 MNQ contracts**. That is
   **$800,000+ of capital** under a 1% risk limit.

## 1. Champion scorecard (C_calm, one contract, after $7, today's risk per contract)

How the trades were made: QQQ→MNQ (1999-11 to 2024-01) and SPY→MES (2000-01 to 2019-11), as R-multiples. Each R
was scaled to today's median risk per contract: MNQ $781.50, MES $371.38. These are ETF proxy trades on SEEN
data, not futures fills.

| | MNQ all years | MNQ 2015 on | MES all years | MES 2015 on |
|---|---:|---:|---:|---:|
| Trades | 427 | 169 | 304 | 91 |
| Win rate | 26.9% | 33.1% | 26.3% | 29.7% |
| Average winner / loser | $2,327 / −$790 | $2,306 / −$788 | $1,106 / −$376 | $1,117 / −$378 |
| Realised reward:risk | 2.95 | 2.93 | 2.94 | 2.96 |
| Profit factor | 1.09 | 1.45 | 1.05 | 1.25 |
| Expectancy per trade | $50 (0.06R) | $237 (0.30R) | $14 (0.04R) | $66 (0.18R) |
| Net | $21,162 | $40,108 | $4,233 | $5,978 |
| Max drawdown | $30,832 | $10,040 | $14,542 | $6,298 |
| Worst trade | −$2,356 (−3.0R, gap) | −$1,503 | −$1,102 | −$572 |
| Worst losing streak | 13 | 9 | 13 | 13 |
| Worst month / year | −$4,689 / −$9,646 | −$4,689 / −$2,339 | −$1,555 / −$4,824 | −$1,486 / −$4,824 |
| Profitable months / years | 51.8% / 54.2% | 59.4% / 88.9% | 47.2% / 52.6% | 52.8% / 80.0% |
| Net without best 1 / 5 / 10 trades | $18,787 / $9,378 / **−$2,376** | $37,733 / $28,336 / $16,599 | $3,104 / **−$1,387** / −$6,985 | $4,849 / $374 / −$5,218 |
| Net without best month / 3 months | $14,121 / $4,738 | $33,067 / $23,684 | $1,992 / −$2,474 | $3,742 / $20 |
| Trades spent below a previous peak | 96.3% | 83.4% | 95.7% | 87.9% |
| Net at $10 / $14 per round trip | $19,881 / $18,173 | $39,601 / $38,925 | $3,321 / $2,105 | $5,705 / $5,341 |

**Entering one day late:**
- MNQ: +$30,881 (better than on time).
- MES: −$1,032 (turns a loss).

So the MES result depends on exact timing. MNQ does not, which fits the picture that MNQ's result is the
index's long rise with the worst falls cut.

**Profit concentration (section 22):**
- Over all years, MNQ's profit disappears without its 10 best trades, and MES's without its 5 best.
- From 2015 on, MES's profit is $20 without its best 3 months.
- Only MNQ from 2015 on survives removing its best trades and months. That era is also the one in which C_calm
  was looked at most.

## 2. Recent real futures (newest unseen check)

How this was run:
- Engine: the paper-trading engine, with contract rolls.
- Data: Yahoo continuous ES=F and NQ=F, two years. This is third-party data and is not stored in the repository.
- Trades: entries from 2025-07-18 to 2026-12-18. The earlier year of data warms up the rule's averages.

| | Trades | Wins | Net (1 contract) | Sum of R | Max drawdown | Exits (stop / target / roll) |
|---|---:|---:|---:|---:|---:|---|
| MES | 31 | 22.6% | −$2,365.75 | −4.83R | $4,054.25 | 23 / 5 / 3 |
| MNQ | 33 | 18.2% | −$9,950.00 | −12.30R | $11,365.50 | 26 / 4 / 3 |

How much this sample shows:
- 64 trades are too few to reject the rule. With a true win rate of 30%, 13 or fewer wins in 64 trades happens
  about 6% of the time (binomial); at the all-years 27%, about 14%.
- They are also too few to support it.
- The paper ledgers keep running unchanged. The 17R circuit breaker would pause MNQ if a stretch like this
  happens on paper.
- This is the first measurement of the main rule on real futures prices. It is recorded in KNOWN_WEAKNESSES.

## 3. Historical replay from $10,000 (real trade order, whole contracts, margin cap 50%)

The budget is the most the account may risk on one trade, as a share of current equity. Out of business means
equity below $5,000.

| Budget per trade | Trades taken (2000 on) | Rejected | End | Max drawdown | Out of business |
|---|---:|---:|---:|---:|---|
| 0.5% / 1% / 2% | 0 | 731 | $10,000 | 0% | no (never traded) |
| 5% | 9 | 722 | $7,124 | 28.8% | no |
| 10% | 12 | 11 | $4,779 | 52.2% | **yes** |
| 25% | 12 | 11 | $4,779 | 52.2% | **yes** |

Starting at 2015, the 10% and 25% budgets also go out of business: they end at $4,689 and $4,650. At these
budgets, the real trade order ruins the account in its first dozen trades.

## 4. Monte Carlo (section 21): 1,000,000 paths per cell, 12 months, 37 trades a year

Method:
- Each path is a block bootstrap: real trades are resampled in blocks of 5 consecutive trades.
- These paths are NOT new market observations. The number of real trades behind each pool is stated below.

Main pool: 2015-onward trades, 260 real trades.

| Budget | Trades rejected | P1 | P5 | Median | P95 | P99 | P(lose money) | P(out of business) | P(DD ≥ 10%) | P(DD ≥ 50%) | P(≥ $20k) | P(≥ $100k) | P(month-12 profit ≥ $30k) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.5–2% | 100% | $10,000 | — | $10,000 | — | $10,000 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 5% | 67% | $7,166 | $7,293 | $10,717 | $14,807 | $19,613 | 38.6% | 0% | 80.9% | 0% | 0.9% | 0% | 0% |
| 10% | 18% | $4,676 | $4,948 | $12,651 | $58,723 | $124,733 | 40.6% | 6.4% | 100% | 27.9% | 28.9% | 1.66% | 1.17% |
| 25% (reckless) | 13% | $4,646 | $4,819 | $12,577 | $68,542 | $153,875 | 39.3% | 11.1% | 100% | 40.5% | 30.5% | 2.44% | 1.70% |

Stress tests at the 10% budget (P(lose), P(out of business), median end, P(month-12 profit ≥ $30k)):

| Pool | Real trades | P(lose) | P(out) | Median | P($30k month) |
|---|---:|---:|---:|---:|---:|
| 2015 on (above) | 260 | 40.6% | 6.4% | $12,651 | 1.17% |
| All years | 731 | 61.7% | 15.9% | $7,621 | 0.32% |
| Bad stretch 2011-02 to 2016-07 only | 219 | 90.9% | 51.3% | $4,993 | 0.007% |
| Costs doubled | 260 | 42.1% | 7.3% | $12,324 | 1.10% |
| Win rate 5 points lower | 260 | 62.1% | 12.7% | $7,634 | 0.17% |

The 2015-onward pool is the most favourable one. The most recent real futures trades (section 2) are worse
than any pool here except the bad stretch.

## 5. Capital needed for $30,000 a month (section 19)

| Monthly return on capital | 1% | 2% | 3% | 5% | 10% | 15% | 20% | 30% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Capital needed | $3,000,000 | $1,500,000 | $1,000,000 | $600,000 | $300,000 | $200,000 | $150,000 | $100,000 |

What the rule has actually shown, from 2015 on, per contract per year in today's dollars:
- MNQ: $4,445, with a worst drawdown of $10,040.
- MES: $1,228, with a worst drawdown of $6,298.

$360,000 a year therefore needs about 81 MNQ contracts, or 293 MES contracts.

At 1% risk per trade, each MNQ contract needs about $78,000 of capital. 81 contracts would need about
$6.3 million. Even a reckless 10% risk per trade would need about $630,000. Either way the drawdowns scale
with the size: 81 × $10,040 ≈ $813,000.

## Required performance report (directive section 32)

| Item | Value |
|---|---|
| Protected champion | NO-TRADE (unchanged) |
| Main paper rule | C_calm (3:1), paper only, unchanged |
| Simulated trades behind the figures | 731 ETF-proxy trades (seen) + 64 real-futures trades (unseen, 2025-07 to 2026-12) |
| Win rate | 26–33% history; 18–23% on recent real futures |
| Planned / realised reward:risk | 3.0 / 2.93–2.96 |
| Profit factor | 1.05–1.45 history; below 1 on recent futures |
| Expectancy | +0.04R to +0.30R history; −0.15R (MES) and −0.37R (MNQ) recent |
| Net profit, $10k account, 0.5–2% risk | $0 (every trade rejected) |
| Max drawdown | One MNQ contract: $10,040 (2015 on) to $30,832 (all years); $11,366 on recent futures; 52% of $10k at 10% risk |
| Worst day / worst week | UNAVAILABLE (only trade-level and monthly figures computed) |
| Worst month / year (1 MNQ) | −$4,689 / −$9,646 |
| Longest losing streak | 13 trades |
| Sharpe / Sortino | UNAVAILABLE (not computed this cycle) |
| Probability of ruin (equity < $5k, 12 months, 10% risk) | 6.4% (best pool) to 51.3% (bad stretch) |
| Probability of $30k profit in month 12 | ≤ 1.7% in every scenario, even at reckless risk |
| Capital needed for $30k a month | about $630k (10% risk) to $6.3M (1% risk) at demonstrated returns |
| Forward paper performance | UNAVAILABLE: ledgers started this week; first scheduled run 2026-12-21 |
| 120,000 out-of-sample trades | not reached (64 real unseen trades). No free data source gives that many independent opportunities for this rule. |
| Prior bot (V128/V132) comparison | UNAVAILABLE: its files are on the owner's PC and could not be reproduced |

## What this means and what comes next

The target is not supported by the evidence. The strongest alternative that has been demonstrated:
- C_calm on one MNQ contract, about +$4,400 a year in its best era, with drawdowns over $10,000.
- That needs about $100,000 of capital to stay within a 10% drawdown.
- Its newest unseen 17 months lost.

The bottlenecks, in order:
1. No rule with a strong, stable edge has been found. 21 cycles, about 13,000 tested rules, no survivor beyond
   C_calm and RSI(2).
2. Whole contracts are too large for $10,000 at sane risk.
3. There is too little real futures data to test on.

Next (see `research/ROADMAP.md`):
- Keep the paper ledgers running with no changes.
- Get multi-market futures history: NinjaTrader export from the owner, or a free licensed source. This is the
  single biggest unlock for both sample size and testing across markets.
- Add deflated Sharpe and probability-of-backtest-overfitting checks.
- Record maximum favourable and adverse excursion in trade memory.
- Re-check the walk-forward model (cycle 020 lead) on futures once the data exists.

No risk limit was changed by this cycle.
