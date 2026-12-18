---
title: Cycle 001 - Baseline Strategies
type: method
tags: [experiment, cycle-001]
evidence_grade: C
status: experimental
available_from: 2026-12-18
sources:
  - reports/dashboard_data.json
related: []
testable_hypothesis: n/a
---
> **PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE** — Third-party, unverified (GitHub mirror of TopstepX/ProjectX data). Preliminary evidence only.

## Setup
MES 1-minute bars 2026-01-20 to 2026-04-15 (59 tradable days). Research 35 days, holdout 23 days. Standard profile: $7 round trip, 1-bar entry and exit delay, stop-first on ambiguity, 3:1 minimum net reward-to-risk.

## Results (one contract per trade)
| Strategy | Split | Trades | Win rate | Net $ | Before costs $ | Payoff | Target hit | Max DD $ |
|---|---|---|---|---|---|---|---|---|
| trend_retest | research | 214 | 16.8% | -3,150.50 | -1,652.50 | 2.77 | 13.6% | 3,472.50 |
| retest_plain | research | 250 | 22.0% | -1,662.50 | 87.50 | 2.76 | 16.8% | 2,098.25 |
| orb | research | 19 | 47.4% | -69.25 | 63.75 | 1.01 | 10.5% | 390.00 |
| vwap_reversion | research | 92 | 13.0% | -1,021.50 | -377.50 | 3.57 | 9.8% | 1,212.50 |
| failed_breakout | research | 179 | 16.8% | -2,470.50 | -1,217.50 | 2.67 | 14.0% | 2,723.50 |
| trend_pullback | research | 101 | 24.8% | -19.50 | 687.50 | 3.02 | 15.8% | 560.75 |
| all_combined | research | 314 | 22.9% | -1,996.75 | 201.25 | 2.68 | 17.2% | 2,587.50 |
| trend_retest | holdout | 124 | 23.4% | -728.00 | 140.00 | 2.65 | 18.5% | 1,323.25 |
| retest_plain | holdout | 176 | 20.5% | -1,489.50 | -257.50 | 2.82 | 17.0% | 2,029.50 |
| orb | holdout | 15 | 46.7% | 368.75 | 473.75 | 1.89 | 13.3% | 326.75 |
| vwap_reversion | holdout | 55 | 12.7% | -421.25 | -36.25 | 4.62 | 10.9% | 645.00 |
| failed_breakout | holdout | 101 | 24.8% | 88.00 | 795.00 | 3.14 | 19.8% | 550.25 |
| trend_pullback | holdout | 67 | 26.9% | 143.50 | 612.50 | 2.92 | 17.9% | 706.75 |
| all_combined | holdout | 201 | 23.4% | -617.00 | 790.00 | 2.95 | 16.9% | 1,344.75 |

## Champion
**NO-TRADE** (provisional). No strategy had positive net expectancy on the research set that survived removing its three best days under the standard profile ($7 round trip, 1-bar delay). Doing nothing is the pre-registered champion in that case.

## Hypotheses
- **H1 — not supported.** Each baseline strategy has positive net expectancy on the research set ($7, 1-bar delay). *Evidence:* 0 of 6 strategies positive: none. trend_retest $-14.722/trade; retest_plain $-6.65/trade; orb $-3.6447/trade; vwap_reversion $-11.1033/trade; failed_breakout $-13.8017/trade; trend_pullback $-0.1931/trade
- **H2 — inconclusive.** The 30-minute trend filter improves the breakout-retest. *Evidence:* Mean R with trend agreement -0.256 (n=463) vs without -0.339 (n=60); per-day difference -0.132 with 95% day-block interval [-0.489, 0.213].
- **H3 — inconclusive.** Profit declines monotonically with entry delay 0 → 1 → 2 bars. *Evidence:* trend_retest: [-2990.0, -3150.5, -2239.75]; retest_plain: [-2102.5, -1662.5, -2416.5]; orb: [902.5, -69.25, -119.25]; vwap_reversion: [-717.75, -1021.5, -956.5]; failed_breakout: [-3005.5, -2470.5, -2487.25]; trend_pullback: [-468.25, -19.5, 490.0]. Monotone for 1 of 6.
- **H4 — not supported.** Realised payoff is far below the planned 3:1 because most trades end in time/session exits. *Evidence:* All strategies combined: planned RR 3.15, realised payoff 2.68, target hit rate 0.172, time/session exits 24 of 314. The payoff part does not hold; the 'most trades end in time exits' part does not hold.
- **H5 — not supported.** A walk-forward trade-quality model has detectable skill on research-set candidates. *Evidence:* no detectable skill: AUC 0.576 CI [0.466, 0.682], Brier skill -0.006, n tested 648.
- **H6 — not supported.** Gating trades with that model improves total R out of fold. *Evidence:* total-R improvement distinguishable from zero, but only because a losing book was traded less: selection effect not distinguishable from zero
