# MES One — Cycle 006 report: three runs, and the first rule that makes money after costs

Date: 2026-12-18. Simulation only. No broker, no orders, no credentials.

## PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE

## The short version

| Run | What was tested | Verdict fixed in advance | Result |
|---|---|---|---|
| 1 | Buy every evening, sell by morning, stop and 3:1 target | **FAILED** | +$11,834 before fees, **−$5,043** after, 2,411 trades |
| 2 | Buy when the trend is up and hold for days, stop and 3:1 target | **PASSED ON SEEN DATA** | **+$25,241**, 314 trades, 37.6% wins |
| 3 | The run-2 rule, unchanged, on 2026 data never used before | **CONSISTENT (too small to prove)** | **+$8,270**, 33 trades, 39.4% wins |

All figures are one micro contract, $7 per round trip, planned at 3:1 after costs.

**What the run-2 rule is.** It buys the Nasdaq micro future in the evening when the price is above its 200-day
average, puts a stop one normal day's range below, aims for three times that distance, and holds for days. It sells
if the trend turns down and holds nothing during contract-roll weeks. It never sells short.

**What it is not.** It does not predict the market. It earns the market's long-run rise while cutting the worst
falls. Simply holding one contract made more money over the same ten years (+$32,244 against +$25,241). The rule's
advantage was a much smaller worst loss ($5,190 against $13,289).

**Three limits that matter before anyone trades it:**

1. **The win rate is 38%, not 75%.** At a planned 3:1 the two cannot both be true in a real market (see lesson 2).
2. **One contract is too large for a $10,000 account.** The average trade risked $312 from 2015 to 2025 and
   about $1,000 in 2026, which is 3% to 10% of $10,000. The project's own risk limit (0.5% per trade, at most
   $100) allowed none of the 314 trades.
3. **The proof is thin.** 314 trades on data the project had already seen, and 33 on new data. The standard is
   120,000.

The protected champion stays **NO-TRADE**. The run-2 rule is registered as the leading challenger.

## Run 1 — the overnight premium (FAILED)

NQ prices with MNQ economics, 2,534 trading days from 2015-03-31 to 2025-07-24.

| | Night, long (primary) | Night, short (placebo) | Day, long | Day, short |
|---|---|---|---|---|
| Trades | 2,411 | 2,411 | 2,534 | 2,534 |
| Win rate | 44.7% (42.7–46.7) | 35.0% | 44.4% | 37.8% |
| Before costs | **+$11,834.00** | −$11,776.00 | +$9,705.00 | −$4,177.00 |
| **Net** | **−$5,043.00** | −$28,653.00 | −$8,033.00 | −$21,915.00 |
| Average win / loss | $108.41 / −$91.30 | $126.27 / −$86.30 | $152.08 / −$126.93 | $174.26 / −$120.02 |
| Realised payoff | 1.19 | 1.46 | 1.20 | 1.45 |
| Largest drawdown | $11,284.00 | $30,321.50 | $11,811.50 | $22,000.50 |

Night-long daily result: −$1.99 (−6.97 to +2.96). Only 2.1% of its trades reached the 3:1 target; 41.2% hit the
stop and 56.7% were closed by the clock in the morning. The same trades at a $2.50 fee would have made +$5,806.50
and at $4.50 +$984.50. On ES (259 days): night long −$1,488.00, day long +$1,002.00.

The learner choosing between long, short and no trade each night: 763 trades, 40.4% wins, −$10,187.50. Worse than
always buying.

**Reading.** Buying earned money before fees in both halves of the day. Selling short lost in both. The rule
failed because it paid $7 on 2,411 separate trades ($16,877) to collect $11,834.

## Run 2 — hold for days (PASSED ON SEEN DATA)

NQ prices with MNQ economics, 2,474 trading days from 2015-06-26 to 2025-07-24.

| | **Trend-filtered long (primary)** | Short when trend is down (placebo) | Long, no filter | Just holding one contract |
|---|---|---|---|---|
| Trades | 314 | 105 | 388 | — |
| Wins | 118 | 25 | 142 | — |
| Win rate | **37.6%** (32.4–43.1) | 23.8% | 36.6% | — |
| **Net** | **+$25,241.00** | −$6,604.00 | +$29,731.50 | +$32,244.11 |
| Before costs | +$27,439.00 | −$5,869.00 | +$32,447.50 | — |
| Per trade | +$80.39 | −$62.90 | +$76.63 | — |
| Average win / loss | $723.79 / −$306.97 | $1,235.60 / −$468.68 | $833.25 / −$360.12 | — |
| Realised payoff | 2.36 | 2.64 | 2.31 | — |
| Profit factor | 1.42 | 0.82 | 1.34 | — |
| Largest drawdown | **$5,190.00** | $8,724.50 | $13,807.50 | $13,289.00 |
| Daily result | +$10.20 (+0.93 to +19.73) | −$2.67 (−10.11 to +4.56) | +$12.02 (+0.40 to +23.85) | — |

**How the primary rule's trades ended:** 22.9% at the 3:1 target, 58.0% at the stop, 19.1% closed by the trend
exit or a roll week. Average hold 7.2 days (median 3.7). In the market 61.5% of the time.

**By year:** 2015 +$558.50; 2016 −$399.50; 2017 +$2,131.00; 2018 −$1,502.00; 2019 +$2,324.50; 2020 +$7,111.50;
2021 +$5,256.50; **2022 −$2,008.50** (4 trades; the filter kept it out while the market fell, and simply holding
lost $8,997.00); 2023 +$5,431.00; 2024 +$3,461.50; 2025 to July +$2,876.50. Three losing years in eleven.

**Concentration:** best day +$3,216.00; without the five best days the total is +$13,041.50.
**Cost sensitivity:** +$26,654.00 at $2.50 and +$23,671.00 at $12.00. Fees no longer decide the result.
**Risk per trade:** $312 on average, at most $1,082.

ES with MES economics (199 days, 2022-06 to 2024-02): 20 trades, 6 wins, +$288.75; short placebo −$5,264.25;
no-filter long +$3,836.75; just holding +$3,516.64.

Registered questions: Q1 interval above zero — yes. Q2 short placebo loses — yes. Q3 filter beats no filter — no
on profit (it halved the drawdown). Q4 beats just holding — no on profit, yes on drawdown.

## Run 3 — the examination and the account question

### Part A. The frozen rule on unseen 2026 contracts (2025-12-22 to 2026-07-10)

| Market (micro contract) | Days | Trades | Wins | Net | Just holding |
|---|---|---|---|---|---|
| Nasdaq (MNQ) | 131 | 11 | 5 | **+$6,483.00** | +$8,433.94 |
| S&P 500 (MES) | 132 | 13 | 3 | **−$21.00** | +$4,519.08 |
| Russell 2000 (M2K) | 125 | 9 | 5 | **+$1,808.00** | +$1,917.11 |
| **All three** | | **33** | **13 (39.4%, 24.7–56.3)** | **+$8,270.00** | +$14,870.13 |

Pooled daily result +$62.18 (−54.95 to +199.11). The interval includes zero. The short placebo lost $4,493.75 on
16 trades. The no-filter long made +$11,743.50 on 53 trades. Without its five best days each market's result is
negative, so a few large winners carry it.

Registered verdict: **CONSISTENT (too small to prove).** The result did not contradict run 2. It is not proof,
and the registration said so before the data was opened. The rule again earned less than simply holding.

### Part B. The learner, corrected

Run 2's learner figures were wrong (see Disclosures). With the error fixed, on NQ 2015–2025 the learner took 104
of the entries, won 30.8% and finished at **−$185.50**, against +$25,241.00 for taking every entry. It was praised
32 times (+77.9 R) and scolded 72 times (−143.1 R), and the scolding made it sit out most of the good years. On ES
it took 6 trades for +$1,380.50. With about thirty trades a year there is too little to learn from.

### Part C. What would $10,000 have become? (seen-data trades, whole contracts only)

| Sizing rule | Trades taken | End balance | Worst drawdown | Largest single risk |
|---|---|---|---|---|
| The project's limit: 0.5% of the account, at most $100 | **0 of 314** | $10,000.00 | — | — |
| 2% of the account per trade | 160 of 314 | $14,164.50 | 21.6% | 2.0% |
| One contract always (breaks the project's limit) | 314 | $35,241.00 | 22.1% | 8.1% |

On the 2026 examination trades, one contract in each of the three markets took $10,000 to $18,270.00, falling as
low as $7,638.00 on the way, with single trades risking up to 9.7% of the account. Under either risk limit no
2026 trade could be taken.

The last row is what the headline figures assume. It is not a recommendation. A stop one day's range away on a
contract worth about $50,000 is too large a bet for $10,000. No risk control was changed.

## What was done

- Three runs, each registered and pushed before it was executed (`research/PREREGISTRATION_cycle_006.md`;
  commits `07a23c9`, `ab351ec`, `db0eb86`). No setting was changed after a result was seen.
- New code: overnight and multi-day holding rules, a roll-week guard, a loader for the 2026 contracts, a $10,000
  account simulation, and a multi-day mode for the learner.
- The independent auditor re-derived from raw bars every trade of run 1's primary rule and learner and of every
  arm in runs 2 and 3: **4,529 trades checked, 0 failures, 0 mismatches.** Run 1's placebo and daytime arms were
  simulated by the same engine and not separately audited. No trade was held through a roll week.

## The 31 report items

**1. Previous model version.** `cycle-005`. Champion NO-TRADE.
**2. New experimental model version.** `cycle-006`: `swing_long`, registered as a challenger. Champion unchanged.
**3. Exact code changes.** Added `mesone/sessions/night.py`, `mesone/sessions/swing.py`,
`mesone/data/lynx_2026.py`, `mesone/pipeline/run_night.py`, `mesone/pipeline/run_swing.py`,
`tests/test_night.py`, `tests/test_swing.py`. Changed `mesone/learning/adaptive.py` (`multi_day` mode),
`mesone/core/instruments.py` (M2K and RTY), `tests/test_learning.py`.
**4. Research conducted.** Overnight holding, daytime holding, multi-day trend holding, each with a short
placebo; a no-filter comparison; a buy-and-hold comparison; an examination on unseen 2026 contracts; account sizing.
**5. Hypotheses tested.** O1–O5 (run 1), Q1–Q4 (run 2), the run-3 consistency test.
**6. Data used.** NQ one-minute 2015–2025 with MNQ economics; ES 2020–2024 unsealed part; new: 2026 contracts for
NQ, ES and RTY from a free sample. All third-party and unverified. The ES vault stays sealed.
**7. Unique historical dates.** 143 new (2025-12-22 to 2026-07-10). Earlier project total 2,972.
**8. Unique completed trades.** Primary rules: 2,411 (run 1), 314 (run 2), 33 on unseen data (run 3).
**9. Training examples.** The corrected learner saw 1,826 swing entries on NQ; it is not part of the challenger.
**10. Number of simulation scenarios.** 10 in run 1, 8 in run 2, 9 in the examination, 8 in the corrected re-run.
**11–22. Previous and new headline figures** (cycle 005 sealed exam → cycle 006 run 2 seen → run 3 unseen):

| | Cycle 005 rule, sealed | Swing rule, seen (NQ) | Swing rule, unseen 2026 (three markets) |
|---|---|---|---|
| Win rate | 35.0% | 37.6% | 39.4% |
| Net profit | −$455.00 | +$25,241.00 | +$8,270.00 |
| Maximum drawdown | $2,706.50 | $5,190.00 | $4,120.00 / $2,362.00 / $756.00 by market |
| Profit factor | 0.99 | 1.42 | not pooled |
| Expectancy per trade | −$0.89 | +$80.39 | +$250.61 |
| Realised payoff | 1.83 | 2.36 | 2.53 / 3.32 / 2.21 by market |

**23. Delay sensitivity.** Every figure includes the standard one-bar delay. With holds of days, one more minute
at entry is small against a stop of a day's range; no separate delay grid was run.
**24. Cost sensitivity.** Run 1 flips sign between $4.50 and $7.00. Run 2 stays between +$23,671 and +$26,654
from $12.00 down to $2.50.
**25. Profit concentration.** Run 2: +$13,041.50 without the five best days. Run 3: negative in every market
without the five best days.
**26. Statistical significance.** Run 2 daily interval +$0.93 to +$19.73 on seen data, in a market that rose
fivefold. Run 3 pooled interval −$54.95 to +$199.11. Nothing here is established.
**27. Tests passed.** 733 passed, 1 expected failure.
**28. Weaknesses.** See Disclosures and `KNOWN_WEAKNESSES.md` (cycle 006 update).
**29. Discoveries.** D26–D30 in `DISCOVERIES.md`.
**30. Promotion eligibility.** Not eligible. The unseen sample is 33 trades and the registration ruled out
promotion on it. The risk per contract also breaks the project's own limit for a $10,000 account.
**31. Next direction.** Collect unseen evidence for the swing rule forward in time, on paper; find daily index
data back to 2000 to test it through 2000–2002 and 2008; decide the risk limit and account size question with the
owner.

## Disclosures

- **An error in run 2's learner arm, found and corrected.** The learner was written for trades that end the same
  day. On multi-day trades it opened new positions while one was still open and graded trades before they had
  finished. Its run-2 figures (NQ +$35,874) are invalid. They remain in `results_run2.json` as a record and are
  superseded by `results_run3_seen.json`. The three rule arms never used the learner and reproduced exactly.
- **Run 2 was designed after seeing run 1 on the same data.** It kept the side that had earned money before
  fees. That is why it needed run 3.
- **The NQ decade was a strong bull market.** A long-only rule is flattered by it. The data does not include
  2000–2002 or 2008. Long-history daily data could not be fetched (both free sources refused the connection).
- **Run 3's trend filter could not start until February–March 2026** because the sample has too little earlier
  history. Nothing was spliced in.
- **Profit is booked on the day a trade is entered** when daily intervals are computed.
- **Costs** are the project's $7 per round trip throughout. Real micro-contract costs were not verified.
- The 2026 sample is now seen. It cannot be used as unseen data again.

## WHAT I LEARNED ABOUT TRADING TODAY

### 1. The fee is paid per trade, so how often you trade decides whether an edge survives

Run 1 and run 2 traded the same market in the same direction. Run 1 collected about $4.90 per trade before fees
and paid $7. Run 2 collected about $87 per trade and paid the same $7. The first lost $5,043 and the second made
$25,241. Five cycles of intraday rules failed for the same reason as run 1: their edge per trade was about the
size of the fee.

### 2. Why 75% wins and 3:1 cannot both be real

If the target is three times the stop, a market with no edge hits the target about one time in four. Winning 38%
at that shape, as run 2 did, is already a large advantage. Winning 75% at 3:1 would mean making two dollars for
every dollar risked on every trade, forever. No liquid market pays that. A high win rate is bought by taking small
wins and large losses, which is what cycle 003 showed (73% wins, $19,645 lost).

### 3. A planned 3:1 becomes a real 3:1 only if trades are allowed to finish

In run 1 only 2% of trades reached the target, because the clock closed them every morning; the realised ratio was
1.19. In run 2, 23% reached the target and the realised ratio was 2.36. The plan is the same. The holding time
made it true.

### 4. Most of the money was the market going up

The short placebo lost in every run. The rule made less than simply holding. What the trend filter and the stop
bought was a smaller worst loss: $5,190 instead of $13,289, and 2022 cost $2,009 instead of $8,997. That is a real
benefit, and it is risk management, not prediction.

### 5. Position size is part of the strategy

The same trades turned $10,000 into $35,241, into $14,164, or into exactly $10,000 depending only on the sizing
rule. A futures contract cannot be split. When one contract's stop is worth 3% to 10% of the account, the account
is too small for that trade, however good the rule is.

### 6. A learner needs many examples

With thousands of intraday trades the learner could at least pick sensible shapes. With thirty trades a year it
talked itself out of the good years. Praise and scolding are only as good as the number of lessons.
