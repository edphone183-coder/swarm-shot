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

To be completed, with the chosen version named, **after** Part A and **before** the sealed data is loaded.
