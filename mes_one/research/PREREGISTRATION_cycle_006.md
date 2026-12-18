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

## Runs 2 and 3

To be registered below before each is executed. Intended: run 2 examines the frozen rule on 2026 futures data
never loaded by this project; run 3 is decided after run 2.
