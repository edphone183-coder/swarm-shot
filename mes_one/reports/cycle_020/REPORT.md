# Cycle 020 — built to hold up on unseen data: robust rule ensemble and a walk-forward model

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only. Registered before running:
`research/PREREGISTRATION_cycle_020.md` (commit `d3aaec9`). Runner `mesone/pipeline/run_generalize.py`; numbers
`results.json`; log `run.log`. Daily QQQ→MNQ and SPY→MES, 3:1 after $7, long and short, one contract.

| Market | Method | Years | Trades | Win % | Net | Sum of R | Worst drawdown (R) | p | Main rule, same years: net / sum R / drawdown R |
|---|---|---|---|---|---|---|---|---|---|
| QQQ | robust ensemble (28 rules) | 2014-05 → 2024-01 | 246 | 26.0 | −$4,968 | −15.7 | 29.3 | 0.72 | +$14,688 / +50.7 / 14.9 |
| SPY | robust ensemble (28 rules) | 2011-12 → 2019-11 | 176 | 27.3 | +$360 | −18.6 | 31.2 | 0.81 | +$1,468 / +3.2 / 33.3 |
| QQQ | walk-forward model | 2008 → 2024-01 | 349 | 30.9 | +$824 | +23.4 | 31.9 | 0.23 | +$14,646 / +40.2 / 39.5 |
| SPY | walk-forward model | 2008 → 2019-11 | 219 | 32.4 | +$5,658 | +22.8 | 19.5 | 0.18 | +$2,006 / +9.7 / 39.2 |

## Verdict

- **Robust ensemble: FAILED.** 28 of about 58,000 candidate rules made money in every third of the search years on
  both markets. Together they still lost on the later years (QQQ −$4,968). Consistency in the past did not carry forward.
- **Walk-forward model: FAILED** the significance bar (p = 0.23 and 0.18; needed < 0.025), though it made money on
  both markets with every trade out of sample, and on SPY it did better than the main rule (sum of R 22.8 vs 9.7,
  half the drawdown). On QQQ it made far less than the main rule. Recorded as the most promising lead of cycles
  015–020; it is not added to paper trading because it did not pass.

## Champion

Unchanged: NO-TRADE remains the champion; the paper-traded main version stays C_calm 3:1.

## Stress check of the main paper rule (C_calm), all history (seen data)

- On the 10 worst daily moves of QQQ (1999–2024) and of SPY (2000–2019) the rule held no position: its uptrend and
  calm-market filters kept it out.
- Stops are not guaranteed: 22 (QQQ) and 25 (SPY) trades ended with the market opening through the stop. Worst
  single trade: −3.0R (2011-03-15, the week of the Japan earthquake), i.e. three times the planned risk. 9 and 11
  trades lost more than 1.2R. Risk limits must allow for a loss of about 3× the planned risk on one trade.
