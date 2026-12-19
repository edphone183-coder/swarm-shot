# Pre-registration — Cycle 013: a published win-often rule (RSI(2) pullback) on daily QQQ/SPY

Written 2026-12-19, before this rule has been run on any data in this project.

## Why

The owner compares MES One with a ChatGPT-built bot that won 58% of its trades and asks for "better trades". Every
3:1 rule tested so far wins 25–38% of the time. This cycle tests the best-known published rule that wins often:
the RSI(2) pullback from L. Connors and C. Alvarez, *Short Term Trading Strategies That Work* (2008). Rules are
taken as published, not tuned here. Data after 2008 is out-of-sample relative to the publication.

This is NOT a 3:1 rule: it sells on the first bounce, so wins are smaller than losses. The owner's main shape stays
3:1 (C_calm, paper traded). This cycle is reported beside it, clearly labelled.

## Rule (`mesone/daily/pullback.py`)

Decision at the close of day i, using days up to i only:
- Uptrend: close above its 200-day simple average (at least 100 days of history).
- RSI(2) below 10 (Wilder smoothing, period 2).
Entry at the open of day i+1, one contract, one position at a time.

Exits, checked from the entry day on, first one wins:
- **Protective stop** (added by this project; the book has none and the project never trades without one): fill
  minus 2 × the usual daily range (20-day median of high − low at the decision), rounded down to the tick. A gap
  through the stop fills at the open; a day touching the stop sells at the stop.
- **Bounce exit (published):** sell at the close of the first day whose close is above its 5-day simple average.
Costs $7 per round trip (official) and the realistic NinjaTrader cost (MNQ $2.88, MES $4.38) reported beside it.
Proxies as cycle 009: QQQ → MNQ at $80 per $1, SPY → MES at $50 per $1.

## Data and periods

`data/raw/hf_qqq_daily` (1999-11 to 2024-01) and `data/raw/hf_spy_daily` (2000-01 to 2019-11), as in cycle 009.
- **Before publication:** decisions up to 2008-12-31 (the rule's authors could have seen this period).
- **After publication (the test):** decisions from 2009-01-01.

## Pass marks (after publication, at $7, each market separately)

1. Net profit above $0 on both QQQ and SPY.
2. Win rate at least 60% on both.
3. Worst drawdown no larger than the C_calm 3:1 rule's over the same years on the same market.
Pass all three → "PASSED: worth paper trading beside C_calm". Otherwise "FAILED" with the reason. No changes to the
rule after results are seen; any follow-up idea becomes a new pre-registration.
