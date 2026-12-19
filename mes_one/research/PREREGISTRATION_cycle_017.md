# Pre-registration — Cycle 017: a wide-stop version of the paper rule

Written 2026-12-19, before the first paper day (2026-12-21) and with the owner's approval ("yes").

## What

A new paper shadow version, `C_calm_wide`: the same entries as the main rule (C_calm: daily close above its 200-day
average, market calm), the same 3:1 target after $7 from the actual fill, the same trend exit, roll-week rules and
one contract. Only the stop differs: 2× ATR(14) below the decision close (Wilder ATR on daily bars) instead of 1× the
usual daily range. Code: `mesone/daily/swing.py` (`PAPER_VARIANTS`, `stop_distance`), tested to match the backtest
day by day (`tests/test_paper.py`).

## Why

Cycle 016's atlas found that across 3,534 pattern combinations the 2× ATR stop lost the least on 4 of 5 charts.
That is a hint, not evidence for this rule, so it is judged on new paper days only.

## How it is judged

It joins the existing monthly learning rule unchanged (research/PREREGISTRATION_cycle_010.md): it can replace the main
version only with at least 50 closed paper trades (both markets pooled, the main version too), more net profit, at
least the same win rate and no larger drawdown. It starts at the same first paper day as the others, 2026-12-21.

## Already-seen history (for context only, not evidence: these years were used throughout the project)

| Market | Years | C_calm trades / win % / net / drawdown | C_calm_wide trades / win % / net / drawdown |
|---|---|---|---|
| QQQ→MNQ | 2000–2014 | 258 / 22.9 / −$1,707 / $1,882 | 93 / 22.6 / −$683 / $1,942 |
| QQQ→MNQ | 2015–2024 | 169 / 33.1 / +$14,927 / $3,012 | 49 / 38.8 / +$16,073 / $2,986 |
| SPY→MES | 2000–2014 | 213 / 24.9 / +$677 / $1,350 | 70 / 27.1 / +$1,489 / $1,081 |
| SPY→MES | 2015–2019 | 91 / 29.7 / +$2,179 / $1,346 | 20 / 35.0 / +$1,854 / $972 |

The wide version trades about a third as often and holds about 3–5 weeks instead of 1, so reaching 50 paper trades
will take years. Its risk per contract is larger (about twice the stop distance).
