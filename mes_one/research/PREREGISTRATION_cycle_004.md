# Pre-registration — Cycle 004: a session-aware, news-aware learner at 3:1

Written 2026-12-18, before any cycle 004 signal or trade has been simulated on market data.

## What the owner asked for

Keep 3:1. Make the bot learn from every mistake (scold) and every gain (praise). Give it news. Teach it how the
market behaves in different sessions (Tokyo calmer, New York faster) and on different timeframes, and make it
adapt. Look at what other bots and published strategies did. Simulation only; no broker.

## What is already known and must be said first

- Three cycles found no edge in six classic setups. Locked to 3:1 the learner won 21–25%; break-even is 25%
  planned and about 31% realised.
- At 3:1 a 75% win rate is not a realistic outcome and will not be manufactured.
- Sessions do differ in the data. On NQ 2019 the average one-minute range was 6.0 ticks in Asia hours, 8.4 in
  London hours and 15.3 in New York hours. That table used prices only, no signals and no trade outcomes.

## Disclosures

- The session feature code was run once on NQ 2019 to produce the table above and to time it. No signal, bracket
  or outcome was computed on market data before this file was committed.
- The new entry rules were executed only on the synthetic no-edge market used by the tests.
- "News" here means the **schedule and the published figures of US economic releases** (CPI, jobs report, FOMC,
  ISM and other high-impact releases) from a public calendar snapshot. It is not a live feed and not headlines.

## Data

Same two streams and the same sealed data as cycle 003.

| Stream | Data | Economics |
|---|---|---|
| Main | NQ one-minute, 2015–2021, all hours | MNQ, $0.50 per tick, $7 round trip |
| Replication | ES one-minute, 2020-11 to 2024-02 (unsealed part), all hours it contains | MES, $1.25 per tick, $7 round trip |

Sealed and not loaded: NQ 2022–2025; ES 2024-02-13 onward. Days excluded in earlier cycles (incomplete New York
session, day after a contract roll, data holes) allow no entries. Calendar: `data/raw/hf_econ_calendar/`
(third-party, MIT licence, unverified; FOMC days from 2019 use the project's verified list).

## Sessions and rules (`mesone/sessions/`), fixed now

Sessions in New York time: Asia 18:00–03:00, London 03:00–09:30, New York 09:30–16:00. No trading 16:00–18:00.
One position at a time. Entries from 5 minutes after a session starts to 30 minutes before it ends. Every
position is closed 5 minutes before its session ends. Nothing is held across sessions or data gaps.

Two entry rules, each scored separately per session (six combinations):

- **`sorb`** — first close beyond the session's first-30-minute range, one per direction per session. Stop: the
  middle of the range or 1 ATR from the close, whichever is further.
- **`noise`** — noise-band momentum adapted from Zarattini, Aziz and Barbon (2024). Band = session open ×
  (1 ± average absolute move from the open at this minute over the previous 14 same sessions). Checked on
  half-hour marks. Entry when the close is outside the band and was not outside on that side at the previous
  mark. Stop: the band edge or session VWAP, whichever is further. This is an adaptation to a fixed bracket and
  to three sessions, not a replication of the paper.

Bracket: **3:1 after costs only** (`net3.0`). Stop limits per symbol as in cycle 003. $7 round trip, one-bar
entry delay, conservative fills, 240-bar maximum hold.

Inputs to the learner: 18 session and multi-timeframe features (which session, progress through it, volatility
against the same session's last 20 days, momentum over 5, 15, 60 and 240 minutes, position in the session range,
distance from session VWAP and others), 11 news features, and each setup's own measurements. News figures are
used only from their release time.

Learner: `mesone/learning/adaptive.py`, unchanged, default settings, 60-day warm-up.

| Run | What it is |
|---|---|
| S1 (primary) | profit-first learner, scold ×2, all inputs |
| S2 | the same without extra scolding (scold ×1) |
| S3 | S1 without the news inputs |
| Benchmark | take every signal, one position at a time, no learning |

## Hypotheses

- **N1 (profit).** S1's daily net profit has a day-block 95% interval above zero on both streams. *Predicted: no.*
- **N2 (do the new entries have any edge before costs).** The benchmark's daily pre-cost ticks have a 95%
  interval above zero on both streams. *Predicted: uncertain, more likely no.*
- **N3 (does the learner pick well).** S1's pre-cost result beats the average candidate, interval above zero, on
  both streams. *Predicted: no.*
- **N4 (news).** S1 minus S3, pre-cost ticks per trade and net per day, with intervals. *No prediction.*
- **N5 (scolding).** S1 minus S2, the same. *No prediction.*
- **N6 (sessions).** Results per rule and session. *Descriptive. An arm with fewer than 100 trades is not
  interpreted.*

## What would count as success

N1 on both streams. Anything less is reported as "no edge". If N2 holds for a single session on both streams,
that session is named as the lead for the next cycle and nothing more is claimed.

## Champion

NO-TRADE stays unless N1 holds on both streams; then the learner becomes a challenger for a sealed-data test.

## Multiple-testing account

Three learner runs and one benchmark on two streams; six rule-and-session arms described. Only S1 bears on N1.

## Note on sources (added before the run)

The published rules were taken from abstracts and secondary summaries
(`knowledge/research_notes/2026-12-18_published_strategies_and_bot_failures.md`); the papers themselves could not
be opened from this environment. The paper's own stop is the band edge or VWAP, whichever is **nearer**, with a
trailing exit and no fixed target. This cycle uses the further one and a fixed 3:1 bracket, as stated above.
Secondary sources report that the published results weakened after publication and that costs and stop slippage
decide the outcome on futures.
