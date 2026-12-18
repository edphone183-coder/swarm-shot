# MES One — Cycle 003 report: a learner that is praised and scolded, and a 73% win rate that loses money

Date: 2026-12-18. Simulation only. No broker, no orders, no credentials.

## PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE

The official win rate needs 120,000 legitimate out-of-sample trades. The best run here has 4,813.

## The result in five lines

1. **The win rate target was nearly reached.** The win-rate-first learner won **73.4%** of 3,645 trades on
   2015–2021 Nasdaq futures data and **72.5%** of 1,168 trades on 2020–2024 S&P futures data.
2. **It lost money on both:** −$19,645.50 and −$6,877.25 with one contract. Its average win was about $24 and its
   average loss about $87, so it needed about 78% wins to break even.
3. **Before costs it earned a little:** +$1.61 per trade on Nasdaq, +$1.11 on S&P. Costs were $7 per trade.
4. **The learner learned to pick the bracket, not the winner.** Its choices were not measurably better than
   picking trades of the same shape at random.
5. **Scolding helped a little.** The version that scolds losses twice as hard lost less than the version that
   does not. The difference is measurable on Nasdaq and not on S&P.

**Champion: NO-TRADE stays.** The pre-registered success test failed on both datasets.

## What was built

A learner that trades one position at a time through history in strict time order. Each day it first decides
with what it knows, then sees the outcomes and learns. It never sees a future bar.

- **Praise and scolding.** A winning trade adds its gain (in units of risk) to the score of that
  setup-and-bracket combination. A losing trade subtracts its loss times the scold factor (2.0). The same factor
  makes the bot's own losses weigh double when it updates its win-chance model.
- **Benching.** A combination whose fading score drops below −0.05 is benched. It keeps being tracked on paper
  and returns only if its paper results recover.
- **Six bracket shapes** to choose from, for every signal:

| Shape | Stop | Target | Chance of winning with no skill |
|---|---|---|---|
| `net3.0` | at the setup's level | 3 × risk after costs | 19% |
| `net1.4` | same | 1.4 × risk after costs | 32% |
| `net1.0` | same | 1 × risk after costs | 38% |
| `wide3_t1.5` | 3 × further away | 1.5 × the original stop distance | 66% |
| `wide3_t1.0` | 3 × further away | 1 × the original stop distance | 73% |
| `wide6_t2.0` | 6 × further away | 2 × the original stop distance | 75% |

- **Two goals.** *Profit-first* takes a trade only when its estimated profit after costs is positive.
  *Win-rate-first* takes a trade only when its estimated chance of winning is at least 70%.

The default 3:1 profile used by cycles 001 and 002 is unchanged. The lower reward-to-risk shapes exist only in
this research module.

## Data

| Stream | Source | Days | Evaluated after 60-day warm-up | Economics |
|---|---|---|---|---|
| Main | NQ one-minute bars, 2015-01-02 to 2021-12-31 | 1,726 | 1,663 | MNQ: $0.50 per tick, $7 round trip |
| Replication | ES one-minute bars, 2020-11-18 to 2024-02-12 | 319 | 259 | MES: $1.25 per tick, $7 round trip |

Both are third-party public files and are unverified. Both use the full-size contract's prices with the micro
contract's economics, which is a proxy. **Sealed and never loaded: NQ 2022–2025 and ES 2024-02-13 to 2024-07-19.**
The two streams overlap in calendar time from late 2020 to 2021 and the two markets move together, so they are
not fully independent.

## Results

One contract, one position at a time, $7 round trip, one-bar entry delay. Intervals are 95%.

### Nasdaq stream (1,663 evaluated days)

| Run | Trades | Wins | Win rate | Net | Before costs | Avg win | Avg loss | Max drawdown |
|---|---|---|---|---|---|---|---|---|
| V1 profit-first, scold ×2 (primary) | 3,009 | 1,578 | 52.4% (50.7–54.2) | −$20,691.50 | +$371.50 | $53.56 | −$73.52 | $21,963.50 |
| V2 profit-first, no extra scolding | 3,353 | 1,664 | 49.6% (47.9–51.3) | −$29,039.00 | −$5,568.00 | $51.46 | −$67.90 | $30,769.50 |
| V3 win-rate-first, scold ×2 | 3,645 | 2,677 | **73.4% (72.0–74.9)** | −$19,645.50 | +$5,869.50 | $24.12 | −$87.00 | $20,083.00 |
| V4 profit-first, shape only (no features) | 1,655 | 923 | 55.8% (53.4–58.2) | −$16,267.00 | −$4,682.00 | $67.80 | −$107.72 | $16,416.50 |
| V5 win-rate-first, no benching | 5,542 | 4,061 | 73.3% (72.1–74.4) | −$37,691.50 | +$1,102.50 | $20.96 | −$82.93 | $38,777.00 |

### S&P stream (259 evaluated days, fresh learner)

| Run | Trades | Wins | Win rate | Net | Before costs | Avg win | Avg loss | Max drawdown |
|---|---|---|---|---|---|---|---|---|
| V1 profit-first, scold ×2 (primary) | 896 | 347 | 38.7% (35.6–42.0) | −$6,363.25 | −$91.25 | $52.37 | −$44.69 | $6,521.75 |
| V2 profit-first, no extra scolding | 986 | 361 | 36.6% (33.7–39.7) | −$7,399.50 | −$497.50 | $52.65 | −$42.25 | $7,642.00 |
| V3 win-rate-first, scold ×2 | 1,168 | 847 | **72.5% (69.9–75.0)** | −$6,877.25 | +$1,298.75 | $21.17 | −$77.27 | $7,064.00 |
| V4 profit-first, shape only | 342 | 101 | 29.5% (25.0–34.6) | −$3,530.25 | −$1,136.25 | $89.92 | −$52.33 | $3,530.25 |
| V5 win-rate-first, no benching | 1,589 | 1,159 | 72.9% (70.7–75.1) | −$10,130.50 | +$992.50 | $17.31 | −$70.22 | $10,256.50 |

**Bankruptcy, stated plainly.** On the Nasdaq stream all five runs lost more than the $10,000 starting
balance. V5 also did on the S&P stream. These are bankruptcies of an unsized
one-contract book and are recorded as such.

### Taking every signal with one fixed shape (no learning)

| Shape | NQ trades | NQ win rate | NQ net | ES trades | ES win rate | ES net |
|---|---|---|---|---|---|---|
| `net3.0` | 6,782 | 23.5% | −$50,026.50 | 1,847 | 20.5% | −$14,196.50 |
| `net1.4` | 9,684 | 31.7% | −$69,704.50 | 2,702 | 28.8% | −$20,161.50 |
| `net1.0` | 10,960 | 37.1% | −$83,944.50 | 3,137 | 33.7% | −$23,650.25 |
| `wide3_t1.5` | 8,012 | 61.5% | −$60,942.00 | 2,155 | 64.5% | −$14,771.25 |
| `wide3_t1.0` | 9,956 | 69.3% | −$70,658.00 | 2,656 | 70.4% | −$19,110.75 |
| `wide6_t2.0` | 5,253 | 61.2% | −$29,951.00 | 1,231 | 66.2% | −$9,462.00 |

The win rate runs from 21% to 70% across this table with the **same entry signals**. Only the bracket changed.
Every row loses.

### The pre-registered tests

| Test | Nasdaq | S&P | Verdict |
|---|---|---|---|
| **L1** win-rate run reaches 70% on 1,000+ trades | 73.4% on 3,645 | 72.5% on 1,168 | **Supported** (predicted yes) |
| **L2** V1 daily profit above zero | −$12.44/day (−17.67 to −7.15) | −$24.57/day (−37.56 to −11.97) | **Not supported** (predicted no) |
| **L3** V1 beats same-shape random picks, before costs | −0.4 ticks/day (−10.5 to +10.1) | −0.5 ticks/day (−10.1 to +9.5) | **Not supported** (predicted no) |
| **L4** features help V1 (V1 minus V4, pre-cost ticks per trade) | +5.9 (−3.3 to +15.6) | +2.6 (−4.3 to +9.8) | Not distinguishable from zero |
| **L5** scolding (V1 minus V2, net per day) | +$5.02 (+0.92 to +9.19) | +$4.00 (−5.50 to +13.43) | Helped on NQ; unclear on ES |
| **L6** replication | — | — | L1 replicates; L2 and L3 fail on both |

Success required L2 and L3 on both streams. **Result: no edge.**

## The 31 report items

**1. Previous model version.** `cycle-002`. Champion NO-TRADE.

**2. New experimental model version.** `cycle-003`: the adaptive learner (five variants). Champion unchanged.

**3. Exact code changes.** New `mesone/learning/` (bracket shapes, candidate table, adaptive learner);
`mesone/data/hf_nq.py`; per-symbol stop limits in `mesone/strategies/common.py` (MES unchanged);
`mesone/pipeline/run_adaptive.py`; `tests/test_learning.py`. See `CHANGELOG.md`.

**4. Research conducted.** Six bracket shapes on every signal; five learner variants and six fixed-shape
benchmarks on two data streams; six pre-registered tests.

**5. Hypotheses tested.** L1–L6 above (`research/PREREGISTRATION_cycle_003.md`, committed before the run).

**6. Data used.** NQ one-minute 2015–2021 (Hugging Face `mdelcristo/NQ-F_1min_OHLCV_Parquet`, MIT licence) and
the unsealed ES file from cycle 002. Hashes and provenance are in `data/raw/*/PROVENANCE.md`.

**7. Unique historical dates.** 1,726 new NQ dates and 319 ES dates already used in cycle 002. Project total:
2,104 dates.

**8. Unique completed trades.** By the primary run: 3,009 (NQ) and 896 (ES). By the highest-win-rate run: 3,645
and 1,168. The five variants trade the same signals, so their counts must not be added together.

**9. Training examples.** 29,676 signals on NQ and 10,929 on ES, each simulated under six shapes: 156,403 and
49,415 valid shadow outcomes after warm-up. These are repeated views of the same signals, not independent trades.

**10. Number of simulation scenarios.** 22 (five learner runs and six benchmarks on each of two streams).

**11–22. Previous and new headline figures.** The champion is NO-TRADE in both cycles. The table compares the
cycle 002 combined book with the cycle 003 runs on the same S&P days where possible.

| | Cycle 002 combined (ES holdout) | Cycle 003 V1 (ES) | Cycle 003 V3 (ES) | Cycle 003 V3 (NQ) |
|---|---|---|---|---|
| Win rate | 20.5% | 38.7% | 72.5% | 73.4% |
| Net profit | −$5,962.25 | −$6,363.25 | −$6,877.25 | −$19,645.50 |
| Max drawdown | (see cycle 002) | $6,521.75 | $7,064.00 | $20,083.00 |
| Profit factor | (see cycle 002) | 0.74 | 0.72 | 0.77 |
| Expectancy per trade | −$6.83 | −$7.10 | −$5.89 | −$5.39 |
| Realised payoff (avg win ÷ avg loss) | 2.50 (research) | 1.17 | 0.27 | 0.28 |

The day ranges differ (127 holdout days against 259 evaluated days), so the dollar totals are not like for like.
Expectancy per trade is the comparable row: every version loses $5 to $7 per trade, close to the $7 cost.

**23. Execution delay sensitivity.** Not measured this cycle. All runs used the standard one-bar delay.

**24. Increased cost sensitivity.** Not re-simulated. By arithmetic on the same trades (decisions not re-made),
the win-rate-first run breaks even at a cost of **$1.61 per trade on NQ and $1.11 on ES**. Any higher cost loses.
At $4.50 it would have lost about $10,500 on NQ; at $9.50 about $28,800.

**25. Profit concentration.** No profit to concentrate. V1 and V3 lost money in every calendar year on NQ.

**26. Statistical significance.** The losses are solid: every daily-profit interval on both streams lies wholly
below zero. The 73% win rate is solid too (72.0–74.9). No test of skill has an interval above zero except the
scolding comparison on NQ.

**27. Software tests passed.** 710 passed, 1 expected failure (open cosmetic finding F-03), 0 failed. The
independent auditor re-derived all 8,718 trades of V1 and V3 from raw bars: 0 failures, 387 heuristic warnings,
0 mismatches with the learner's own bookkeeping. The run was executed twice and reproduced every figure exactly.

**28. Remaining weaknesses.** `KNOWN_WEAKNESSES.md`. New: the $7 cost is 14 ticks on MNQ and may overstate real
micro-Nasdaq costs; this has not been verified. The learner is a simple model. 100,000 one-at-a-time trades
cannot be produced from the data held.

**29. New discoveries.** `DISCOVERIES.md`, D15 to D18.

**30. Whether the challenger qualifies for promotion.** No. Not submitted. NO-TRADE stays.

**31. Next most valuable research direction.** The entries are the problem, not the bracket or the learning
rule. Three datasets now agree that these six setups earn about nothing before costs. The most useful next
steps are (a) test the owner's own bot, whose rules I have not seen, inside this harness; (b) test setups that
trade far less often for much larger moves, so $7 is a small share of each trade; (c) verify real micro-contract
costs. NQ 2022–2025 stays sealed for a final test of anything that survives.

## Did the bot actually learn?

Yes, in the narrow sense, and it shows in three places.

- **It learned which bracket wins most.** The win-rate-first run started at 63% wins in 2015 and reached 76% in
  2021, settling on `wide3_t1.0` for 77% of its trades.
- **It learned to trust its own estimates.** Its average predicted win chance was 73% on both streams; the
  realised rate was 73.4% (NQ) and 72.5% (ES). The estimates were honest.
- **Scolding made it more careful.** With the 2× scold it took 10% fewer trades on NQ and lost $8,347.50 less.

What it did not learn is the one thing that makes money: **which trades will win more often than their bracket
predicts.** Chosen trades did no better than random trades of the same shape (L3).

## Addendum 003b — the same learner locked to 3:1

The owner's rule is 3:1 reward-to-risk, so the 73% result above does not count as the bot's result. This run
uses **only** the 3:1-after-costs bracket. Registered in the pre-registration addendum (commit `d16614a`) before the run. Figures: `reports/cycle_003/results_3to1.json`.

At 3:1 after costs a trade must win **25%** of the time to break even. With no skill these signals win about 19%.

| Run | NQ trades | NQ win rate | NQ net | ES trades | ES win rate | ES net |
|---|---|---|---|---|---|---|
| Take every 3:1 signal (no learning) | 6,782 | 23.5% | −$50,026.50 | 1,847 | 20.5% | −$14,196.50 |
| T1 profit-first (primary) | 448 | 22.5% (18.9–26.6) | −$5,038.00 | 391 | 21.0% (17.2–25.3) | −$4,132.00 |
| T2 win chance ≥ 30% | 1,016 | 21.4% (19.0–24.0) | −$13,290.00 | 219 | 18.7% (14.1–24.4) | −$2,955.50 |
| T3 win chance ≥ 35% | 500 | 23.4% (19.9–27.3) | −$6,868.50 | 156 | 21.8% (16.0–28.9) | −$1,374.50 |
| T4 win chance ≥ 40% | 350 | 24.6% (20.4–29.3) | −$3,774.00 | 106 | 17.9% (11.8–26.3) | −$1,580.75 |
| T5 win chance ≥ 50% | 76 | 25.0% | −$971.50 | 4 | 25.0% | −$100.50 |

T5 has too few trades to interpret (registered rule: fewer than 100).

- **M1 (T1 profitable): not supported.** −$3.03 per day (−5.24 to −0.94) on NQ; −$15.95 (−26.72 to −6.24) on ES.
- **M2 (a win rate reliably above 25%): not supported.** No run's lower bound is above 25% on either stream.
- **M3 (does being pickier help):** barely on NQ (21% → 23% → 25%) and not on ES. When the bot said "40% or
  better" the trades won 25% on NQ and 18% on ES. **Its confidence was not real.**

**What the learner did achieve at 3:1:** it lost about a tenth as much as taking everything, by refusing 93% of
the trades. It was scolded 347 times and praised 101 times on NQ and benched ten setups. That is the learning
working as designed. It is damage control, not an edge.

**The highest honest 3:1 win rate with at least 300 trades is 24.6%** (NQ, T4). Realised wins were also only
about 2.2 times the losses, not 3, because trades closed at the end of the session before reaching target, so
the real break-even was nearer 31%.

Independent audit of all 839 T1 trades: 0 failures, 0 mismatches, 6 heuristic warnings.

### Why 75% at 3:1 will not appear

A 75% win rate at 3:1 means gaining 3 on three trades in four and losing 1 on the fourth: an average of +2 times
the risk on every trade. Risking 1% per trade, an account would double about every 35 trades. Nothing in public
market data supports that, and no amount of praise or scolding can find a pattern that is not there. A
believable 3:1 system wins 30% to 40% and is very good at 40%. The honest target for this project at 3:1 is
**clearing about 31% after costs on data it has never seen**, and the bot is at 21–25%.

## Disclosures

- The pre-registration and code were committed (`398c81d`) before the run. The push completed during the same
  minute the run started, after two failed attempts caused by a temporary server error.
- L4 was registered "with an interval". The first run omitted that interval. It was added and the run repeated;
  all earlier figures were identical. The L5 interval was added at the same time and was not registered (L5 was
  registered as descriptive).
- Before registration, 3,000 NQ signals were simulated once with a 0.33 reward-to-risk bracket to time the
  simulator. That run showed a 46.7% win rate and informed the choice of wide-stop shapes. It is disclosed in the
  pre-registration.
- The 127 ES days held out in cycle 002 are part of the ES stream here. They are no longer unseen.
- The dashboard was not rebuilt for this cycle; `reports/dashboard.html` still shows cycle 002.
- Nothing was typed in by hand. Every figure comes from `reports/cycle_003/results.json`.

## WHAT I LEARNED ABOUT TRADING TODAY

### 1. Win rate is a dial, not a score

The same signals won 21% of the time with one bracket and 70% with another. To win more often, move the target
closer and the stop further away. That is all it takes, and it costs exactly as much as it gives: wins shrink
and losses grow. A 73% win rate with $24 wins and $87 losses is worse than a 21% win rate with large wins.

**The number that matters is win rate against break-even win rate.** Break-even is
loss ÷ (loss + win). For this bot that is 87 ÷ (87 + 24) = 78%. It won 73%. It lost.

This is the right way to judge any bot, including one that reports 58%. If its average win is 1.4 times its
average loss, break-even is 1 ÷ 2.4 = 42% and 58% would be excellent. If its wins are smaller than its losses,
58% can be a losing record.

### 2. Praise and punishment cannot create information

Scolding a learner makes it cautious. It stops repeating what has been failing. That is useful and it showed:
the scolded bot lost less. But a learner can only find patterns that exist in what it is shown. Here the
signals carry almost no information about what happens next, so there was nothing for the praise to reinforce.
Harder scolding of a bot with no edge has one end state: it stops trading. That is the NO-TRADE champion.

### 3. Costs decide everything when the edge is small

Before costs the best run made $1.61 per trade. Costs were $7. A strategy that trades two to four times a day
for a tiny average gain is a machine for paying fees. The realistic paths are a much larger gain per trade or
far fewer trades.

### 4. A hundred thousand trades cannot be conjured

Seven years of Nasdaq data produced about 3,600 one-at-a-time trades from these setups. Reaching 100,000 honest
trades would need roughly 25 times more independent market history, more markets, or much more frequent
signals. Re-running the same days many times is not a substitute: it is the same evidence counted again.
