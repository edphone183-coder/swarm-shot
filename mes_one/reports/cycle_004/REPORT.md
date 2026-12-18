# MES One — Cycle 004 report: sessions, news and new entries at 3:1

Date: 2026-12-18. Simulation only. No broker, no orders, no credentials.

## PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE

The official win rate needs 120,000 legitimate out-of-sample trades. The primary run here has 937.

## The result in six lines

1. **Everything here is 3:1 after costs.** No lower reward-to-risk shape was used.
2. **Best 3:1 result so far.** On Nasdaq 2015–2021 the learner won **35.5%** of 701 trades (it was 22.5% in
   cycle 003b) and lost $3,259.50 over seven years with one micro contract. That is close to break-even but
   still a loss. Its daily result is no longer distinguishable from zero: −$1.89 (−4.34 to +0.63).
3. **It did not hold on the S&P data.** There the learner won 28.8% of 236 trades and lost $3,110.75.
4. **One piece made money after costs on Nasdaq: the noise-band rule in New York hours.** Taking every such
   signal: 775 trades, 38.8% wins, **+$3,446.50** after costs. On S&P the same rule earned +$550.00 before costs
   and −$521.00 after, on only 153 trades. This is a lead, not a finding.
5. **Sessions differ, as the owner expected.** Asia hours are quiet and lost money with both rules. New York
   hours move about 2.7 times as much per minute and carried all of the gains.
6. **News inputs did not help.** The learner without them did slightly better. Scolding helped on Nasdaq and not
   on S&P.

**Champion: NO-TRADE stays.** The pre-registered profit test failed on both streams.

## What was built

- **Three sessions** in New York time: Asia 18:00–03:00, London 03:00–09:30, New York 09:30–16:00. One position
  at a time; every trade is closed before its session ends.
- **Session and multi-timeframe inputs** (18): which session, how far through it, how busy it is against the
  same session's last 20 days, momentum over 5, 15, 60 and 240 minutes, position in the session range, distance
  from session VWAP and others. All are measured in units of recent volatility, so a quiet night and a fast
  morning are on one scale.
- **News inputs** (11) from a public economic-calendar snapshot: FOMC, CPI and jobs-report days, counts of
  high-impact releases, and how far the CPI and jobs figures were from forecast. A figure is used only from its
  release time. This is scheduled economic news, not live headlines.
- **Two entry rules that work in any session,** each scored separately per session so the learner can bench a
  rule in Tokyo hours while trading it in New York hours:
  `sorb` (break of the session's first 30 minutes) and `noise` (noise-band momentum, adapted from published
  research).
- **A research note** on published intraday strategies and on why trading bots fail
  (`knowledge/research_notes/`), from web search. It is third-party, unverified, and none of its numbers has
  been reproduced here.

The learner itself (praise, scolding ×2, benching) is unchanged from cycle 003.

## How the sessions behave (measured)

| Session | NQ: average one-minute move | NQ: volume per minute | ES: average one-minute move | ES: volume per minute |
|---|---|---|---|---|
| Asia | 7.3 ticks | 53 | 3.0 ticks | 139 |
| London | 9.8 ticks | 121 | 5.0 ticks | 468 |
| New York | 19.5 ticks | 760 | 9.6 ticks | 3,222 |

## Results (3:1 after costs, one contract, $7 round trip, one-bar delay)

### The learner

| Run | NQ trades | NQ win rate | NQ net | ES trades | ES win rate | ES net |
|---|---|---|---|---|---|---|
| S1 learner, scold ×2 (primary) | 701 | 35.5% (32.1–39.1) | −$3,259.50 | 236 | 28.8% (23.4–34.9) | −$3,110.75 |
| S2 without extra scolding | 974 | 33.0% (30.1–36.0) | −$6,804.50 | 302 | 29.5% (24.6–34.8) | −$2,459.00 |
| S3 without news inputs | 699 | 36.6% (33.1–40.3) | −$1,362.00 | 170 | 27.1% (20.9–34.2) | −$2,206.25 |
| Take every signal (no learning) | 6,064 | 31.8% | −$33,594.00 | 1,329 | 27.0% | −$11,918.00 |

S1 on NQ: average win $76.91, average loss $49.58, so break-even was 39.2%; it won 35.5%. Before costs it earned
+$1,647.50. Largest drawdown $3,838.00 (38% of a $10,000 account). The take-everything book lost more than
$10,000 on both streams and is recorded as bankrupt.

### By rule and session — take every signal, one position at a time

| Rule and session | NQ trades | NQ win rate | NQ net | NQ before costs | ES trades | ES win rate | ES net | ES before costs |
|---|---|---|---|---|---|---|---|---|
| noise, New York | 775 | 38.8% | **+$3,446.50** | +$8,871.50 | 153 | 32.7% | −$521.00 | +$550.00 |
| noise, London | 741 | 31.6% | −$3,811.00 | +$1,376.00 | 168 | 25.0% | −$2,509.75 | −$1,333.75 |
| noise, Asia | 757 | 30.5% | −$7,460.00 | −$2,161.00 | 77 | 31.2% | −$732.75 | −$193.75 |
| sorb, New York | 1,617 | 32.1% | −$11,329.00 | −$10.00 | 278 | 30.2% | −$1,873.50 | +$72.50 |
| sorb, London | 1,177 | 28.5% | −$8,824.00 | −$585.00 | 325 | 28.3% | −$2,862.50 | −$587.50 |
| sorb, Asia | 997 | 31.2% | −$5,616.50 | +$1,362.50 | 328 | 20.4% | −$3,418.50 | −$1,122.50 |

The learner's own noise-in-New-York trades: 193 on NQ, 42.0% wins, +$1,985.50; 52 on ES, 25.0%, −$564.00
(fewer than 100 trades, not interpreted).

### The pre-registered tests

| Test | Nasdaq | S&P | Verdict |
|---|---|---|---|
| **N1** learner's daily profit above zero | −$1.89 (−4.34 to +0.63) | −$9.69 (−16.95 to −3.05) | **Not supported** (predicted no) |
| **N2** new entries earn before costs | +10.2 ticks/day (−0.3 to +20.9) | −6.5 (−15.5 to +2.1) | **Not supported** |
| **N3** learner picks better than average | +0.7 ticks/day (−4.2 to +5.5) | −3.2 (−8.9 to +2.0) | **Not supported** (predicted no) |
| **N4** news helps (S1 minus S3, net per day) | −$1.10 (−3.01 to +0.80) | −$2.82 (−8.73 to +2.92) | No benefit found |
| **N5** scolding helps (S1 minus S2, net per day) | +$2.05 (+0.13 to +3.95) | −$2.03 (−7.44 to +3.14) | Helped on NQ, not on ES |
| **N6** sessions | New York best, Asia worst | New York best | Descriptive |

Success required N1 on both streams. **Result: no edge established.** The noise rule in New York hours is named
as the lead for the next cycle; no more is claimed. It was one of six arms, it was not tested with its own
interval, and it did not make money after costs on the S&P stream.

## The 31 report items

**1. Previous model version.** `cycle-003`. Champion NO-TRADE.
**2. New experimental model version.** `cycle-004`: session-aware, news-aware learner at 3:1. Champion unchanged.
**3. Exact code changes.** New `mesone/sessions/` (clock, features, entry rules), `mesone/ingestion/econ_news.py`,
`mesone/pipeline/run_sessions.py`, `tests/test_sessions.py`, `tests/test_econ_news.py`. See `CHANGELOG.md`.
**4. Research conducted.** Web research on published strategies and bot failures; three sessions; two new entry
rules; news inputs; three learner runs and a benchmark on two streams.
**5. Hypotheses tested.** N1–N6 (`research/PREREGISTRATION_cycle_004.md`, committed as `7c27512` before the run).
**6. Data used.** The same NQ and ES files as cycle 003, now all hours, plus an economic-calendar snapshot
(`data/raw/hf_econ_calendar/PROVENANCE.md`). All third-party and unverified.
**7. Unique historical dates.** No new dates: 2,104 in the project. New this cycle: the overnight hours of them.
**8. Unique completed trades.** Primary run: 701 (NQ) and 236 (ES). Take-everything book: 6,064 and 1,329.
**9. Training examples.** 9,456 signals on NQ (8,611 filled) and 2,363 on ES (2,048 filled).
**10. Number of simulation scenarios.** 8 (three learner runs and one benchmark on each of two streams).
**11–22. Previous and new headline figures** (primary learner at 3:1, cycle 003b → cycle 004):

| | NQ before | NQ now | ES before | ES now |
|---|---|---|---|---|
| Win rate | 22.5% | 35.5% | 21.0% | 28.8% |
| Net profit | −$5,038.00 | −$3,259.50 | −$4,132.00 | −$3,110.75 |
| Max drawdown | $5,268.50 | $3,838.00 | $4,255.75 | $3,172.75 |
| Profit factor | 0.65 | 0.85 | 0.62 | 0.57 |
| Expectancy per trade | −$11.25 | −$4.65 | −$10.57 | −$13.18 |
| Realised payoff | 2.23 | 1.55 | 2.35 | 1.41 |

The planned bracket is still 3:1. The realised payoff fell because wider stops and session-end exits close more
trades before the target. Win rate must always be read beside it.

**23. Execution delay sensitivity.** Not measured this cycle (one-bar delay throughout).
**24. Increased cost sensitivity.** Not re-simulated. By arithmetic on the same trades, the NQ learner breaks even
at $2.35 per trade and the NQ noise-in-New-York book at $11.45.
**25. Profit concentration.** The learner on NQ made money in 2017, 2019 and 2020 and lost in the other four
years. The noise-in-New-York gain has not been checked for concentration.
**26. Statistical significance.** No profit claim is supported. The NQ learner's loss is no longer significant;
the ES learner's loss is.
**27. Software tests passed.** 720 passed, 1 expected failure, 0 failed. The independent auditor re-derived all
8,330 learner and benchmark trades from raw bars: 0 failures, 0 warnings, 0 mismatches.
**28. Remaining weaknesses.** `KNOWN_WEAKNESSES.md`. New: overnight costs are assumed equal to daytime costs;
session boundaries ignore London and Tokyo clock changes; the calendar file has poor timestamps; the published
rules were taken from secondary sources.
**29. New discoveries.** `DISCOVERIES.md`, D20 to D23.
**30. Whether the challenger qualifies for promotion.** No. NO-TRADE stays.
**31. Next most valuable research direction.** Test the noise rule in New York hours alone, with its rules
frozen, on data never used. The sealed NQ 2022–2025 file is the only such data and can be used once. Secondary
sources say this published effect weakened after 2024, which is exactly what that test would show.

## Disclosures

- Pre-registration and code were committed and pushed (`7c27512`) before any cycle 004 signal was simulated on
  market data. Before that, the feature code was run once on NQ 2019 for the session table (prices only).
- The noise rule is an adaptation, not a replication: the paper uses the nearer of band and VWAP as a trailing
  stop with no fixed target; this cycle uses the further one and a fixed 3:1 bracket.
- Six rule-and-session arms were examined. Picking the best one afterwards overstates it.
- The ES file has fewer overnight bars than the NQ file, so its Asia and London counts are small.
- The dashboard was not rebuilt. Every figure comes from `reports/cycle_004/results.json`.

## WHAT I LEARNED ABOUT TRADING TODAY

### 1. The time of day matters more than the pattern

The same two rules lost in Asia hours and did best in New York hours. A breakout needs other traders to carry
it. At 02:00 New York time few are there: the Nasdaq contract moves about 7 ticks a minute and trades about 50
contracts. At 10:00 it moves about 20 ticks and trades about 760. A $7 cost is two minutes of movement in Asia
hours and forty seconds in New York hours. Quiet markets are not safer for a small account; they are more
expensive.

### 2. A 3:1 plan is not a 3:1 result

Every trade here was planned at 3:1. The realised ratio was 1.55, because many trades were closed at the end of
the session or after four hours without reaching the target, some for a small gain and some for a small loss.
So the true break-even was 39%, not 25%. **Judge a system by average win ÷ average loss as it actually came
out, never by the plan.**

### 3. Following a move beat fading it, but only where the move was real

The noise-band rule buys when price has already moved further from the open than it normally does by that time
of day. It is a bet that unusual moves continue. That worked in New York hours on Nasdaq over seven years and
was unclear on the S&P. It did not work at night. Published research describes the same effect and also reports
that it weakened once it became well known.

### 4. More information did not mean more skill

Eleven news inputs made the learner slightly worse. With a few hundred trades, every extra input is another way
to fit noise. The learner without news lost less. An input earns its place by improving results on data it has
not seen, not by sounding important.

### 5. What praise and scolding can and cannot do

Scolding cut the Nasdaq loss by more than half, and the learner benched the noise rule in Asia and London hours
by itself. On the S&P data it did
nothing useful. It is a brake, and a good one. The engine has to come from the entries.
