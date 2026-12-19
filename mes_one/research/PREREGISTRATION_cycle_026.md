# Pre-registration — Cycle 026: can the RSI(2) rule trade many times a day?

Written 2026-12-19, before running. The owner asked for at least 20 trades a day. The daily RSI(2) rule takes about
35 trades a year on four markets. This cycle tests the same rule, frozen and translated bar-for-day, on intraday
bars. Earlier intraday rules in this project (cycles 001, 002, 004, 007, 015) all lost after costs.

## Rule (translated, no tuning)

On each New York session bar (09:30–16:00 ET), using that bar and earlier bars only:
- Long when the close is above its 200-bar average (at least 100 bars) and RSI(2) < 10; short when the close is
  below its 200-bar average and RSI(2) > 90 (the mirror image, to allow more trades; sides are never random).
- Enter at the next bar's open, same day only. Stop 1.5x the usual bar range (median high−low of the last 20 bars)
  from the fill, at least one tick. Exit at the first close back above (long) / below (short) the 5-bar average,
  or at the stop (checked first in every bar, including the entry bar), or at the session's last close.
- One position at a time.

## Data and costs

NQ 1-minute bars 2015–2025 (local Hugging Face file, MNQ economics, $2 a point), built into 1-, 5- and 15-minute
session bars by `mesone.autoresearch.series.intraday_nq`. These years were used in earlier intraday cycles, but
never for this rule. Costs: the official $7 per round trip, and the realistic $2.88 (fees plus a tick each way).

## Reported

Per bar size: trades per day, win rate, average gross move in points, net per trade and total at $2.88 and $7, by
half (2015–2019, 2020–2025), longs and shorts separately.

## Mark

A bar size WORKS if net after $7 is above $0 in both halves. If it is above $0 in both halves only at $2.88, it is
reported as WORKS ONLY AT LOW COST. Otherwise FAILS. Nothing changes on paper automatically.
