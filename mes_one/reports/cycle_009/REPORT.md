# MES One — Cycle 009 report: a better 3:1 bot, tested on 2000–2014

Date: 2026-12-19. Simulation only. No broker, no orders, no credentials.

## PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE

## Verdict, as registered: **NOT IMPROVED ON UNSEEN YEARS**, and the 3:1 swing rule itself failed on Nasdaq 2000–2014

The owner chose the 3:1 bot and asked for a higher win rate and smaller losses. Three variants were registered
and the selection rule picked **C_calm** (skip entries when markets are more turbulent than usual) on QQQ 2015–2024.
It was then judged on QQQ and SPY before 2015, years no rule of this project had touched.

| Before 2015 (never seen) | Trades | Win rate | Net | Before costs | Worst trade | Largest drawdown | Losing years |
|---|---|---|---|---|---|---|---|
| QQQ, swing rule (A) | 309 | **23.3%** | **−$2,388.66** | −$225.66 | −$626.50 | $4,212.76 | 9 of 15 |
| QQQ, calm variant (C) | 258 | 22.9% | −$1,706.76 | +$99.24 | −$436.80 | **$1,882.06** | 10 of 15 |
| SPY, swing rule (A) | 269 | 25.3% | +$1,753.25 | +$3,636.25 | −$332.75 | $1,721.00 | 8 of 14 |
| SPY, calm variant (C) | 213 | 24.9% | +$677.25 | +$2,168.25 | −$159.00 | **$1,350.25** | 8 of 14 |

- **Smaller losses: yes.** The calm filter cut the largest drawdown by 55% (QQQ) and 22% (SPY) and the worst trade
  by 30% and 52%.
- **Higher win rate: no.** It won slightly less often on both files.
- **The 3:1 swing rule made no money on Nasdaq from 2000 to 2014.** Its 23.3% win rate is what a 3:1 bracket gets
  with no edge (about 25%). It even lost before costs. On SPY it made a small profit.

## The years the bot had already seen (QQQ 2015–2024, development)

| | Trades | Win rate | Net | Drawdown |
|---|---|---|---|---|
| A, swing rule | 252 | 30.2% | +$19,678.20 | $5,391.80 |
| B, buy pullbacks | 160 | 31.9% | +$18,037.90 | $5,031.40 |
| **C, calm markets only** | 169 | **33.1%** | +$14,926.90 | **$3,011.90** |
| D, both | 100 | 32.0% | +$8,057.30 | $3,280.20 |

The daily version wins less often than the minute-bar version of cycle 006 (30.2% against 37.6%) because daily
bars cannot show which of stop and target came first, so every such day is counted as a stop.

## What this means

The 3:1 swing rule's profit came from 2015–2025: a Nasdaq that rose about fivefold, at index levels where a $7 fee
is a small part of each trade. From 2000 to 2014 the Nasdaq-100 went nowhere for fifteen years, and the rule made
nothing. Planned risk per trade then was about $78, so the fee alone was 9% of it.

At 3:1 the win rate stays between 23% and 33% in every version, near the 25% a bracket of that shape gets with no
edge. None of the filters raised it on data they had not been chosen on. A 3:1 bot that wins 75% of the time
does not exist in this data, and claiming one would be making numbers up.

## Report items (short form)

1 previous `cycle-008`; 2 new `cycle-009` (C_calm, not promoted); 3 code `mesone/daily/`,
`mesone/pipeline/run_daily_swing.py`, `tests/test_daily_swing.py`; 4–5 registered in
`research/PREREGISTRATION_cycle_009.md` (commit `e4ee804`); 6 QQQ daily 1999–2024, SPY daily 2000–2019,
third-party, futures economics by fixed ratio; 7 about 3,770 new dates (2000–2014); 8 1,048 unseen-period trades
across the four variants and two files (A and C: 1,049 with QQQ dev excluded, see tables); 9 no learner;
10 12 scenarios; 11–22 in the tables; 23 next-open entry throughout; 24 QQQ A loses before costs, so no fee
level saves it; 25 not applicable; 26 no unseen result is distinguishable from no edge; 27 740 tests passed, 1
expected failure; 28 the swing rule depends on a rising market; 29 D34, D35; 30 not eligible; 31 forward paper
tracking only.

## WHAT I LEARNED ABOUT TRADING TODAY

**A filter can make a strategy safer without making it smarter.** Skipping turbulent markets halved the worst
fall, because big losses come from big moves. It did not make the remaining trades win more often. Lower losses
are worth having. They are not the same thing as an edge.

**Ten good years are not proof.** The same rule that made $25,000 from 2015 to 2025 lost money from 2000 to 2014.
A rule tested only in a bull market has been tested in one kind of weather.
