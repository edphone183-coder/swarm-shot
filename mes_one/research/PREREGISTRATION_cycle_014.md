# Pre-registration — Cycle 014: can the bot read charts? Chart patterns and chart look-alikes at 3:1

Written 2026-12-19, before either rule has been run on market data.

## Why

The owner asks the bot to "scan a graph and know patterns". A chart is a picture of the open, high, low and close
prices; the bot reads those numbers directly, which carries the same information as the picture. Two rules, both at
3:1 after costs, both long and short:

1. **`chart_patterns`** — the classic patterns found automatically as in Lo, Mamaysky & Wang, "Foundations of
   Technical Analysis" (Journal of Finance, 2000): kernel-smoothed prices, local highs and lows, then pattern tests.
   Only patterns with a clear textbook direction are traded: inverse head-and-shoulders and double bottom (buy);
   head-and-shoulders and double top (sell). All data used here is after that paper's sample (1962–1996).
2. **`chart_lookalike`** — nearest-neighbour "has it seen this chart before": the last 20 daily moves, scaled by their
   own volatility, are compared with every earlier day whose 3:1 trade had already finished before today; the 50 most
   similar are looked up. Buy if at least 40% of those 50 won as a 3:1 long (break-even is about 25%), sell if at least
   40% won as a 3:1 short; if both, the higher. At least 500 finished earlier days are required before any trade.

## Shared trade rules (`mesone/daily/patterns.py`)

Decision at the close of day i using days up to i only; entry at the open of day i+1; one contract; one position at
a time per rule per market. Stop 1× the usual daily range (20-day median of high − low) beyond the decision close,
rounded away from the price to the tick; target 3:1 after the $7 cost from the actual fill. A gap through the stop
fills at the open; a gap through the target fills at the target; a day touching both is a stop. If neither is hit
after 20 trading days (entry day counts as 1), exit at that day's close. The look-alike labels use exactly this
bracket.

Pattern details (window of 38 days ending at day i; Gaussian kernel, bandwidth 1.5 days; a smoothed turning point is
moved to the highest high / lowest low within one day of it; only turning points from day i−37 to day i−3 count, so a
pattern is confirmed 3 days after its last turning point, as in the paper). Using the last five turning points
E1..E5:
- Head-and-shoulders: E1 a high, E3 > E1 and E3 > E5, E1 and E5 within 1.5% of their average, E2 and E4 within 1.5%
  of their average. Inverse: the mirror image.
- Double top: E1 a high, the highest later high within 1.5% of E1 and at least 22 days after it. Double bottom:
  the mirror image (using lows).
A pattern is acted on only on the first day it is detected (same last turning point is not traded twice).

## Data

Daily QQQ (→ MNQ, $80 per $1) 2000-01 to 2024-01 and SPY (→ MES, $50 per $1) 2000-01 to 2019-11, as in cycles 009
and 013. Costs $7 (official); the realistic cost is reported beside it.

## Pass marks (each rule separately, at $7)

1. Net profit above $0 on both QQQ and SPY.
2. Net profit per dollar of worst drawdown at least as good as the C_calm 3:1 rule's on the same market and years.
Both → "PASSED: worth paper trading". Otherwise "FAILED" with the reason. No rule is changed after results are seen.
