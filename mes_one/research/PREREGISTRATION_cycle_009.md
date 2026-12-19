# Pre-registration — Cycle 009: a better 3:1 swing bot, tested on 2000–2014

Written 2026-12-19, before this run. The owner chose 3:1 and asked for a higher win rate and smaller losses.

## Data

- QQQ daily 1999-11 to 2024-01 and SPY daily 2000-01 to 2019-11 (third-party, unverified; PROVENANCE.md in each
  folder). Futures economics by fixed ratio: MNQ $80 per QQQ dollar, MES $50 per SPY dollar, $7 per round trip.
- **Development:** QQQ decisions from 2015-01-01. The Nasdaq market of those years is the one already seen in
  cycles 003–008.
- **Unseen:** decisions before 2015-01-01 in both files, which include the 2000–2002 crash and 2008. No rule of
  this project has been run on any data before 2015. Only prices, splits and bad-bar checks were looked at.

## The rule on daily bars (`mesone/daily/swing.py`)

The cycle 006 swing rule, translated: decide at the close; long only when the close is above its 200-day average;
enter at the next open; stop one usual daily range (median of the last 20 days) below the decision close; target
3:1 after costs from the fill; sell at the close of the first day below the trend average. Conservative fills:
gaps through the stop fill at the open, gaps through the target fill only at the target, a day touching both
counts as a stop. No contract rolls (ETF prices); a futures trader would pay about four extra fees a year.

## Variants, fixed now

| Variant | Extra entry condition | Reason |
|---|---|---|
| A_baseline | none | the cycle 006 rule |
| B_pullback | close below its 10-day average | buy a dip inside an uptrend; short-term index reversal is widely reported |
| C_calm | usual range, relative to price, no larger than its typical level over the past year | the worst losses came in turbulent markets (2018, 2022) |
| D_pullback_calm | both | |

**Selection, on QQQ 2015 onward only:** the highest win rate among B, C, D with net profit above zero, win rate
above A, and drawdown no larger than A. If none qualifies, A is kept.

**Verdict on the unseen years:** IMPROVED if the chosen variant beats A on win rate and on drawdown, and makes money,
in both QQQ and SPY before 2015. Also reported: whether A itself makes money in both.

*Predictions:* B or D is chosen (55%); IMPROVED (35%); A makes money before 2015 in both files (55%). A 3:1 bracket
with no edge wins about 25%; above 40% would be remarkable.

Reported for every variant and period: trades, win rate with interval, net, before costs, average win and loss,
worst trade, drawdown, losing years, how trades ended, days held, average risk.
