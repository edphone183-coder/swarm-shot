# Audit of user-supplied benchmark numbers (V128 / V131 / V132)

**Status of every benchmark number in this document: SUPPLIED, NOT REPRODUCED.**

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE**

Every benchmark figure was supplied by the user from a previous system that cannot be accessed or re-run. Nothing below is a result produced or verified by MES One. The audit asks one question only: *if these numbers are taken at face value, what do they and the stated targets mathematically imply?* It does not confirm that the previous system worked, and it does not show that it did not.

Supplied context: $7.00 round-trip cost per trade, about 800 historical sessions re-used across about 132 model versions, a realised payoff ratio that was 'sometimes only about 1.41' despite a planned 3:1, and a target of a 75% win rate at 3:1 growing $10,000 into $500,000 over 120,000 trades. Audit date: 2026-12-18.

## Summary in plain words

1. Arithmetic: the supplied figures are internally consistent (wins never exceed trades; every net figure plus $7 per trade is a whole number of MES ticks at one contract). Consistency is not verification: the numbers remain supplied, not reproduced.
2. Win rates are 52.0% to 58.0%, nowhere near the 75% target; the highest 95% upper bound among the nine rows is 63.8%.
3. The V128 vs V132 win-rate gap at delay 1 (57.58% vs 57.98%) has z = 0.09, p = 0.93: no detectable difference. About 233,816 independent trades per version would be needed to detect a gap that small.
4. Taken alone and under the stated approximation, each row's profit looks statistically positive (naive t between 3.8 and 5.9). After allowing for the search over many versions the answer depends on assumptions that cannot be checked. Number of the 9 rows that keep a deflated-Sharpe probability of at least 95%: under the most favourable assumption about trade variability, 7 if exactly 132 independent versions were tried, 2 if 1,000 and 1 if 10,000; if real per-trade variability is 1.5x the theoretical minimum, 0, 0 and 0. In plain words: the supplied results are not obviously luck, and they are not established either. The evidence that survives is suggestive at best and rests on favourable assumptions; it is a reason to test on unseen data, not proof of an edge.
5. Delay: each minute of entry delay removed on average 11% of the delay-0 profit (rough half-life 5-6 minutes, from three points only). If the edge is real it is short-lived and sensitive to execution speed and slippage.
6. Targets: a 3:1 bracket breaks even at a 25% win rate, and with no edge it wins 25% of the time. A true 75% win rate at a realised 3:1 would be +2R per trade; the equity goal ($10k to $500k in 120,000 trades) needs only 0.00326% per trade. The win-rate target implies growth roughly 153 to 1,186 times faster than the money target needs (for 0.25% to 2% risk per trade): the two halves of the target do not describe the same system.
7. A win rate alone (58%, 75% or any other) says nothing about profit. At 58% the breakeven payoff is 0.72; below that a 58% bot loses money, above it it makes money. With 100,000 trades the 58% figure is measured to about +/-0.3 points, so more trades will not move it: it is that system's hit rate, not a stage on the way to 75%.
8. 120,000 genuine out-of-sample trades are not reachable at the supplied frequency: at 0.29 trades per session it takes about 413,793 sessions (~1,642 years); MES has existed for about 7.6 years. Telling 58% from 75% needs only about 62 independent trades; telling 58% from 60% needs about 4,759.

## (a) Do the numbers add up?

| Run | Trades | Wins | Win rate | Net | Net / trade | Trades / session | Marked DD | Costs as share of gross |
|---|---|---|---|---|---|---|---|---|
| V128 delay0 | 236 | 127 | 53.81% | $4,231.75 | $17.93 | 0.295 | $352.75 | 28% |
| V128 delay1 | 231 | 133 | 57.58% | $3,984.25 | $17.25 | 0.289 | $301.75 | 29% |
| V128 delay2 | 224 | 127 | 56.70% | $3,194.50 | $14.26 | 0.280 | $340.25 | 33% |
| V131 delay0 | 329 | 171 | 51.98% | $4,530.75 | $13.77 | 0.411 | $452.75 | 34% |
| V131 delay1 | 322 | 177 | 54.97% | $4,158.50 | $12.91 | 0.403 | $389.00 | 35% |
| V131 delay2 | 313 | 171 | 54.63% | $3,612.75 | $11.54 | 0.391 | $407.00 | 38% |
| V132 delay0 | 313 | 169 | 53.99% | $5,067.75 | $16.19 | 0.391 | $452.75 | 30% |
| V132 delay1 | 307 | 178 | 57.98% | $4,767.25 | $15.53 | 0.384 | $358.75 | 31% |
| V132 delay2 | 296 | 166 | 56.08% | $3,995.50 | $13.50 | 0.370 | $407.00 | 34% |

- Wins never exceed trades: **yes**.
- The win rates quoted alongside the numbers (57.58% and 57.98%) are the delay-1 rows of V128 and V132 and recompute correctly: **yes**.
- Net plus $7 per trade is a whole number of $1.25 ticks in every row: **yes** (consistent with one MES contract per trade; this is a plausibility check, not proof).
- Trades per session range from 0.28 to 0.41 (the quoted 0.29 matches V128).
- Costs take between 28% and 38% of the gross profit.

Two things worth knowing about, neither of which is an arithmetic error:

- In all three versions the one-minute-delayed run has **more wins but less profit** than the undelayed run. So within these numbers, win rate and profit move in opposite directions. Why cannot be determined from the supplied figures.
- Some marked drawdowns are identical across versions (V131 delay0 = V132 delay0; V131 delay2 = V132 delay2), which suggests the versions share many of the same trades.

By the project's official rule (wins divided by 120,000) the best row scores 0.148%; every row is PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.

Assumptions:

- win = the supplied 'wins' count; trades = supplied completed trades
- sessions = 800 exactly (the user said 'about 800')
- the whole-tick check assumes ONE MES contract per trade, $7.00 round trip and $1.25 per tick

## (b) What the average win and loss would have to be

The supplied data give only totals. To say anything about reliability we need the size of a typical win and loss. Using the supplied payoff ratio of 1.41 and pretending every win is the same size and every loss is the same size (the 'two-point approximation'), the net-per-trade figure pins both down:

| Run | Win rate (95% range) | Implied avg win | Implied avg loss | Implied SD / trade | Naive t | DD in avg losses |
|---|---|---|---|---|---|---|
| V128 delay0 | 53.8% (47.4%-60.1%) | $85.15 | $60.39 | $72.56 | 3.80 | 5.8 |
| V128 delay1 | 57.6% (51.1%-63.8%) | $62.75 | $44.50 | $53.01 | 4.95 | 6.8 |
| V128 delay2 | 56.7% (50.1%-63.0%) | $54.88 | $38.92 | $46.48 | 4.59 | 8.7 |
| V131 delay0 | 52.0% (46.6%-57.3%) | $76.87 | $54.52 | $65.64 | 3.81 | 8.3 |
| V131 delay1 | 55.0% (49.5%-60.3%) | $56.07 | $39.77 | $47.68 | 4.86 | 9.8 |
| V131 delay2 | 54.6% (49.1%-60.1%) | $51.40 | $36.45 | $43.74 | 4.67 | 11.2 |
| V132 delay0 | 54.0% (48.5%-59.4%) | $75.78 | $53.75 | $64.56 | 4.44 | 8.4 |
| V132 delay1 | 58.0% (52.4%-63.4%) | $55.11 | $39.08 | $46.49 | 5.85 | 9.2 |
| V132 delay2 | 56.1% (50.4%-61.6%) | $54.14 | $38.40 | $45.92 | 5.06 | 10.6 |

How to read this: the 'naive t' measures how many standard errors the average profit sits above zero. Above about 2 is conventionally 'unlikely to be luck' **for a single test chosen in advance**. These values look comfortable, but (1) they are an upper bound, because real wins and losses vary in size, which raises the variability; (2) they treat trades as independent; and (3) they ignore that these versions were picked from many attempts, which section (d) addresses. The '95% range' is the Wilson interval for the win rate. The implied sizes differ a lot between rows of the same version because one payoff ratio (1.41) was applied to all of them; the real ratio almost certainly differed from run to run, which is one more reason to treat this table as an illustration of scale rather than a reconstruction.

Assumptions:

- payoff ratio 1.41 applies to every row (the user said it was 'sometimes' about 1.41; the payoff of these specific runs was not supplied)
- two-point approximation: all wins equal, all losses equal, no breakevens
- trades are independent (they are not: same sessions, sequential positions)
- the two-point distribution has the SMALLEST variance compatible with the win rate and the average win and loss, so the naive t-statistic is an upper bound under these assumptions

## (c) Is V132's win rate better than V128's?

At delay 1 the win rates are 57.58% (V128, 231 trades) and 57.98% (V132, 307 trades), a gap of 0.40%. With samples this small the sampling error of that gap is about 4.3% - roughly ten times the gap itself. The two-proportion test gives z = 0.09, p = 0.93: a difference this small or larger would appear 93% of the time between two identical systems. Across all nine same-delay pairs the smallest p-value is 0.45; none is close to significant.

Detecting a true gap of that size would take about **233,816 independent trades per version**. The versions also ran on the same sessions and share most trades, so they are not independent samples at all; the honest reading is that their win rates cannot be told apart.

Assumptions:

- pooled two-proportion z-test, two-sided, treating the two versions' trades as INDEPENDENT samples
- the versions were run on the same ~800 sessions and almost certainly share most trades; independence is therefore overstated and the comparison is even less informative than the p-value suggests (a paired analysis of the trades that differ would be required)

## (d) Allowing for the 132+ versions that were tried

When many versions are tested on the same data, the best one looks good partly by luck. If none of the versions had any real edge, the best t-statistic would still be expected to reach:

| Independent versions tried | Best t-statistic expected from luck alone |
|---|---|
| 132 | 2.63 |
| 1,000 | 3.26 |
| 10,000 | 3.86 |

The 'deflated Sharpe' probability below is the chance that the true edge is positive after subtracting that luck allowance. 95% is the conventional bar; 50% means a coin flip. The first three columns use the most favourable variability assumption; the last three assume real per-trade variability is 1.5 times larger.

| Run | Naive t | 132 trials | 1,000 trials | 10,000 trials | 132 trials (1.5x SD) | 1,000 trials (1.5x SD) | 10,000 trials (1.5x SD) |
|---|---|---|---|---|---|---|---|
| V128 delay0 | 3.80 | 87% | 70% | 47% | 46% | 23% | 9% |
| V128 delay1 | 4.95 | 99% | 95% | 85% | 74% | 51% | 29% |
| V128 delay2 | 4.59 | 97% | 90% | 76% | 66% | 42% | 21% |
| V131 delay0 | 3.81 | 88% | 71% | 48% | 46% | 24% | 9% |
| V131 delay1 | 4.86 | 98% | 94% | 83% | 73% | 49% | 27% |
| V131 delay2 | 4.67 | 98% | 92% | 78% | 68% | 44% | 23% |
| V132 delay0 | 4.44 | 96% | 88% | 71% | 63% | 38% | 18% |
| V132 delay1 | 5.85 | 100% | 99% | 97% | 89% | 74% | 51% |
| V132 delay2 | 5.06 | 99% | 96% | 87% | 77% | 54% | 31% |

**How much evidence survives:** Taken alone and under the stated approximation, each row's profit looks statistically positive (naive t between 3.8 and 5.9). After allowing for the search over many versions the answer depends on assumptions that cannot be checked. Number of the 9 rows that keep a deflated-Sharpe probability of at least 95%: under the most favourable assumption about trade variability, 7 if exactly 132 independent versions were tried, 2 if 1,000 and 1 if 10,000; if real per-trade variability is 1.5x the theoretical minimum, 0, 0 and 0. In plain words: the supplied results are not obviously luck, and they are not established either. The evidence that survives is suggestive at best and rests on favourable assumptions; it is a reason to test on unseen data, not proof of an edge.

Why a range of trial counts: 132 named versions is the minimum number of attempts. The versions are related to each other, which makes the effective number smaller; every threshold, filter and parameter that was adjusted along the way without being given a version number makes it larger. The true figure cannot be recovered from the supplied numbers. This adjustment also only deals with luck in selection; it cannot detect a backtest that used information it should not have had or assumed fills it could not have got.

Assumptions:

- the t-statistics come from the two-point approximation at payoff 1.41 (an upper bound, see section b)
- expected maximum of N INDEPENDENT standard-normal t-statistics, Bailey & Lopez de Prado approximation (1-g) Phi^-1(1-1/N) + g Phi^-1(1-1/(N e)), g = Euler-Mascheroni constant
- deflated Sharpe uses the per-trade Sharpe, n = trades, and a cross-trial Sharpe variance of 1/(n-1) (the value expected if every version had zero true edge); the real dispersion across the ~132 versions was not supplied
- the true number of configurations ever tried is unknown: 132 named versions is a floor for the number of attempts but the versions are correlated (fewer effective trials) while unrecorded parameter choices add trials -- hence a range of 132 / 1,000 / 10,000
- sd inflation 1.25 / 1.5 = per-trade standard deviation that much larger than the two-point minimum (wins and losses of varying size); skew 0, kurtosis 3 assumed for those cases
- none of this can detect look-ahead, unrealistic fills or accounting errors in the inaccessible system

## (e) What the entry-delay results say

| Version | Net at delay 0 / 1 / 2 min | Lost in 1st minute | Lost in 2nd minute | Average per minute | Rough half-life | One extra tick of slippage |
|---|---|---|---|---|---|---|
| V128 | $4,231.75 / $3,984.25 / $3,194.50 | 5.8% | 18.7% | 12.3% | 4.9 min | -7% of net/trade |
| V131 | $4,530.75 / $4,158.50 / $3,612.75 | 8.2% | 12.0% | 10.1% | 6.1 min | -9% of net/trade |
| V132 | $5,067.75 / $4,767.25 / $3,995.50 | 5.9% | 15.2% | 10.6% | 5.8 min | -8% of net/trade |

Each minute of delay cost on average about **11% of the delay-0 profit**, and in every version the second minute cost more than the first. If the decay continued at the same proportional rate, half the profit would be gone after roughly 5 to 6 minutes. That is an extrapolation from three points, not a measurement. What it implies, if the edge is real: the signal is short-lived, results depend heavily on getting filled in the first minute at the assumed price, and the average net profit per trade (about 14 ticks) leaves limited room for extra slippage.

Assumptions:

- 'delay N' = N one-minute bars of extra entry delay (as described by the user)
- half-life: profit(d) = profit(0) * exp(-lambda d) fitted through the delay-0 and delay-2 points only
- three points cannot establish the shape of the decay; the half-life and the zero-profit delay are rough extrapolations, not measurements
- delay also removes trades (fewer completed trades at longer delay), so part of the loss is missed trades rather than worse prices

## (f) The mathematics of the targets

**Breakeven.** With average win = R times average loss, a system breaks even when its win rate is 1 / (1 + R). For R = 3 that is 25%; for R = 1.41 it is 41.5%.

**No-edge baseline.** For a driftless random walk (a fair game) the chance of gaining +aR before losing -bR is b / (a + b) = 1/4 for a = 3, b = 1: a 3:1 bracket with no edge wins 25% of the time and earns exactly nothing before costs. A 3:1 bracket therefore starts from 25%, not 50%. Every percentage point above 25% (at a genuinely realised 3:1, after costs) is edge.

**What 75% at 3:1 would mean.** Expectancy = 0.75 x 3 - 0.25 x 1 = +2R per trade: on average every trade would earn twice the amount risked. Compare that with what the money goal needs:

- $10,000 to $500,000 is a 50-fold increase. Over 120,000 trades that needs (500000/10000)^(1/120000) - 1 = **0.00326% per trade**.
- Risking 0.25% of the account per trade, a real 75% / 3:1 system would grow 0.499% per trade - about 153 times the required rate - and reach the goal in about 786 trades, not 120,000.
- Risking 0.50% of the account per trade, a real 75% / 3:1 system would grow 0.996% per trade - about 304 times the required rate - and reach the goal in about 395 trades, not 120,000.
- Risking 1.00% of the account per trade, a real 75% / 3:1 system would grow 1.985% per trade - about 603 times the required rate - and reach the goal in about 199 trades, not 120,000.
- Risking 2.00% of the account per trade, a real 75% / 3:1 system would grow 3.941% per trade - about 1,186 times the required rate - and reach the goal in about 101 trades, not 120,000.

Turned around: at 1% risk per trade the money goal over 120,000 trades needs a win rate of only about **25.46% at a true 3:1** (breakeven is 25%), or about 41.92% at a payoff of 1.41 (breakeven 41.49%). The 75% win-rate target and the $500,000 target are not the same goal: the first is far more demanding than the second. A sustained 75% hit rate on true 3:1 brackets would be an extraordinary result; if a simulation ever shows it, the first assumption should be an error in the simulation until unseen data confirms it.

**Breakeven at a payoff of 1.41 after costs.** If the 1.41 ratio was measured on net results (after the $7), breakeven is 41.5%. If it was measured before costs, the $7 shrinks each win and enlarges each loss; with the trade sizes implied by the supplied rows, breakeven then lies between 45.0% and 46.6%. Which reading applies was not supplied. Either way the supplied win rates (52-58%) are above breakeven, which is simply another way of saying the supplied nets are positive.

**Win rate and payoff only mean something together.** Expected profit per trade, in units of the average loss, for each combination (negative = losing system):

| Win rate | Payoff 0.5 | Payoff 0.724 | Payoff 1 | Payoff 1.41 | Payoff 2 | Payoff 3 |
|---|---|---|---|---|---|---|
| 25.0% | -0.62 | -0.57 | -0.50 | -0.40 | -0.25 | +0.00 |
| 30.0% | -0.55 | -0.48 | -0.40 | -0.28 | -0.10 | +0.20 |
| 40.0% | -0.40 | -0.31 | -0.20 | -0.04 | +0.20 | +0.60 |
| 41.5% | -0.38 | -0.28 | -0.17 | -0.00 | +0.24 | +0.66 |
| 50.0% | -0.25 | -0.14 | +0.00 | +0.20 | +0.50 | +1.00 |
| 55.0% | -0.17 | -0.05 | +0.10 | +0.33 | +0.65 | +1.20 |
| 58.0% | -0.13 | -0.00 | +0.16 | +0.40 | +0.74 | +1.32 |
| 60.0% | -0.10 | +0.03 | +0.20 | +0.45 | +0.80 | +1.40 |
| 75.0% | +0.12 | +0.29 | +0.50 | +0.81 | +1.25 | +2.00 |

The same relationship the other way round - the payoff ratio a system needs at each win rate to achieve a given expectancy (again in units of the average loss):

| Win rate | To break even | For +0.1 | For +0.25 | For +0.5 | For +1 | For +2 |
|---|---|---|---|---|---|---|
| 30% | 2.33 | 2.67 | 3.17 | 4.00 | 5.67 | 9.00 |
| 40% | 1.50 | 1.75 | 2.12 | 2.75 | 4.00 | 6.50 |
| 50% | 1.00 | 1.20 | 1.50 | 2.00 | 3.00 | 5.00 |
| 58% | 0.72 | 0.90 | 1.16 | 1.59 | 2.45 | 4.17 |
| 60% | 0.67 | 0.83 | 1.08 | 1.50 | 2.33 | 4.00 |
| 75% | 0.33 | 0.47 | 0.67 | 1.00 | 1.67 | 3.00 |

**The bot that is 'stuck at 58% after 100k trades'** (supplied, not reproduced). After 100,000 trades a 58% win rate is known to within about 57.7%-58.3%. It is not 'stuck': that is the system's hit rate, and more trades will only confirm it. Whether 58% is good or bad depends entirely on the payoff: it loses money below a payoff of 0.72, earns +0.40 average losses per trade at 1.41, and would earn +1.32 at a true 3:1. The last figure would itself be exceptional, so a 58% win rate reported together with 3:1 brackets deserves a check of what the realised payoff actually was. Without the payoff, the costs and whether those trades were on unseen data, the number cannot be judged.

Assumptions:

- growth figures use ideal fractional sizing (risking exactly the stated fraction of current equity on every trade, every win exactly +3R and every loss exactly -1R after costs); real accounts trade whole contracts with position limits, which slows growth
- payoff grids are pure algebra and assume nothing about any market

## (g) Can 120,000 genuine out-of-sample trades be collected?

| Trade frequency | Trades / session | Sessions needed | Years needed |
|---|---|---|---|
| quoted 0.29 | 0.290 | 413,793 | 1,642 |
| lowest supplied | 0.280 | 428,571 | 1,701 |
| highest supplied | 0.411 | 291,793 | 1,158 |

MES futures have only existed since 2019-05-06 (known fact to verify against CME): about 1,989 weekdays, 7.6 years, as of 2026-12-18. At 0.29 trades per session the entire history of the contract would yield about 577 trades, 0.48% of 120,000.

Frequency needed to reach 120,000 trades within a given time:

| Years | Trades / session | Average minutes between entries (09:30-16:00 only) | (23-hour session) |
|---|---|---|---|
| 1 | 476.2 | 0.8 | 2.9 |
| 2 | 238.1 | 1.6 | 5.8 |
| 5 | 95.2 | 4.1 | 14.5 |
| 10 | 47.6 | 8.2 | 29.0 |
| 7.6 (all MES history to date) | 62.5 | 6.2 | 22.1 |

A strategy trading that often is a different strategy from the one in the supplied numbers (which trades about once every three sessions), and costs scale with it: 120,000 round trips at $7 on one contract cost $840,000.00, more than the $490,000.00 profit target itself. Simulated or bootstrapped paths can produce 120,000 trade *events*, but they re-use the same historical trades and are not 120,000 independent observations.

Assumptions:

- 252 sessions per year
- weekdays since launch are counted without removing exchange holidays (slightly too many)
- one position at a time; 'minutes between trades' is the average spacing of entries
- cost figure assumes ONE contract per trade at the supplied $7.00 round trip

## (h) How many trades does it take to tell win rates apart?

| Question | Power | Trades needed (one system vs a fixed value) | Trades per system (two systems compared) |
|---|---|---|---|
| 58% vs 75% | 80% | 62 | 120 |
| 58% vs 75% | 95% | 98 | 198 |
| 58% vs 60% | 80% | 4,759 | 9,493 |
| 58% vs 60% | 95% | 7,861 | 15,715 |

'Power' is the chance of detecting the difference if it is real; all rows use 5% significance. A 75% system is so different from a 58% system that 62 to 198 independent trades settle the question; 120,000 are not needed for that. The supplied rows already do it: the highest upper bound on any supplied win rate is 63.8%, so none of these versions was a 75% system on this data. Small improvements are another matter - separating 58% from 60% takes thousands of independent trades, more than the supplied frequency could produce in the lifetime of the contract.

Assumptions:

- one-sample: is ONE system's true win rate the first value or the second? normal approximation
- two-sample: comparing TWO independent systems, equal numbers of trades each
- significance 5% two-sided; power 80% and 95% both shown
- INDEPENDENT trades; clustered or overlapping trades need more

## What this audit cannot tell you

- Whether the previous system's backtest was free of look-ahead, used realistic fills, or counted costs correctly. None of its code, trades or data were available.
- Whether the supplied figures were in-sample (chosen on the same sessions they are reported on). With ~132 versions developed on ~800 sessions, at least part of each figure is selection.
- Whether an edge exists. The numbers are consistent with a modest real edge and also with a well-searched absence of one. Only trades on data that played no part in building the system can separate those.
