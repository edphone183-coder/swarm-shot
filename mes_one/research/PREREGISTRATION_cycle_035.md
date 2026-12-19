# Pre-registration — cycle 035: survival sizing ("wiped out 0% of the time")

Written 2026-12-19 before any result. Owner's request: "make it wiped out 0% of times".

## Question
Cycle 034 showed $1,000 forced to 1 contract a trade is wiped out (balance below $100) in 74.7% of
resampled 120,000-trade paths. Which account-sizing rule, at which starting balance, gives **0.0% wiped out**
while still trading — and what does it cost in profit? The trading rule itself (RSI(2), 1.5x stop, four
markets) is NOT changed. Sizing can only take fewer contracts; it never adds risk after losses.

## Data and method (same as cycle 034, no new evidence)
- Pool: the 725 real main-rule trades in `paper/meta_training.csv`, R-multiples scaled to today's risk per
  contract (median of the last two years per market), $7 round-trip cost included.
- 2,000 paths x 120,000 trades, block bootstrap (block 5), seed 2026; the same trade sequences for every
  rule (common random numbers). Trades are taken one after another (overlap between markets ignored, as in 034).
- Wiped out = balance below $100 at any point. Resampling is not new market evidence.
- The pool's worst loss is exactly -1R (no gap through the stop happened in 725 trades). Real markets can gap,
  so the guard below assumes a loss can be **2x** the planned risk.

## Rules tested (fixed now)
- `guard`: contracts = floor((balance - floor) / (2 x risk per contract)), floor = 50% of the starting balance.
  Zero contracts = skip the signal. The account can only drop below the floor if a loss exceeds 2R.
- `guard_f`: contracts = min(guard, floor(f x balance / risk)) for f in {2%, 5%, 10%}.
- Starting balances: $1,000, $2,500, $5,000, $10,000, $25,000, $50,000.
- Reported for each: % wiped out, % ending below the start, % of paths that ever trade, median trades taken,
  ending balance percentiles (5, 50, 95), average profit per signal.
- Also reported (not a candidate): the same with a margin cap of 50% of balance at $2,500 per contract.

## Marks (decided now)
- "Zero wipe-out" = 0.0% wiped out in 2,000 paths.
- **Safe minimum** = the smallest starting balance at which some rule has zero wipe-out AND its 5th-percentile
  ending balance is above the start (95% of paths end with a profit). Reported as the honest answer.
- For $1,000 the `guard` row is reported whatever it shows, including how many paths never trade.
- Nothing here changes paper trading or the champion. If a rule passes, it becomes the sizing used in the
  standing 120k projection's new scenario E; the risk limits in the paper engine are untouched.
