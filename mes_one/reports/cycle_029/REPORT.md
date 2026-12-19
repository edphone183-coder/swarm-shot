# Cycle 029 — One month of trading with $1,000 at about 20 trades a day

Registered before running: `research/PREREGISTRATION_cycle_029.md` (commit `9308c66`). Raw numbers: `results.json`.

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only, on real NQ 1-minute history (not resampled).
Cycle 028 found no version that works, so as registered the rule is the cycle 026 one-minute RSI(2) rule (about 21
trades a day, 60% wins before costs). One MNQ contract per trade. A fresh $1,000 at the start of each of the 55
calendar months from 2021-01 to 2025-07. Trading stops for the month once the account is below $100 ("blown";
assumed day margin $100 per micro contract, a placeholder).

## Results

| | Realistic cost ($2.88) | Official cost ($7) |
|---|---:|---:|
| Months simulated | 55 | 55 |
| Months that ended above $1,000 | **0 of 55 (0%)** | **0 of 55 (0%)** |
| Months the account was blown | **43 of 55 (78%)** | **55 of 55 (100%)** |
| Median balance at month end | $93 | $87 |
| 10th / 90th percentile at month end | $65 / $636 | $63 / $97 |
| Best month's ending balance | $973 | $99 |
| Win rate per trade | 56.8% | 48.0% |
| Average day | −$54 | −$131 |
| Worst / best day | −$904 / +$411 | −$648 / +$310 |

(Trades per day averaged 14.9 and 6.6 over the whole month only because blown accounts stop trading; while trading
it is about 21 a day.)

## Daily main rule with $1,000

It cannot trade: one micro contract held overnight needs about $2,500 of margin (placeholder), and its risk per
trade ($493–$1,513 at today's prices, cycle 025) is half the account or more.

## What it means

With $1,000 and 20 trades a day, this rule would have lost money in every one of the 55 real months, and wiped the
account in most of them. The win rate was above 50%, and it still lost, because costs are larger than the average
move. Nothing in this project can turn $1,000 into $30,000 a month; this simulation shows how fast a high-frequency
attempt loses instead.
