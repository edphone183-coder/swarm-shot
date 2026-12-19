# Pre-registration — Cycle 016: the pattern atlas — every pattern, every chart, every market condition

Written 2026-12-19, before the atlas has been run on market data.

## Why

The owner asks the bot to know "every graph pattern" and "when and where" each one works. The atlas measures every
pattern below on every chart from cycle 015, inside every market condition below, at 3:1 after costs, and then checks
the best-looking ones on later years that were not used to pick them.

## Patterns (`mesone/autoresearch/patterns.py`), at the close of bar i, using bars up to i only

Candlesticks (body = |close − open|, range = high − low): bullish/bearish engulfing; hammer (lower wick ≥ 2× body,
upper wick ≤ body, after a 5-bar fall); shooting star (mirror, after a 5-bar rise); doji (body ≤ 10% of range);
morning/evening star (big candle, small candle, then a candle closing past the big candle's body midpoint); three
white soldiers / three black crows; bullish/bearish harami; piercing line / dark cloud cover; inside bar; outside bar;
NR7 (smallest range of the last 7 bars); 20-bar breakout (close above the prior 20 highs) / breakdown.
"Big" body = at least the median body of the previous 20 bars.

Chart patterns: the 10 of Lo, Mamaysky & Wang (2000) on the cycle 014 turning points (38-bar window, kernel bandwidth
1.5 bars, confirmed 3 bars after the last turning point, first detection only): head-and-shoulders and inverse,
double top and bottom, triangle top and bottom, rectangle top and bottom (tops and bottoms each within 0.75% of their
average), broadening top and bottom.

Direction: patterns with a textbook direction are traded only that way (bullish engulfing, hammer, morning star,
three white soldiers, bullish harami, piercing line, breakout, inverse head-and-shoulders, double bottom → BUY; their
mirrors → SELL). Neutral ones (doji, inside bar, outside bar, NR7, triangles, rectangles, broadening) are tested
both ways.

## Market conditions ("when and where")

All bars; uptrend (close above its 200-bar average) / downtrend; calm (ATR(14)/price at or below its 250-bar median)
/ turbulent; intraday only: first hour (09:30–10:30), midday (10:30–14:00), last two hours (14:00–16:00).

## Where the stop and target go (added at the owner's request before any run)

Each cell is also split by stop placement; the target is always 3:1 after $7 from the actual fill and that stop:
- `range`: 1× the usual bar range (20-bar median of high − low) beyond the decision close (as cycle 015);
- `structure`: one tick beyond the lowest low (buys) / highest high (sells) of the last 3 bars, i.e. behind the pattern;
- `wide`: 2× ATR(14) beyond the decision close.
Intraday stops are at least 6 NQ points in every placement.

## Trades, charts and splits

Exactly as cycle 015 (`mesone/autoresearch/engine.py`): decide at the close, enter next open, target 3:1 after $7,
maximum hold per chart, day trades flat by the close; search 60% / check 20% / exam 20% by time.

## Pass marks

- Every cell (pattern × direction × chart × condition × stop placement) is measured on the search years. A cell qualifies if it has
  net > $0 and at least the minimum trades (15m/60m 60, daily 25, weekly 12).
- The 20 qualifying cells with the highest t-statistic (all charts together) are run once on the check years. A cell
  survives with at least a third of its minimum trades, net > $0 and a one-sided t-test p < 0.05/20.
- Survivors only, once, on the exam years: net > $0 and p < 0.05/(number of survivors) → "PASSED". Otherwise the
  result is "NO PATTERN FOUND" and that is reported.
- The full atlas (every cell's search-year result) is published either way.
