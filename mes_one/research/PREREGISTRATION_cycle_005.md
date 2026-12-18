# Pre-registration — Cycle 005: one rule, sharpened on seen data, then examined once on sealed data

Written 2026-12-18. The owner has allowed two more runs and left the choice of what to do to the researcher.

## Part A (run 1) — choose a version on data already seen

Written before any of the four versions below has been simulated.

**Rule:** noise-band momentum in New York hours only (09:30–16:00 New York time), as coded in cycle 004. Take
every signal, one position at a time, **3:1 after costs**, $7 round trip, one-bar delay, one contract.

**Why this rule:** it was the only arm of six that made money after costs on NQ 2015–2021 in cycle 004
(+$3,446.50, 775 trades). It lost $521.00 on ES (153 trades). It was picked after the fact.

**Known weakness to work on:** trades planned at 3:1 realised about 1.5, because positions were closed after four
hours or at the session end before reaching the target.

**Four versions (2 × 2), nothing else is varied:**

| | Stop: further of band edge and VWAP (cycle 004) | Stop: nearer of the two (as published) |
|---|---|---|
| Closed after 240 bars at the latest (cycle 004) | A (baseline) | C |
| No time limit; closed only by stop, target or session end | B | D |

Data: NQ 2015–2021 (MNQ economics) and ES unsealed (MES economics), both already seen. First 60 tradable days
skipped so the figures are comparable with cycle 004.

**Selection rule, fixed now:** choose the version with the highest net profit on NQ **provided** its net profit
on ES is also higher than baseline A's. If no version meets both, keep A. Ties go to the version closer to A.

This step is tuning on seen data. Its figures are not evidence of an edge and will not be reported as one.

## Part B (run 2) — the examination on sealed data

Written after Part A and **before the sealed data has been loaded by any code**.

### Part A outcome (seen data, tuning, not evidence)

| Version | NQ trades | NQ win rate | NQ net | ES trades | ES win rate | ES net |
|---|---|---|---|---|---|---|
| A baseline | 1,264 | 38.8% | +$2,037.00 | 220 | 35.9% | +$523.75 |
| **B no time limit** | 1,261 | 37.6% | **+$3,841.50** | 215 | 34.0% | **+$693.75** |
| C nearer stop | 819 | 33.9% | +$1,428.00 | 192 | 29.7% | −$87.75 |
| D nearer stop, no time limit | 819 | 33.0% | +$3,059.00 | 191 | 28.8% | −$89.50 |

**Chosen by the fixed rule: B.** Its daily result on NQ is +$2.31 (−1.21 to +5.84): not distinguishable from
zero. Four of its seven NQ years lost money; the gains came in 2018, 2020 and 2021.

These counts differ from cycle 004's 775 and 153 because there the rule shared one position with five other
rule-and-session arms; here it trades alone.

### The examination

**Data:** NQ one-minute, 2022-01-01 to the end of the file (2025-07), MNQ economics. Never loaded by any code in
this project. Bars from 2021 are used only to warm up the 14-session band. The ES vault stays sealed.

**Primary — the frozen rule.** Version B exactly as coded at this commit: noise-band momentum, New York hours,
stop at the further of band edge and VWAP, **3:1 after costs**, no time limit, closed at the latest five minutes
before the session ends, every signal, one position at a time, one contract, $7 round trip, one-bar delay.

**Verdict, fixed now, on the primary run only:**

- **CONFIRMED** — daily net profit has a day-block 95% interval wholly above zero.
- **ENCOURAGING, NOT PROVEN** — net profit above zero, interval includes zero.
- **FAILED** — net profit zero or below.

*Prediction: more likely positive than not (about 55%); CONFIRMED is unlikely (about 15%). Secondary sources
report that this published effect weakened from 2024.*

**Secondary — the learner.** The cycle 004 learner (profit-first, scold ×2, all six rule-and-session arms, news
inputs, 3:1) learns from 2015 onward in time order and keeps learning through the sealed years. Reported for
2022 onward. It does not change the verdict.

**Also reported:** win rate with interval, average win and loss, realised payoff, drawdown, result by year, best
and worst day, result without the three best days, the same trades at $4.50, $9.50 and $12 costs, and an
independent re-derivation of every trade.

**After this run the NQ sealed data is spent.** Whatever the verdict, it cannot be used as unseen data again.
No setting will be changed and the run will not be repeated with different settings.
