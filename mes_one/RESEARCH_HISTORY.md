# Research history

Every significant experiment is recorded here, including the ones that failed. Entries are never removed.

---

## Cycle 001 — 2026-12-18 — "Is there any edge at all in textbook intraday setups at 3:1 net?"

**Pre-registration:** `research/PREREGISTRATION_cycle_001.md`, written and committed (`77de527`) before any
real-data backtest was run.

**Data:** MES one-minute bars, 2026-01-20 to 2026-04-15, third-party and unverified
(`data/raw/topstepx_github/PROVENANCE.md`). 58 tradable days after excluding one short session, the first session
after the March contract roll, and two incomplete days.

**Split:** research 35 days (2026-01-20 to 2026-03-10), embargo 1 day, holdout 23 days (2026-03-12 to 2026-04-15).

**Standard profile:** $7 round trip, entry and exit delayed one bar, stop-first on ambiguous bars, targets fill only
when traded through by one tick, minimum 3:1 net reward-to-risk, regular trading hours only, flat by 15:55 ET.

### Experiment 1 — six baseline strategies, research set

| Strategy | Trades | Wins | Win rate | Net | Profit factor | Marked drawdown |
|---|---|---|---|---|---|---|
| trend_retest | 214 | 36 | 16.8% | −$3,150.50 | 0.56 | $3,586.75 |
| retest_plain | 250 | 55 | 22.0% | −$1,662.50 | 0.78 | $2,208.75 |
| orb | 19 | 9 | 47.4% | −$69.25 | 0.91 | $430.00 |
| vwap_reversion | 92 | 12 | 13.0% | −$1,021.50 | 0.54 | $1,212.50 |
| failed_breakout | 179 | 30 | 16.8% | −$2,470.50 | 0.54 | $2,801.50 |
| trend_pullback | 101 | 25 | 24.8% | −$19.50 | 0.99 | $678.50 |
| all six, one position at a time | 314 | 72 | 22.9% | −$1,996.75 | 0.80 | $2,709.25 |

**Outcome: failed.** No strategy was profitable after costs. Combined, the book made +$201.25 before costs and paid
$2,198 in costs.

### Experiment 2 — cost and delay matrix (research set, net profit, all six combined)

| Round-trip cost | No delay | One-bar delay | Two-bar delay |
|---|---|---|---|
| $4.50 | −$1,657.75 (367 trades) | −$1,612.00 (321) | −$332.00 (246) |
| $7.00 | −$2,067.00 (346) | −$1,996.75 (314) | −$1,063.50 (233) |
| $12.00 | −$3,690.00 (340) | −$2,535.00 (290) | −$2,944.75 (233) |

**Outcome:** negative in all nine cells. Losses shrink with delay mainly because fewer trades are taken, which is
what a strategy with no edge looks like. One apparent exception: `orb` made +$902.50 with no delay and −$69.25 with
a one-bar delay, on 19 to 25 trades. That is far too few to mean anything, and a zero-delay fill is not achievable.

### Experiment 3 — is there skill before costs?

Under a random walk, the chance of reaching a target before a stop is risk / (risk + reward). Observed target rate
on the research set: 17.2% against 19.2% expected with no skill (z = −0.89). Holdout: 16.9% against 19.2%
(z = −0.82). `trend_retest` was significantly *worse* than chance on research (z = −2.18).

**Outcome: no evidence of skill in either direction that survives the number of things tested.** 66
strategy/profile combinations were evaluated; luck alone would be expected to produce a best t-statistic near 2.4.

### Experiment 4 — trade-quality model (meta-labelling)

1,089 shadow-trade examples, 81 features, walk-forward by day with a one-day embargo, four splits.
Logistic model: AUC 0.576 (95% interval 0.466 to 0.682), Brier skill −0.006. Gradient boosting: AUC 0.467.

**Outcome: failed.** No detectable skill.

### Experiment 5 — gating trades with that model

Gated total −42.2R against ungated −132.0R. This looks like an improvement and is not one: the gate simply traded a
losing book less often. The test built for this (did the gate pick better trades than a random subset of the same
size?) gave an interval of −31.6R to +111.5R, which includes zero.

**Outcome: failed.** Recorded as a trap worth remembering (`DISCOVERIES.md`, D8).

### Experiment 6 — does the 30-minute trend filter help the retest?

Mean result with trend agreement −0.256R (463 trades), without −0.339R (60 trades). Interval for the per-day
difference: −0.49 to +0.21.

**Outcome: inconclusive.**

### Experiment 7 — same-bar stop/target ambiguity

Zero research trades were affected. A separate study on one-second data found 0.38% of 188,880 hypothetical brackets
touched both levels in one minute, with the stop first in 61 of 76 resolvable cases.

**Outcome:** the stop-first assumption costs almost nothing at these stop distances and is the right default.

### Experiment 8 — holdout, evaluated with frozen settings

| Strategy | Trades | Wins | Net |
|---|---|---|---|
| trend_retest | 124 | 29 | −$728.00 |
| retest_plain | 176 | 36 | −$1,489.50 |
| orb | 15 | 7 | +$368.75 |
| vwap_reversion | 55 | 7 | −$421.25 |
| failed_breakout | 101 | 25 | +$88.00 |
| trend_pullback | 67 | 18 | +$143.50 |
| all six, one position at a time | 201 | 47 | −$617.00 |

**Outcome:** consistent with no edge. Three strategies were slightly positive on 15 to 101 trades each; none of
them was selected in advance, so those are not out-of-sample confirmations of anything.

### Experiment 9 — Monte Carlo account simulation (resampled, not independent evidence)

One million 252-day account paths resampled in day blocks from the 101 research trades of `trend_pullback`
(0.5% risk per trade, up to 5 contracts). Probability of reaching $500,000: 0. Probability of ruin: 0. Probability
of a 25% drawdown: 0.90. Median ending equity $6,646.50 from $10,000.

**Outcome:** resampling a book with no edge produces a slow bleed. These are one million rearrangements of 35 days,
not one million observations.

### Experiment 10 — audit of the supplied V128/V131/V132 figures

The supplied numbers are internally consistent. V128 and V132 are statistically indistinguishable (p = 0.93). After
allowing for roughly 132 versions tried on the same 800 sessions, the evidence is "suggestive, not established".
Details in `reports/benchmark_audit.md`.

### Champion decision

Pre-registered rule applied: **NO-TRADE**. Recorded in `checkpoints/model_registry.json` as provisional.

### Deviations and disclosures

- The cycle runner was executed five times with identical frozen settings: twice while debugging the runner itself
  (without the test suite), once as the first complete run, and twice more after fixing how the champion is written
  to the registry and rounding some report strings. Results are deterministic and identical across runs. No
  strategy, parameter, split or rule was changed after holdout numbers were first seen.
- `checkpoints/model_registry.json` from the earlier runs held a single "challenger registered" entry and no
  champion. It was removed once and regenerated by the next run with the same version identifier.
- Because the holdout has been looked at, it is spent. It cannot be used to choose anything in cycle 002.
- The simulator was changed during the cycle in response to the independent audit (F-01 and F-05). Both changes were
  made before the first complete run.
- The pre-registration listed days "with full RTH coverage" as tradable. The first session after the contract roll
  was also excluded; this was decided from the data-quality report before any backtest.

---

## Cycle 002 — 2026-12-18 — "Does cycle 001's no-edge result hold on seven times the data?"

**Pre-registration:** `research/PREREGISTRATION_cycle_002.md`, committed and pushed (`13daf40`) before any
strategy or model was run on the new data. The verdict logic (`mesone/pipeline/replication_verdicts.py`) was
committed with it.

**Data:** ES one-minute bars from a Hugging Face mirror, 2020-11-17 to 2024-07-19, evaluated with MES economics
as a proxy. Found after the owner approved access to additional data hosts. 425 tradable days.

**Split:** research 191 days (2020-11-18 to 2023-02-17), embargo 1, holdout 127 days (2023-02-22 to 2024-02-12),
**sealed vault 106 days (2024-02-13 to 2024-07-19), not loaded.**

**Procedure:** cycle 001's runner, unchanged apart from the data source.

### Experiment 11 — the six frozen strategies on new data

Research (trades / wins / net): trend_retest 937 / 183 / −$7,246.50; retest_plain 1,195 / 232 / −$9,321.25;
orb 190 / 71 / −$653.75; vwap_reversion 411 / 48 / −$5,097.00; failed_breakout 816 / 148 / −$8,397.00;
trend_pullback 544 / 127 / −$3,188.00; combined 1,364 / 288 / −$12,234.25.

Holdout: trend_retest 597 / 112 / −$5,191.50; retest_plain 741 / 143 / −$5,302.00; orb 167 / 44 / −$1,466.50;
vwap_reversion 236 / 42 / −$1,282.00; failed_breakout 524 / 105 / −$2,523.00; trend_pullback 370 / 86 / −$2,507.50;
combined 873 / 179 / −$5,962.25.

**Outcome: failed, on both parts (R1 not supported).** The combined one-contract research book lost more than the
$10,000 starting balance.

### Experiment 12 — cost and delay matrix (research, combined book)

| Round-trip cost | No delay | One-bar delay | Two-bar delay |
|---|---|---|---|
| $4.50 | −$9,763.50 (1,743 trades) | −$9,291.50 (1,427) | −$7,905.00 (1,210) |
| $7.00 | −$13,602.75 (1,617) | −$12,234.25 (1,364) | −$10,769.00 (1,167) |
| $12.00 | −$20,476.00 (1,503) | −$16,868.25 (1,261) | −$14,408.00 (1,079) |

**Outcome:** negative in all nine cells. Cycle 001's zero-delay opening-range profit did not recur (−$174.25).

### Experiment 13 — skill before costs and against a random walk

Before costs, per day: research −11.3 ticks (interval −30.8 to +7.4); holdout +0.9 (−14.2 to +16.8).
Target rate: research 13.5% against 18.3% (z = −4.65); holdout 13.7% against 17.4% (z = −2.83).
`trend_pullback` before costs: +2.6 ticks a day (−7.9 to +13.4).

**Outcome: no skill (R2, R3 not supported).** The negative z-scores are partly mechanical (D13).

### Experiment 14 — trade-quality model, five times the training data

5,220 examples, 4,890 scored out of fold. Logistic: AUC 0.537 (0.510 to 0.564), Brier skill −0.004.
Gradient boosting: AUC 0.543 (0.519 to 0.569), Brier skill −0.001.

**Outcome: failed as registered (R4 not supported)**: ranking is detectably better than chance, calibration is
worse than a constant forecast.

### Experiment 15 — the gate

Kept 1,177 of 4,890 trades: −173.2R against −1,318.9R ungated. Selection effect +144R, interval +37R to +257R.

**Outcome: passed as registered (R5 supported).**

### Experiment 16 — is the gate result skill or cost geometry? (EXPLORATORY, post hoc)

`research/exploratory/cycle_002_gate_attribution.py`. The gate kept wide stops (31.4 ticks on average against 16.7
for skipped trades; costs 19% of risk against 29%). In pre-cost ticks the selection effect is +369, interval
−3,302 to +4,265. Stop and target distance alone give AUC 0.590, better than the model.

**Outcome: the gate result is cost geometry, not prediction.** R5 stays recorded as "supported as registered" with
this explanation attached. The lesson is D12.

### Experiment 17 — Monte Carlo (resampled, not independent evidence)

One million 252-day paths from the 190 research trades of `orb` (the least bad strategy). Probability of reaching
$500,000: 0. Probability of ruin: 0. Median ending equity $9,939 from $10,000.

### Champion decision

NO-TRADE retained. No challenger qualified.

### Deviations and disclosures

- The runner was executed twice on this dataset with identical frozen settings. The second run corrected two
  descriptive data-quality notes copied from cycle 001 that were wrong for this file, summarised the list of
  excluded days, and added the bankruptcy note. No numerical result changed.
- Experiment 16 was not pre-registered. It was run because a positive result deserved an attempt to break it.
- The sealed vault has not been loaded by any code path.
- Data hosts: Yahoo Finance returned "too many requests" to an honestly labelled client and Stooq reset the
  connection. Neither was pursued. No browser impersonation or other workaround was used.

## Cycle 003 — 2026-12-18 — "Can a learner that is praised and scolded reach a high win rate, and does it pay?"

Pre-registration: `research/PREREGISTRATION_cycle_003.md` (commit `398c81d`, before the run).
Report: `reports/cycle_003/REPORT.md`. Raw figures: `reports/cycle_003/results.json`.

Owner's request: get as close as possible to a 75% win rate, and make the bot learn from every mistake by being
scolded for losses and praised for gains. The owner also approved research below 3:1 reward-to-risk.

Data: NQ one-minute 2015–2021 with MNQ economics (1,726 days, 1,663 evaluated) and the unsealed ES file with MES
economics (319 days, 259 evaluated, fresh learner). NQ 2022–2025 and ES 2024-02-13 onward stayed sealed.

### Experiment 18 — the same signals under six brackets (no learning)
Win rate from 23.5% to 69.3% on NQ and from 20.5% to 70.4% on ES. All twelve books lost, from −$9,462.00 to
−$83,944.50.

### Experiment 19 — the adaptive learner, five variants

| Run | NQ trades | NQ win rate | NQ net | ES trades | ES win rate | ES net |
|---|---|---|---|---|---|---|
| V1 profit-first, scold ×2 (primary) | 3,009 | 52.4% | −$20,691.50 | 896 | 38.7% | −$6,363.25 |
| V2 profit-first, no extra scolding | 3,353 | 49.6% | −$29,039.00 | 986 | 36.6% | −$7,399.50 |
| V3 win-rate-first, scold ×2 | 3,645 | 73.4% | −$19,645.50 | 1,168 | 72.5% | −$6,877.25 |
| V4 profit-first, shape only | 1,655 | 55.8% | −$16,267.00 | 342 | 29.5% | −$3,530.25 |
| V5 win-rate-first, no benching | 5,542 | 73.3% | −$37,691.50 | 1,589 | 72.9% | −$10,130.50 |

### Experiment 20 — the registered tests
- L1 (70% wins on 1,000+ trades): supported on both streams, as predicted.
- L2 (V1 daily profit above zero): not supported. −$12.44/day (−17.67 to −7.15) NQ; −$24.57 (−37.56 to −11.97) ES.
- L3 (V1 beats same-shape random picks before costs): not supported. −0.4 ticks/day (−10.5 to +10.1) NQ;
  −0.5 (−10.1 to +9.5) ES.
- L4 (features, V1 minus V4, pre-cost ticks per trade): +5.9 (−3.3 to +15.6) NQ; +2.6 (−4.3 to +9.8) ES.
- L5 (scolding, V1 minus V2, net per day): +$5.02 (+0.92 to +9.19) NQ; +$4.00 (−5.50 to +13.43) ES.
- L6: L1 replicated; L2 and L3 failed on both. **Outcome: no edge.**

### Champion decision

NO-TRADE retained. The learner was not submitted as a challenger.

### Deviations and disclosures

- The first run omitted the interval registered for L4. It was added, with an unregistered interval for L5, and
  the run was repeated. All earlier figures were identical.
- The commit preceded the run; the push landed during the minute the run started (two attempts failed on a
  temporary server error).
- One timing run on 3,000 NQ signals preceded registration and is disclosed in the pre-registration.
- The 127 ES days held out in cycle 002 were used here and are no longer unseen.
- All five NQ runs lost more than the $10,000 starting balance with one unsized contract. Recorded as bankruptcies.
- Independent audit of all 8,718 V1 and V3 trades: 0 failures, 0 mismatches, 387 heuristic warnings.

### Experiment 21 — addendum 003b: the learner locked to 3:1 (owner's rule)

Registered in the addendum to `research/PREREGISTRATION_cycle_003.md` before the run. Same learner, streams and
settings; only the `net3.0` bracket. Figures: `reports/cycle_003/results_3to1.json`.

- T1 profit-first: NQ 448 trades, 22.5% wins, −$5,038.00; ES 391 trades, 21.0%, −$4,132.00.
- Pickier runs (win chance ≥ 30/35/40/50%): NQ 21.4%, 23.4%, 24.6%, 25.0% (76 trades); ES 18.7%, 21.8%, 17.9%,
  25.0% (4 trades). All lost.
- M1 (profit) not supported; M2 (win rate reliably above 25%) not supported; M3 weak on NQ, absent on ES.
- The owner's correction is recorded: results presented as the bot's must use 3:1. The 73% runs are comparisons.

## Cycle 004 — 2026-12-18 — "Do sessions, news and published entry ideas help at 3:1?"

Pre-registration: `research/PREREGISTRATION_cycle_004.md` (commit `7c27512`, before the run).
Report: `reports/cycle_004/REPORT.md`. Raw figures: `reports/cycle_004/results.json`.

Owner's requests: keep 3:1; praise and scold; give it news; teach it sessions and timeframes; look at other bots.

### Experiment 22 — web research (third-party, unverified)
`knowledge/research_notes/2026-12-18_published_strategies_and_bot_failures.md`: eleven published intraday effects
and fifteen reasons bots fail. Papers could not be opened; rules come from abstracts and secondary summaries.

### Experiment 23 — two entry rules in three sessions, take everything, 3:1
NQ: 6,064 trades, 31.8% wins, −$33,594.00 (before costs +$8,854.00). ES: 1,329 trades, 27.0%, −$11,918.00
(before costs −$2,615.00). Best arm: noise in New York hours, NQ +$3,446.50 on 775 trades; ES −$521.00 on 153.

### Experiment 24 — the learner
- S1 (primary): NQ 701 trades, 35.5% wins, −$3,259.50; ES 236 trades, 28.8%, −$3,110.75.
- S2 (no extra scolding): NQ 974, 33.0%, −$6,804.50; ES 302, 29.5%, −$2,459.00.
- S3 (no news inputs): NQ 699, 36.6%, −$1,362.00; ES 170, 27.1%, −$2,206.25.

### Experiment 25 — the registered tests
N1 (profit) not supported: NQ −$1.89/day (−4.34 to +0.63), ES −$9.69 (−16.95 to −3.05). N2 (entries earn before
costs) not supported: NQ +10.2 ticks/day (−0.3 to +20.9), ES −6.5 (−15.5 to +2.1). N3 (learner picks well) not
supported. N4 news: no benefit. N5 scolding: +$2.05/day (+0.13 to +3.95) on NQ, −$2.03 (−7.44 to +3.14) on ES.

### Champion decision

NO-TRADE retained. Lead for the next cycle: noise rule, New York hours (D22).

### Deviations and disclosures

- The feature code was run once on NQ 2019 for a prices-only session table before registration.
- The best arm was identified after seeing six. It has no interval of its own.
- Independent audit of all 8,330 learner and benchmark trades: 0 failures, 0 warnings, 0 mismatches.

## Cycle 005 — 2026-12-18 — "Does the one profitable arm survive data it has never seen?"

Pre-registration: `research/PREREGISTRATION_cycle_005.md` (Part A `0ef463c` before run 1; Part B `c05cb22` before
the sealed data was loaded). Report: `reports/cycle_005/REPORT.md`.

The owner allowed two more runs and left the choice to the researcher.

### Experiment 26 — run 1, four versions on seen data (tuning, not evidence)
Noise-band rule, New York hours, alone, 3:1. A baseline: NQ +$2,037.00 (1,264 trades), ES +$523.75 (220).
B no time limit: NQ +$3,841.50 (1,261), ES +$693.75 (215). C nearer stop: +$1,428.00, −$87.75. D nearer stop and
no time limit: +$3,059.00, −$89.50. Fixed rule chose B.

### Experiment 27 — run 2, the sealed examination (NQ 2022-01-03 to 2025-07-24, 868 days)
Frozen rule B: 512 trades, 179 wins (35.0%), −$455.00; before costs +$3,129.00; daily −$0.52 (−7.40 to +6.45);
2022 −$1,303.00, 2023 +$1,811.00, 2024 +$227.00, 2025 −$1,190.00. **Registered verdict: FAILED.**
Learner (secondary): 329 trades, 113 wins (34.3%), −$1,202.50.

### Champion decision

NO-TRADE retained.

### Deviations and disclosures

- None after the sealed data was opened. No setting changed; no repeat run.
- Independent audit of all 841 sealed-data trades: 0 failures, 0 warnings, 0 mismatches.
- The NQ sealed data is spent.

## Cycle 006 — 2026-12-18 — "Does the long side survive costs if it trades less often?"

Three runs granted by the owner. Each registered and pushed before execution
(`research/PREREGISTRATION_cycle_006.md`). Report: `reports/cycle_006/REPORT.md`.

### Experiment 28 — run 1, the overnight premium at 3:1 (NQ 2015–2025, ES)
Long every evening, out by morning. **FAILED:** +$11,834 before costs, −$5,043 after, 2,411 trades, 44.7% wins,
realised payoff 1.19. Short placebo −$28,653. Daytime long −$8,033. Learner −$10,187.50.

### Experiment 29 — run 2, multi-day holds behind a trend filter (same data)
**PASSED ON SEEN DATA:** 314 trades, 37.6% wins, +$25,241, drawdown $5,190, daily +$10.20 (+0.93 to +19.73).
Short placebo −$6,604. No filter +$29,731.50 (drawdown $13,807.50). Just holding +$32,244.11.

### Experiment 30 — run 3A, the frozen rule on unseen 2026 contracts (NQ, ES, RTY)
**CONSISTENT (too small to prove):** 33 trades, 13 wins, +$8,270.00; interval includes zero.

### Experiment 31 — run 3B and 3C, corrected learner and a $10,000 account
Learner −$185.50 on 104 trades. Account: 0 trades under the project limit; $14,164.50 at 2% risk; $35,241.00 with
one contract always.

### Champion decision
NO-TRADE retained. `swing_long` registered as a challenger. Not eligible for promotion: 33 unseen trades, and one
contract breaks the risk limit on $10,000.

### Deviations and disclosures
- Run 2's learner arm was invalid (stacked positions, graded trades early). Found before run 3, disclosed,
  corrected with tests, and re-run; the original file is kept.
- Run 2 was designed after run 1 on the same data.
- Long-history daily data could not be fetched; 2000–2002 and 2008 remain untested.

## Cycle 007 — 2026-12-19 — "Can a same-day rule profit at 3:1?"

Registered before running (`research/PREREGISTRATION_cycle_007.md`, commit `fac7c4b`). Report:
`reports/cycle_007/REPORT.md`.

### Experiment 32 — three same-day rules on seen data (NQ 2015–2025, ES unsealed)
`last30` −$15,016.50 (2,374 trades); `last30_trend` −$8,838.00 (1,322); `day_trend_long` −$11,909.50 (1,956) on
NQ; on ES only `day_trend_long` was positive (+$357.00, 104 trades). No rule qualified; the sealed ES period was
not opened. Champion NO-TRADE; challenger `swing_long` unchanged.

## Cycle 008 — 2026-12-19 — "Profit after fees and 75% wins?"

Registered before running (`research/PREREGISTRATION_cycle_008.md`, commit `d592ca0`). Report:
`reports/cycle_008/REPORT.md`. The ES sealed period was opened once and is now spent.

### Experiment 33 — swing entries with win-often brackets
Sealed ES: 63 trades, 79.4% wins, +$592.75: BOTH TARGETS MET as registered. NQ 2015–2025: 1,262 trades, 76.9%,
+$2,901.00 against +$25,241.00 at 3:1. Champion NO-TRADE; challenger `swing_long` (3:1) unchanged; the owner
chooses the shape.

## Cycle 009 — 2026-12-19 — "A better 3:1 bot?"

Registered before running (`research/PREREGISTRATION_cycle_009.md`, commit `e4ee804`). Report:
`reports/cycle_009/REPORT.md`.

### Experiment 34 — the swing rule and three variants on daily QQQ and SPY
Chosen on QQQ 2015–2024: C_calm. Unseen years before 2015: NOT IMPROVED (win rate not higher). The base swing
rule lost on QQQ 2000–2014 (−$2,388.66) and made +$1,753.25 on SPY. The challenger's evidence is weakened.

## Cycle 011 — 2026-12-19 — "Do ICT patterns work?"

Registered before running (`research/PREREGISTRATION_cycle_011.md`, commit `f88e1b4`). Report:
`reports/cycle_011/REPORT.md`. Both rules FAILED as registered (NQ −$6,011.00 and −$2,586.00 after costs).

## Cycle 012 note — 2026-12-19 — "What would $30,000 a month take?"

Not an experiment: no rule was changed, fitted or newly tested. `mesone/pipeline/run_scale.py` scales the frozen
C_calm daily swing results from cycle 009 (one MNQ + one MES) to the size that would average $30,000 a month.
Output: `reports/cycle_012/SCALE.md`. In 2015 onward (the good years) one set earned about $2,100–$2,200 a year
with a worst drop of about $4,200–$4,400, so $30,000 a month needs roughly 160–170 sets, a worst drop near
$700,000 and an account near $2.7–3.0 million. In 2000–2014 the same rule earned nothing, so no size works there.
Cross-check: cycle 006's minute-bar swing_long on NQ 2015–2025 (≈ $2,300 a year, worst drop $5,190 per MNQ)
gives the same order of size.
Planned next step: diversify the same 3:1 rule across uncorrelated markets (gold, bonds, currencies, energy),
which is the best-documented way to raise return per unit of drawdown in trend following. Blocked: no free daily
history for those markets was reachable this session (Yahoo returned 429; the Hugging Face futures set is gated).

## Cycle 013 — 2026-12-19 — "A published win-often rule?"

Registered before running (`research/PREREGISTRATION_cycle_013.md`, commit `b65a258`). Report:
`reports/cycle_013/REPORT.md`. RSI(2) pullback (Connors & Alvarez 2008) with a 2x-range protective stop, on daily
QQQ/SPY. After publication (2009 on): QQQ 156 trades, 64.1% wins, +$3,325; SPY 109 trades, 62.4%, +$231, at $7.
PASSED its three marks, so it was added to paper trading as a comparison ledger (not 3:1, not eligible to become the
main version). It made far less than C_calm 3:1 on the same years (QQQ +$14,939). A resampled 100,000-trade check
(not new evidence) and a $1,000 account check are in the report: $1,000 is wiped out in most paths on either rule.

## Cycle 014 — 2026-12-19 — "Can the bot read charts?"

Registered before running (`research/PREREGISTRATION_cycle_014.md`, commit `35c6b36`). Report:
`reports/cycle_014/REPORT.md`. Automatic chart patterns (Lo, Mamaysky & Wang 2000: head-and-shoulders, inverse,
double top, double bottom) and a 50-nearest-neighbour chart look-alike rule, both 3:1 after costs, long and short,
daily QQQ/SPY. Both FAILED: chart_patterns QQQ −$1,732 / SPY +$3,178; chart_lookalike QQQ −$757 / SPY +$614 (at $7).
Lead only (post hoc): inverse head-and-shoulders positive on both (65 trades).

## Cycle 015 — 2026-12-19 — "Make it learn by itself until it's perfect"

Registered before running (`research/PREREGISTRATION_cycle_015.md`, commit `95cf05b`). Report:
`reports/cycle_015/REPORT.md`. An evolutionary search over 35 indicators on five charts (NQ 15m and 60m, QQQ daily and
weekly, SPY daily) with a failure memory, 3:1 after costs. 5,662 rules tried. Top rules looked strong on the search
years (t up to 3.2) but none survived the check years at the registered Bonferroni bar; NO RULE FOUND. Exam data unused.

## Cycle 016 — 2026-12-19 — "Know every pattern, when and where, and where to put the stop"

Registered before running (`research/PREREGISTRATION_cycle_016.md`, commit `9caef80`). Report:
`reports/cycle_016/REPORT.md`. 3,534 combinations of 28 patterns × direction × 5 charts × market condition × 3 stop
placements at 3:1. 345 made money in the search years; the 20 best were checked on later years; none survived. NO
PATTERN FOUND. Stop lesson: a wide stop (2× ATR) lost the least on 4 of 5 charts; stops behind the pattern were no better.

## Cycle 017 — 2026-12-19 — wide-stop paper version

Registered (`research/PREREGISTRATION_cycle_017.md`): `C_calm_wide`, the main paper rule's entries with a 2× ATR(14)
stop, still 3:1 after costs, added as a paper shadow version under the unchanged monthly learning rule. No new
backtest evidence; history shown for context only.

## Cycle 018 — 2026-12-19 — "Barely lose"

Registered before running (`research/PREREGISTRATION_cycle_018.md`, commit `066b130`). Report:
`reports/cycle_018/REPORT.md`. Breakeven stop FAILED (fewer full losses but worse drawdown; SPY +$2,857 → +$298).
Walk-forward "looks like a loser" filter FAILED (SPY better, QQQ +$13,220 → −$611). A 17R circuit breaker was added to
all paper ledgers. Correction: cycle 012's dollar drawdowns were at historical prices; in risk units the main rule's
worst drawdown was 39R (2011–2016).

## Cycle 019 — 2026-12-19 — "Find the 80% win rate"

Registered (`research/PREREGISTRATION_cycle_019.md`, commit `8ebe3cc`). Report: `reports/cycle_019/REPORT.md`. The
cycle 015 loop with a win-often shape (target a third of the stop) and a 75% win-rate requirement. 3,883 rules; on
NQ 15m/60m and QQQ daily nothing had ≥ 75% wins and profit even in the search years; SPY daily found 95–96% win-rate
rules (2000–2011) that lost in the check years. NO RULE FOUND.

## Cycle 020 — 2026-12-19 — "Do better on the unseen ones"

Registered (`research/PREREGISTRATION_cycle_020.md`, commit `d3aaec9`). Report: `reports/cycle_020/REPORT.md`. Robust
rule ensemble (28 rules positive in every era on both markets) FAILED (QQQ −$4,968 on later years). Walk-forward
gradient boosting on 35 indicators + 28 patterns, refitted yearly from 2008, made money on both markets out of sample
(QQQ +$824, SPY +$5,658) but FAILED the p < 0.025 bar (0.23, 0.18). Lead only.

## Cycle 021 — 2026-12-19 — Capital, sizing and risk reality for $10,000

Registered (`research/PREREGISTRATION_cycle_021.md`, commit `5dd4158`). Report: `reports/cycle_021/REPORT.md`.
Whole-contract account simulator with margin cap and a $5,000 out-of-business line; champion scorecard; historical
replay; 1,000,000-path block-bootstrap Monte Carlo per budget and stress scenario; capital table. Findings: at
0.5–2% risk a $10,000 account rejects every C_calm trade; at 10% the real order goes out of business; P(month-12
profit ≥ $30k) ≤ 1.7% in every scenario; about 81 MNQ contracts would be needed at demonstrated returns. New unseen
check on real ES/NQ futures 2025-07 to 2026-12: C_calm lost on both (−4.8R, −12.3R). No rule or limit changed.
Also written: `research/LIBRARY.md` (sources and what was and was not accessed) and `research/ROADMAP.md`
(directive status and backlog).

## Cycle 022 — 2026-12-19 — Both paper rules on real futures

Registered (`research/PREREGISTRATION_cycle_022.md`, commit `a8c1211`). Report: `reports/cycle_022/REPORT.md`.
Yahoo ES=F/NQ=F daily since 2000 through the paper engines with rolls. Unseen window (ES 2019-11-15+, NQ 2024-01-11+):
RSI(2) pullback HOLDS UP (MES 69 trades 63.8% +$2,833; MNQ 30 trades 70.0% +$2,861; pooled p 0.19); C_calm FAILS
(MES +$5,842, MNQ −$2,980). Since 2025-07-18 both rules lost on MNQ. Cycle 021's recent C_calm figures were affected
by a short warm-up (direction unchanged). No rule changed.

## Cycle 023 — 2026-12-19 — Fit RSI(2) into $10,000?

Owner made RSI(2) the main paper rule (`paper/main.json`). Registered (`research/PREREGISTRATION_cycle_023.md`,
commit `e4f40fe`). Report: `reports/cycle_023/REPORT.md`. Stops of 0.5–2.0× the daily range, with and without a $200
risk cap, on real futures. DOES NOT FIT: at today's prices nearly every trade risks more than $200; the only stop
that fits (0.5×) breaks the rule (28–37% wins). Lead: a 1.5× stop beat 2.0× on the check years (seen after the fact).
The current rule needs about $38,000 to trade one MES contract at 2% risk.

## Cycle 024 — 2026-12-19 — New markets and a news filter

Registered (`research/PREREGISTRATION_cycle_024.md`, commit `c81ab7f`). Report: `reports/cycle_024/REPORT.md`.
Frozen RSI(2) on never-used markets: Dow (MYM) 203 trades 68.5% +$4,614; Russell (M2K) 62 trades 66.1% +$1,974;
pooled p 0.023, registered verdict EVIDENCE OF AN EDGE. Robustness (after the verdict): in risk units p ≈ 0.08–0.10,
Russell's profit all in 2026, markets correlated with ES/NQ. Gold and oil (exploratory) lost in risk units. News
filter (skip FOMC/CPI/jobs-day dips): NO HELP; news-day dips made more per trade.

## Cycle 025 — 2026-12-19 — 1.5x stop and the four-index portfolio

Registered (`research/PREREGISTRATION_cycle_025.md`, commit `5c06cbf`). Report: `reports/cycle_025/REPORT.md`.
A 1.5x stop beat the current 2.0x on fresh Dow and Russell data, in dollars and in R (Dow +27.2R vs +14.1R): BETTER;
switching is the owner's decision. Four-index portfolio 2017–2026: 329 trades, 64.1% wins, +$10,409 (+0.07R a trade),
drawdown $5,602, three losing years. Dow (MYM) and Russell (M2K) added to paper trading (RSI(2) only).

## Cycle 026 — 2026-12-19 — 20 trades a day?

Paper: RSI(2) main now uses a 1.5x stop on all four markets (owner's go-ahead), with a 2.0x shadow. Registered
(`research/PREREGISTRATION_cycle_026.md`, commit `cf3a733`). Report: `reports/cycle_026/REPORT.md`. The RSI(2) rule on
NQ 1/5/15-minute bars, longs and shorts: 1-minute gives 20.9 trades a day and 60.4% wins before costs, but +$0.22 a
trade gross; −$2.66 a trade at realistic cost, −$6.78 at $7. FAILS on every bar size, in both halves.

## Cycle 027 — 2026-12-19 — Meta-labelling layer

Registered (`research/PREREGISTRATION_cycle_027.md`, commit `78afd24`). Report: `reports/cycle_027/REPORT.md`.
Walk-forward 2010–2026, 572 RSI(2) trades on four markets. Registered logistic model: NO HELP (skipped the best
trades). Secondary gradient boosting: kept 348 trades with all the profit (+47.9R vs +45.7R), drawdown 9.2R vs 20.5R,
p 0.024. Lead only (best of two tries); to be tested forward on paper.

## Cycles 028–029 — 2026-12-19 — 20 trades a day, and a month with $1,000

Registered (`research/PREREGISTRATION_cycle_028.md`, `_029.md`, commit `9308c66`). Reports: `reports/cycle_028/`,
`reports/cycle_029/`. 24 one-minute RSI(2) versions on NQ: all lost after costs in the search years (best gross
$0.73 a trade vs $2.88 cost): NO VERSION. $1,000 a month at about 21 trades a day, 55 real months 2021–2025: 0 months
ended above $1,000; blown in 78% (at $2.88) and 100% (at $7) of months; median end $93.

## Cycle 030 — 2026-12-19 — Learning layer on paper

Registered (`research/PREREGISTRATION_cycle_030.md`, commit `fc5c72f`). Report: `reports/cycle_030/REPORT.md`. The
gradient-boosting layer runs as paper shadow `rsi2_pullback_meta` on four markets, refitted each January on history
plus the main rule's own closed paper trades; it can only skip entries and fails closed. Reproduces cycle 027
exactly; sensitive to tiny feature changes (six-decimal rounding moved 4.5R).

## Cycle 031 — 2026-12-19 — Trust audit

Registered (`research/PREREGISTRATION_cycle_031.md`). Report: `reports/cycle_031/REPORT.md`. Main rule (725 trades,
2003–2026): annual Sharpe 0.44 in R; deflated Sharpe probability 0.98 (N=1), 0.70 (N=10), 0.35 (N=100), 0.04
(N=13,000). Fair N ≈ 10–100: roughly 35–70% chance the edge is real. No registered test since cycle 020 is
significant after Holm correction (best 0.023 → 0.16).

## Cycle 032 — 2026-12-19 — Position cap

Registered (`research/PREREGISTRATION_cycle_032.md`). Report: `reports/cycle_032/REPORT.md`. Joint four-market run:
cap 2 halves the drawdown (20.5R → 10.5R) and the worst year (−12.5R → −6.5R) but cuts profit (+66.3R → +39.2R) and
the Sharpe ratio (0.44 → 0.34): NO IMPROVEMENT by the mark; a steadier-but-smaller option for the owner.

## Cycle 033 — 2026-12-19 — Position cap as a paper shadow

Registered (`research/PREREGISTRATION_cycle_033.md`). The owner left the cap decision to the researcher: the main rule
stays uncapped (cycle 032's mark was not met); the 2-position cap runs as paper shadow `rsi2_pullback_cap2` on the four
markets, stepped jointly day by day, judged by the monthly learning rule. Daily run checked end to end offline
(idempotent on a second run).

## Cycle 034 — 2026-12-19 — Standing 120k-trade projection from $1,000

Registered (`research/PREREGISTRATION_cycle_034.md`). Report: `reports/projection_120k/REPORT.md` (rerunnable). $1,000
with the 2% limit: 0 trades. $1,000 with 1 contract and no limit: 74.7% wiped out (median 5 trades). Enough capital:
about +$7.0M over 120,000 trades, which take about 3,200 years. 20-a-day rule: 100% wiped out, median 317 trades.

## Cycle 035 — 2026-12-19 — Survival sizing ("wiped out 0% of the time")

Registered (`research/PREREGISTRATION_cycle_035.md`). Report: `reports/cycle_035/REPORT.md`. With $1,000 every
safe sizing rule takes 0 trades (0% wiped out only by not trading). Safe minimum by the pre-registered mark: $25,000
at 2% risk with a floor guard: 0% wiped out, 1.8% end below the start, lowest balance −26%; but 32% of paths are down
after 1 year (median +$573 a year). The guard alone fails (bets too much of the cushion). Not steady income: real
order 2017–2026 at 1 contract: 53 of 112 months up, 3 losing years. First run overflowed; fixed with a $1 trillion
freeze (disclosed). No change to paper trading or the champion.

## Cycle 036 — 2026-12-19 — Bonds and currencies for the main rule

Registered (`research/PREREGISTRATION_cycle_036.md`). Report: `reports/cycle_036/REPORT.md`. DOES NOT WORK HERE:
six unseen markets pooled +0.004R a trade (p 0.44), 3 of 6 positive. Currencies lose (they trend after drops).
Treasuries ZN +0.087R (p 0.084) and ZB +0.063R (p 0.17), uncorrelated with the stock indexes (yearly corr −0.11):
a post-hoc lead, checked in cycle 037 on 5-year and 2-year notes. Nothing changed on paper.

## Cycle 037 — 2026-12-19 — Treasury lead on unseen 5-year and 2-year notes

Registered (`research/PREREGISTRATION_cycle_037.md`). Report: `reports/cycle_037/REPORT.md`. NOT CONFIRMED: ZF +0.119R
(p 0.03) but ZT −0.093R; pooled +0.010R (p 0.42). Nothing added to paper; the main rule stays on the four stock indexes.

## Cycle 038 — 2026-12-19 — Brain v2 challengers and a risk desk

Registered (`research/PREREGISTRATION_cycle_038.md`). Report: `reports/cycle_038/REPORT.md`. Both challengers NOT
BETTER than the v1 learning layer (+47.9R kept, drawdown 9.2R): ensemble +45.5R / 11.0R; more context +41.2R / 8.1R;
Holm p 0.16 each. Risk desk added to the daily STATUS (read-only).

## Engineering — 2026-12-19 — Paper engine about 15x faster, results unchanged

`mesone/paper/pullback_engine.py` now computes the indicators once per call instead of once per day (all are trailing
windows or recursive averages from the first row). The old path stays as `step(..., fast=False)`. Checks: tests
`tests/test_pullback_fast.py`; full 2000–2026 backtests identical trade for trade on MES, MNQ, MYM, M2K (34s → 2s per
market); `paper/meta_training.csv` rebuilt byte-identical in 4.7s. No trading result changes.

## Cycle 039 — 2026-12-19 — Turn-of-the-month second engine

Registered (`research/PREREGISTRATION_cycle_039.md`). Report: `reports/cycle_039/REPORT.md`. WEAK: 1,035 trades on the four
index micros 2000–2026, +0.032R a trade (+$22.5k at one contract), positive in all four markets and both halves, but
p 0.13; a third of trades stopped out; it did not cut losing years when added to RSI(2). Nothing added to paper.

## Cycle 040 — 2026-12-19 — Deep search proven on 1962–1999 history never used before

Registered (`research/PREREGISTRATION_cycle_040.md`). Report: `reports/cycle_040/REPORT.md`. New rule lab reproduces the
paper engine exactly. (1) The main rule lost on S&P 500 1962–1987 (−0.084R, 247 trades) and was flat 1988–1999; its
edge is a post-2000 effect (added to KNOWN_WEAKNESSES). (2) V2 (RSI<5, RSI>70 exit, 3x stop, 100-day trend): 78% wins
and half the drawdown on futures but a third of the profit: NO UPGRADE. (3) Turn-of-month with a 3x stop: TOM
CONFIRMED (unseen 1988–1999 +0.27R, p < 0.0001; futures +0.040R, p 0.006, all four markets positive) → `tom_3x`
paper shadow on the four micros. A verdict bug (p = 0.0 read as missing) was caught and fixed before reporting.

## Cycle 041 — 2026-12-19 — Eight foreign indexes as an unseen test

Registered (`research/PREREGISTRATION_cycle_041.md`). Report: `reports/cycle_041/REPORT.md`. Main rule generalises abroad
(1,815 trades 2000–2026, +0.084R, p 0.0002, 8 of 8 positive; flat before 2000). Exit RSI(2) > 70 CONFIRMED (+174R vs
+152R, 5 of 8 better) → `rsi2_v3` paper shadow on the four micros. Cumulative RSI entry not confirmed. Turn-of-month
generalises (2,400 trades, +0.057R, p < 0.0001, 8 of 8 positive).
