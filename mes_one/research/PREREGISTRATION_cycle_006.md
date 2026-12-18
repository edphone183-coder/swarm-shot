# Pre-registration — Cycle 006: the overnight premium, with a stop and a 3:1 target

Written 2026-12-18. The owner has allowed three more runs with full control. This file fixes run 1 before it is
executed. Runs 2 and 3 will be registered here before each is executed.

## Why change direction

Five cycles of intraday entry rules ended at or below break-even. Their gross edge was about the size of the
trading cost. This cycle tests the largest well-documented effect in US index futures instead: over decades,
most of the index's return was earned while the cash market was closed (the "overnight premium"). One trade per
night and a larger expected move per trade make a fixed $7 cost a smaller share.

## What this is and is not

It is a **long-only risk premium**: it earns when the market drifts up overnight and loses when it falls. It is
not a prediction of direction, and a rising decade flatters it. To keep that honest the run includes a short
placebo, a daytime comparison, and results year by year including the falling market of 2022.

## Disclosure

- NQ 2015–2025 has been loaded in earlier cycles for other rules. **No overnight-return statistic, and no
  outcome of any overnight or all-day holding rule, has been computed on any market data in this project.** The
  hypothesis comes from published research, not from this data.
- One data-quality check was run before writing this file, on prices only: where contract-roll jumps sit in the
  NQ file. They sit at the 18:00 reopen (for example +1.2% to +1.4% each quarter in 2023–2024). The rule enters
  at 18:14 or later, after that jump, and the roll night is excluded by the project's existing roll exclusion.
  The file also has data holes in June 2025; positions are never held across a hole.
- The rule below has no tuned setting. Each number was chosen for the stated reason before any test.

## The rule (`mesone/sessions/night.py`)

- **Window:** 18:00 to 09:30 New York time. **Entry:** long, decided at the close of the first bar opening at
  18:14–18:23 (after the thin first minutes of the reopen), filled at the next bar's open plus the standard
  one-bar delay.
- **Stop:** half the usual overnight range below the entry, where the usual range is the median high-to-low range
  of the same window over the previous 20 trading days. *Reason: under a random walk a stop at that distance is
  hit on roughly four nights in ten; a full-range stop would put 3–5% of a $10,000 account at risk per contract.*
- **Target:** 3:1 after costs. *It will seldom be reached in one night. Most trades will end at the time exit.
  The realised win/loss ratio will be reported beside the planned 3:1.*
- **Exit:** stop, target, or 09:25 at the latest. Never held across a data gap of more than 30 minutes.
- One contract, $7 round trip, conservative fills. No entries on excluded days.

## Runs

| Run | What it is |
|---|---|
| **night_long (primary)** | the rule above, every night |
| night_short (placebo) | the mirror image; expected to lose |
| day_long, day_short (comparison) | the same rule in New York hours (09:30–16:00, entry from 09:44, out by 15:55) |
| learner | the praise-and-scold learner (unchanged) choosing each night between long, short and no trade, with session, multi-timeframe, news-schedule inputs and what the previous session did |

Data: NQ 2015-01 to 2025-07 with MNQ economics (main); ES 2020-11 to 2024-02 with MES economics (replication;
this file has few overnight bars). First 60 trading days skipped. The ES vault stays sealed.

## Hypotheses

- **O1 (primary).** night_long's daily net profit on NQ has a day-block 95% interval above zero. *Predicted: yes,
  about 60%.*
- **O2 (placebo).** night_short loses money on NQ. *Predicted: yes.*
- **O3 (night against day).** night_long earns more than day_long on NQ. *Predicted: yes.*
- **O4 (replication).** night_long's net profit on ES has the same sign as on NQ. *Predicted: yes, weakly.*
- **O5 (learner).** Learner against always-long. *Descriptive.*

**Verdict for run 1, on NQ night_long:** CONFIRMED if O1 and O2 both hold; ENCOURAGING, NOT PROVEN if net profit
is above zero but O1's interval includes zero; FAILED otherwise.

Also reported: win rate, average win and loss, realised payoff, share of trades ending at stop, target and time,
average dollar risk per trade, drawdown, result by year, cost sensitivity, and an independent re-derivation of
every trade.

## Run 1 — result (recorded before run 2 was designed)

**FAILED.** NQ, 2,534 days: night_long 2,411 trades, 44.7% wins, **+$11,834 before costs, −$5,043 after** the $7
fee; daily interval −$6.97 to +$2.96. night_short −$28,653. day_long +$9,705 before costs, −$8,033 after. ES:
night_long −$1,488. The learner did worse than always-long (−$10,187). O1 no, O2 yes, O3 yes, O4 yes.
Only 2% of trades reached the 3:1 target; most ended at the morning time exit, so the realised win/loss ratio was
1.19, not 3.

What it shows: the long side earns money before costs in both halves of the day and the short side loses. The
rule failed because it paid $7 on 2,411 separate trades ($16,877) to collect $11,834.

## Run 2 — registered before execution: hold for days, pay the fee less often

**Idea.** Keep the long side, but hold a position across days until the stop, the 3:1 target or a trend change
ends it. Expected about 30 trades a year instead of 250, and trades that actually run to the stop or the target.

**What this is.** Still a long-only risk premium with a published trend filter (price above its 200-day average).
It makes money when the index rises and is expected to make less than simply holding the index in a strong bull
market. It is not a prediction engine. The report must compare it with just holding one contract.

**Disclosure.** Designed after seeing run 1 on the same NQ data, and motivated by it; the long-side drift is
therefore known to be positive in this data. No multi-day holding result and no trend-filter result has been
computed on any market data. One prices-only check was run before this registration: the 77 session-break jumps
of 0.5% or more in the NQ file. 18 fall inside the roll weeks the rule stays out of; the other 59 are weekend or
evening news gaps (for example March 2020, February 2022, April 2025) and are real risk the rule must bear.

**The rule (`mesone/sessions/swing.py`), no tuned settings:**

- Trend is up when yesterday's close is above the average of the last 200 daily closes (at least 100). *The
  standard published filter.*
- `swing_long`: when trend is up and no position is open, buy at the evening decision bar (first bar opening
  18:14–18:23 New York time, the same bar as run 1). Stop one usual daily range below the entry (median range of
  the previous 20 days). *One normal day against the position.* Target 3:1 after costs. Closed when the trend
  turns down. A gap through the stop is filled at the worse opening price.
- Nothing is held through a contract-roll week (from the afternoon before the ninth calendar day ahead of each
  quarterly expiry until the expiry session ends), so no contract-switch jump is ever counted as profit.
- One contract, $7 round trip, conservative fills.

| Arm | What it is |
|---|---|
| **swing_long (primary)** | the rule above |
| swing_short (placebo) | mirror image while trend is down; expected to lose |
| hold_long (comparison) | the long rule with no trend filter |
| swing_long + learner | the praise-and-scold learner choosing which swing_long entries to take (descriptive) |
| just holding one contract | price change outside roll weeks, with four round-trip fees a year |

Data: as run 1. First 120 trading days skipped. ES vault stays sealed.

**Hypotheses.** Q1 swing_long's daily net profit on NQ has a 95% day-block interval above zero (*predicted: yes,
65%*). Q2 swing_short loses (*yes*). Q3 the filter beats no filter (*unsure*). Q4 swing_long beats just holding
(*predicted: no on profit; yes on drawdown*).

**Verdict for run 2:** PASSED ON SEEN DATA if Q1 and Q2 hold; ENCOURAGING, NOT PROVEN if net profit is above zero
but the interval includes zero; FAILED otherwise. A pass here is not proof: the data has been seen and the market
rose fivefold. Proof needs run 3.

**Also reported:** win rate, realised payoff, share ending at stop/target/forced exit, days held, dollar risk per
trade and as a share of $10,000, drawdown, by year, cost sensitivity, largest days, and the independent audit.

## Run 2 — result (recorded before run 3 was registered)

**PASSED ON SEEN DATA.** NQ with MNQ economics, 2,474 days (2015-06-26 to 2025-07-24), one contract, $7 fee:

| Arm | Trades | Wins | Net | Worst drawdown |
|---|---|---|---|---|
| **swing_long** | 314 | 118 (37.6%) | **+$25,241** | $5,190 |
| swing_short (placebo) | 105 | 25 (23.8%) | −$6,604 | $8,725 |
| hold_long (no filter) | 388 | 142 (36.6%) | +$29,732 | $13,808 |
| just holding one contract | — | — | +$32,244 | $13,289 |

swing_long daily net $10.20 (95% interval $0.93 to $19.73); realised win/loss ratio 2.36; 23% of trades reached
the 3:1 target; three losing years (2016, 2018, 2022). Q1 yes, Q2 yes, Q3 no, Q4 no on profit and yes on
drawdown. ES (199 days): swing_long +$289 on 20 trades. Independent audit: 0 failures. No trade was held through
a roll week.

**An error found in run 2's learner arm.** The learner was written for trades that end the same day. On
multi-day trades it (a) opened a new position while an earlier one was still open and (b) graded each trade at
the end of its entry day, before the trade had finished. Its run-2 figures (NQ 208 trades, +$35,874; ES 29
trades, +$5,660) are therefore **invalid and are not a result**. They stay in `results_run2.json` as a record.
The three rule arms do not use the learner and are unaffected. The learner now has a multi-day mode (one
position at a time across days; nothing is learned from a trade until it is over), with tests.

## Run 3 — registered before execution

**Part A — examination on unseen data.** The run-2 code, unchanged, on 2026 contracts from a sample this project
has never simulated on (`data/raw/hf_lynx_sample/PROVENANCE.md`): NQ, ES and RTY with micro-contract economics
(MNQ, MES, M2K), evaluated from 2025-12-22 to 2026-07-10 (143 trading days each). Arms: swing_long (primary),
swing_short, hold_long, and just holding. No learner. Only prices and bar counts of this sample have been looked
at, to build the loader.

- The trend average needs 100 daily closes with at least 60 bars. In this sample that is first met on 2026-02-10
  (NQ), 2026-02-06 (ES) and 2026-03-19 (RTY); swing_long cannot trade before then. Nothing is spliced in to
  change this.
- **This examination is too small to prove anything**: about four to five months, three markets that move
  together, perhaps 30 trades. It can contradict run 2; it cannot confirm it.
- **Verdict:** CONSISTENT (too small to prove) if swing_long's net profit summed over the three markets is above
  zero at $7; NOT CONSISTENT otherwise. The pooled daily interval is reported with it. *Predicted: consistent,
  55%.* The promotion rules are unchanged: nothing is promoted on this sample.

**Part B — corrected learner on seen data (descriptive).** Run 2 repeated on NQ 2015–2025 and ES with the
corrected learner. The three rule arms must reproduce run 2 exactly. *Predicted: the learner will not beat
taking every entry.*

**Part C — a $10,000 account on the swing_long trades (descriptive, whole contracts only).** Three sizing rules:
one contract always; the project's standing limit (0.5% of the account, at most $100, per trade); and 2% of the
account per trade. The second is the project's risk rule. The first and third exceed it and are shown only to
answer "what would $10,000 have become"; they are not recommendations and change no risk control.

## Run 3 — result

**Part A: CONSISTENT (too small to prove).** swing_long on 2026 contracts: NQ 11 trades +$6,483.00; ES 13 trades
−$21.00; RTY 9 trades +$1,808.00. Pooled 33 trades, 13 wins, **+$8,270.00**, daily +$62.18 (−54.95 to +199.11).
Short placebo −$4,493.75. Just holding +$14,870.13. Audit: 102 trades, 0 failures.

**Part B.** Corrected learner on NQ: 104 trades, 30.8% wins, −$185.50, against +$25,241.00 for every entry. The
three rule arms reproduced run 2 exactly.

**Part C.** $10,000 on the 314 NQ trades: the project limit allowed 0 trades; 2% risk ended at $14,164.50 (160
trades); one contract always ended at $35,241.00 with a 22.1% drawdown and single risks up to 8.1% of the account.

No deviation from the registration in any of the three runs. The 2026 sample is now seen.
