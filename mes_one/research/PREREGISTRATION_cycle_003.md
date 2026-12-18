# Pre-registration — cycle 003: a high-win-rate adaptive learner

Written 2026-12-18, **before the learner or any of the new trade shapes was run on real data.**

## What the owner asked for

"Make it as close as possible to 75% win rate in 100k trades", and make the bot "learn from each mistake",
scolded for each mistake and praised for each profit, so that it learns and adapts.

The owner also said "improve it" when asked whether research may go below the 3:1 rule. This cycle therefore tests
trade shapes with less than 3:1 reward-to-risk **in simulation**. The 3:1 shape stays in the menu and the project's
default profile is unchanged.

## What is already known and must be said first

- Win rate is mostly a choice of trade shape. A target one third as far away as the stop is hit about 75% of the
  time by a market with no pattern at all. That shape then loses three times as much as it wins.
- Cycles 001 and 002 found that the six entry signals earn nothing before costs. A learner cannot create an edge
  that is not in its inputs.
- 100,000 one-position-at-a-time trades cannot be reached with the data available. The count achieved is reported
  as it is.

## Disclosure

While timing the simulator, 3,000 ES research-set signals were run once with a 0.33 net reward-to-risk bracket
(not one of the shapes below). It produced a 46.7% win rate. Nothing else was looked at.

## Data

| Stream | Days | Role |
|---|---|---|
| NQ one-minute, 2015–2021, MNQ economics (`data/raw/hf_nq_1min/`) | about 1,726 tradable | main run |
| ES one-minute, 2020-11 to 2024-02, MES economics as a proxy (unsealed part) | 319 tradable | replication, fresh learner |
| **NQ 2022–2025** | about 868 | **sealed, not loaded** |
| **ES 2024-02-13 to 2024-07-19** | 106 | **sealed, not loaded** (unchanged from cycle 002) |

Tradable days and roll exclusions follow cycle 001's rule for NQ and cycle 002's rule for ES.
MNQ stop-size limits are four times the MES limits in ticks (24 to 320).

## Candidates and trade shapes

Candidates: every signal of `retest_plain`, `orb`, `vwap_reversion`, `failed_breakout`, `trend_pullback`
(`trend_retest` is a subset of `retest_plain` and is left out). Signals and features are unchanged from cycle 001.

Shapes (`mesone/learning/geometry.py`), all with $7 costs, one-bar entry and exit delay, stop-first, target through
by one tick, flat by 15:55 ET:

| Shape | Stop | Target | No-skill win chance |
|---|---|---|---|
| net3.0 | strategy's own | 3:1 after costs | about 18% |
| net1.4 | strategy's own | 1.4:1 after costs | about 35% |
| net1.0 | strategy's own | 1:1 after costs | about 42% |
| wide3_t1.5 | 3× the strategy's stop distance | 1.5× that distance | about 67% |
| wide3_t1.0 | 3× | 1.0× | about 75% |
| wide6_t2.0 | 6× | 2.0× | about 75% |

A win is a trade with net profit above zero after costs, as everywhere in this project.

## The learner (`mesone/learning/adaptive.py`), all settings fixed now

Each day: predict, decide, then learn from the day's outcomes (so every decision is out of sample).
60-day burn-in with no trading. One position at a time. Settings are the defaults of `LearnerConfig`.

- **Praise and scolding:** a winning trade earns +R; a losing trade earns 2 × R (negative). Each
  strategy-and-shape pair keeps a fading average of these. Below −0.05 after 30 trades it is benched, and returns
  only when its last 100 paper results average above zero.
- **Model:** win chance = the shape's no-skill chance, adjusted by strategy and by decision-time features, updated
  after every outcome, with double weight on the bot's own losing trades. Probabilities are re-calibrated daily.

Runs (five, no others):

| Run | Policy | Scolding | Purpose |
|---|---|---|---|
| V1 | profit-first: take a trade only if predicted expectancy > 0.02R; among those, the shape most likely to win | 2× | **primary** |
| V2 | profit-first | 1× (none) | does scolding help? |
| V3 | win-rate-first: take a trade if predicted win chance ≥ 70% | 2× | the owner's 75% aim, with benching |
| V4 | profit-first, shape only (no market features) | 2× | baseline: what bracket arithmetic alone achieves |
| V5 | win-rate-first, benching off | 2× | what chasing win rate alone costs |

Benchmarks: take every candidate of one shape, one position at a time, for each shape.

## Hypotheses

- **L1 (win rate).** V3 or V5 wins at least 70% of at least 1,000 trades on the NQ stream.
  *Prediction: yes, from the shape alone.*
- **L2 (profit).** V1's daily net profit is positive with a day-block 95% interval above zero on the NQ stream.
  *Prediction: no.*
- **L3 (skill).** V1's trades earn more **before costs, in ticks,** than the same number of trades of the same
  shapes picked at random: day-block 95% interval above zero. *Prediction: no.*
- **L4 (features).** V1 earns more per trade before costs than V4. *Reported with an interval; no prediction.*
- **L5 (scolding).** V1 against V2: net profit, trades taken and drawdown. *Descriptive.*
- **L6 (replication).** L1 to L3 on the ES stream with a fresh learner. A finding counts only if it holds on both.

Also reported, descriptive: for every shape, the win rate, profit before costs and profit after costs of all
candidates (the "frontier" between win rate and payoff).

## What would count as success

L2 and L3 both true on NQ **and** on ES. Anything less is reported as "no edge". A high win rate with a negative
expectancy is not a success and will not be described as one.

## Champion

NO-TRADE stays. If L2 and L3 hold on both streams, the learner is registered as a challenger and the next step is
a single validation on the sealed NQ and ES data, agreed with the owner first.

## Multiple-testing account

Five learner runs and six benchmarks on two streams. Only V1 bears on L2 and L3.

---

# Addendum 003b — the learner restricted to 3:1 (written 2026-12-18, after the cycle 003 results, before this run)

## Why

After seeing the cycle 003 result the owner said the bot "should be 3:1". The 73% win rate came from brackets
far below 3:1, which the owner does not accept. This addendum runs the same learner with **only** the 3:1-after-
costs bracket (`net3.0`). Nothing else changes: same streams, same signals, same warm-up, same costs, same
learner settings, same sealed data.

## What is already known and must be said first

- At 3:1 after costs the break-even win rate is 25%. A 75% win rate at 3:1 would mean earning twice the risk on
  the average trade. No such result is expected and none will be manufactured.
- Cycle 003 already showed these signals at 3:1: 23.6% wins over all candidates and 23.5% one at a time on NQ;
  20.5% on ES. The cycle 003 primary run took 225 (NQ) and 284 (ES) 3:1 trades among other shapes.

## Runs (all with scold factor 2.0, shape `net3.0` only)

| Run | Rule for taking a trade |
|---|---|
| T1 (primary) | profit-first: estimated profit after costs is positive |
| T2 | estimated win chance at least 30% |
| T3 | estimated win chance at least 35% |
| T4 | estimated win chance at least 40% |
| T5 | estimated win chance at least 50% |

Benchmark: take every 3:1 candidate, one position at a time.

## Hypotheses

- **M1 (profit).** T1's daily net profit has a day-block 95% interval above zero on both streams. *Predicted: no.*
- **M2 (win rate above break-even).** Some run wins more than 25% with a Wilson 95% lower bound above 25% on at
  least 300 trades, on both streams. *Predicted: no.*
- **M3 (does selectivity work).** Realised win rate rises from T2 to T5. *Descriptive. A run with fewer than 100
  trades is reported and not interpreted.*

Success: M1 on both streams. Five runs on two streams; only T1 bears on M1.
