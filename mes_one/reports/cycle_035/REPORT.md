# Cycle 035 — Survival sizing: can it be wiped out 0% of the time?

**RESAMPLED REAL TRADES — NOT NEW MARKET EVIDENCE.** Registered before running: `research/PREREGISTRATION_cycle_035.md`.
Script `mesone/pipeline/run_survival.py`, raw numbers `results.json`, log `run.log`. The trading rule is unchanged
(RSI(2), 1.5x stop, MES/MNQ/MYM/M2K); only the number of contracts changes, and it can only go down.

## Answer

- **0% wiped out with $1,000: yes, but only by not trading.** Every safe rule takes 0 trades on $1,000, $2,500 (and
  $5,000 at 2–5% risk), because one micro contract risks $375–$1,154. Nothing else can make it 0%.
- **Safe minimum (the pre-registered mark): $25,000 at 2% risk with the floor guard.** 0.0% wiped out, 1.8% of paths
  end below $25,000 after 120,000 trades, lowest balance on any path $18,442 (−26%). $50,000 at 2%: 0.0% wiped out,
  0.0% end below the start.
- **It is not steady income.** With $25,000 at 2%: after 1 year 32% of paths are down (median about **+$570 a year**);
  after 5 years 16% are down; after 10 years 8.5%. With $50,000: median about +$2,000 a year, 29% down after year 1.

"0% wiped out" here holds partly **by construction**: the guard keeps half the start untouched unless one loss is
more than 2x its planned risk, and the 725 real trades never lost more than 1x (no gap through the stop). A real
gap, a halted market or the edge simply not being real (cycle 031: about 35–70% chance it is) can still lose money.

## Results (2,000 paths x 120,000 trades, block 5, seed 2061, same trade sequences for every row)

| Start | Rule | Wiped out | Ends below start | Ever trades | Lowest balance | After 1 yr: % down / median $ a year | After 5 yrs: % down / median $ a year |
|---:|---|---:|---:|---:|---:|---|---|
| $1,000 | any of the four | 0% | 0% | **0%** | $1,000 | 0% / $0 | 0% / $0 |
| $2,500 | guard only | 0% | 99.9% | 100% | $1,626 | 77% / −$567 | 96% / −$128 |
| $2,500 | 2–10% | 0% | 0% | 0% | $2,500 | — | — |
| $5,000 | 10% | 0% | 48.2% | 100% | $3,379 | 41% / +$311 | 42% / +$292 |
| $10,000 | 5% | 0% | 18.9% | 100% | $7,130 | 33% / +$520 | 24% / +$666 |
| $10,000 | 10% | 0% | 32.3% | 100% | $5,378 | 36% / +$1,212 | 31% / +$2,313 |
| **$25,000** | **2%** | **0%** | **1.8%** | 100% | $18,442 | 32% / +$573 | 16% / +$555 |
| $25,000 | 5% | 0% | 5.9% | 100% | $12,876 | 35% / +$3,738 | 20% / +$3,779 |
| $50,000 | 2% | 0% | 0.0% | 100% | $31,483 | 29% / +$2,041 | 12% / +$1,796 |
| $50,000 | 5% | 0% | 10.8% | 100% | $25,376 | 32% / +$7,610 | 19% / +$8,783 |

Full grid (including 10% risk at $25k/$50k and the guard-only rows) is in `results.json`.

- **The guard alone is a bad rule (fails):** it bets up to half the cushion above the floor on one trade, so nearly
  every path slides to the floor and stops (99.6–99.9% end below the start). It is reported, not used.
- **Margin cap** (50% of the balance at $2,500 per contract, reported only): with it, $1,000–$2,500 never trade and
  $10,000–$50,000 with the guard alone end below the start in about 75% of paths.

## Steady income check (real trade order, not resampled; added after the run, descriptive only)

One contract per trade on all four markets, at today's prices, Aug 2017 – Nov 2026 (112 months):
53 months up, 28 down, 31 with no closed trade. Average month +$180; worst −$5,718; best +$4,151; worst drop from a
high −$12,128. Years: 2017 +$3.6k, 2018 −$8.3k, 2019 +$2.2k, 2020 +$0.4k, 2021 +$9.7k, 2022 −$4.2k, 2023 −$0.9k,
2024 +$5.3k, 2025 +$3.7k, 2026 +$8.6k. 24 of 34 quarters up.

## Deviations (stated openly)

- The first run overflowed: sizes that grow with the balance compound past 10^300 over 3,200 years
  (`run_first_overflowed.log`). Fix: a path above $1 trillion stops trading. This changes only how large the top
  balances are, not any wiped-out or below-start count. The 120,000-trade ending balances for growing sizes are
  therefore meaningless as dollars; the 1/5/10-year columns are the useful ones.
- The 1/5/10-year snapshots and the steady-income check were added after the first run. They are descriptive and
  decide nothing.

## Decision

- No change to paper trading, the risk engine or the champion.
- The standing 120k projection gains scenario E: $25,000, 2% risk, floor guard (0% wiped out).
- Plain message to the owner: with $1,000 the only way never to be wiped out is not to trade futures with it.
