---
title: Cycle 002 - Baseline Strategies
type: method
tags: [experiment, cycle-002]
evidence_grade: C
status: experimental
available_from: 2026-12-18
sources:
  - reports/dashboard_data.json
related: []
testable_hypothesis: n/a
---
> **PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE** — Third-party, unverified ES one-minute bars (Hugging Face mirror), evaluated with MES contract economics as a PROXY. Preliminary evidence only.

## Setup
MES 1-minute bars 2020-11-18 to 2024-02-12 (319 tradable days). Research 191 days, holdout 127 days. Standard profile: $7 round trip, 1-bar entry and exit delay, stop-first on ambiguity, 3:1 minimum net reward-to-risk.

## Results (one contract per trade)
| Strategy | Split | Trades | Win rate | Net $ | Before costs $ | Payoff | Target hit | Max DD $ |
|---|---|---|---|---|---|---|---|---|
| trend_retest | research | 937 | 19.5% | -7,246.50 | -687.50 | 2.83 | 14.3% | 7,246.50 |
| retest_plain | research | 1195 | 19.4% | -9,321.25 | -956.25 | 2.83 | 14.4% | 9,416.25 |
| orb | research | 190 | 37.4% | -653.75 | 676.25 | 1.52 | 6.3% | 1,984.75 |
| vwap_reversion | research | 411 | 11.7% | -5,097.00 | -2,220.00 | 3.30 | 9.7% | 5,155.75 |
| failed_breakout | research | 816 | 18.1% | -8,397.00 | -2,685.00 | 2.68 | 13.8% | 8,397.00 |
| trend_pullback | research | 544 | 23.3% | -3,188.00 | 620.00 | 2.59 | 14.7% | 3,421.25 |
| all_combined | research | 1364 | 21.1% | -12,234.25 | -2,686.25 | 2.50 | 13.5% | 12,810.75 |
| trend_retest | holdout | 597 | 18.8% | -5,191.50 | -1,012.50 | 2.50 | 12.6% | 5,346.00 |
| retest_plain | holdout | 741 | 19.3% | -5,302.00 | -115.00 | 2.71 | 14.2% | 5,489.25 |
| orb | holdout | 167 | 26.3% | -1,466.50 | -297.50 | 2.02 | 7.8% | 1,957.75 |
| vwap_reversion | holdout | 236 | 17.8% | -1,282.00 | 370.00 | 3.20 | 16.1% | 1,432.00 |
| failed_breakout | holdout | 524 | 20.0% | -2,523.00 | 1,145.00 | 3.01 | 15.6% | 3,045.00 |
| trend_pullback | holdout | 370 | 23.2% | -2,507.50 | 82.50 | 2.29 | 12.7% | 2,682.50 |
| all_combined | holdout | 873 | 20.5% | -5,962.25 | 148.75 | 2.66 | 13.7% | 6,101.25 |

## Champion
**NO-TRADE** (provisional). No strategy had positive net expectancy on the research set that survived removing its three best days under the standard profile ($7 round trip, 1-bar delay). Doing nothing is the pre-registered champion in that case.

## Hypotheses
- **H1 — not supported.** Each baseline strategy has positive net expectancy on the research set ($7, 1-bar delay). *Evidence:* 0 of 6 strategies positive: none. trend_retest $-7.7337/trade; retest_plain $-7.8002/trade; orb $-3.4408/trade; vwap_reversion $-12.4015/trade; failed_breakout $-10.2904/trade; trend_pullback $-5.8603/trade
- **H2 — inconclusive.** The 30-minute trend filter improves the breakout-retest. *Evidence:* Mean R with trend agreement -0.281 (n=2109) vs without -0.397 (n=276); per-day difference -0.014 with 95% day-block interval [-0.18, 0.154].
- **H3 — not supported.** Profit declines monotonically with entry delay 0 → 1 → 2 bars. *Evidence:* trend_retest: [-5896.75, -7246.5, -4498.0]; retest_plain: [-8996.5, -9321.25, -7552.75]; orb: [-174.25, -653.75, -82.25]; vwap_reversion: [-6057.0, -5097.0, -4235.5]; failed_breakout: [-10110.75, -8397.0, -6400.25]; trend_pullback: [-4854.25, -3188.0, -1853.5]. Monotone for 0 of 6.
- **H4 — not supported.** Realised payoff is far below the planned 3:1 because most trades end in time/session exits. *Evidence:* All strategies combined: planned RR 3.07, realised payoff 2.5, target hit rate 0.135, time/session exits 119 of 1364. The payoff part does not hold; the 'most trades end in time exits' part does not hold.
- **H5 — not supported.** A walk-forward trade-quality model has detectable skill on research-set candidates. *Evidence:* no detectable skill: AUC 0.537 CI [0.51, 0.564], Brier skill -0.004, n tested 4890.
- **H6 — supported.** Gating trades with that model improves total R out of fold. *Evidence:* gate improvement distinguishable from zero (total R and selection effect both above zero)
