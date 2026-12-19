# Pre-registration — Cycle 023: can the RSI(2) rule fit a $10,000 account?

Written 2026-12-19, before running. The RSI(2) pullback is now the main paper rule (owner's choice). Its median risk
per contract over the last two years was about $760 on MES and $1,513 on MNQ (cycle 022): 7.6% and 15% of $10,000.
This cycle asks whether a tighter protective stop, or skipping trades whose risk is too large, keeps the rule
profitable while risking at most 2% of $10,000 ($200) per trade. Entries are unchanged (RSI(2) < 10 above the
200-day average; exit on the first close above the 5-day average).

## Variants (10 per market)

- Stop at k × the usual daily range below the fill, k ∈ {0.5, 0.75, 1.0, 1.5, 2.0 (current)}.
- Each with and without a **risk cap**: skip the entry, at the decision, if k × usual range × $/point + $7 > $200.
  (Known at the decision; nothing from the future.)

Paper engine with roll handling, one contract, $7 per round trip, breaker off for the measurement. Real futures,
Yahoo ES=F/NQ=F daily since 2000 (same files as cycle 022).

## Periods

- **Search:** decisions from 2001-01-01 to 2019-11-14 (ES) and to 2024-01-10 (NQ). Seen through the ETF proxies.
- **Check:** ES from 2019-11-15, NQ from 2024-01-11, to 2026-12-18. Used once before, in cycle 022, for the current
  rule only (disclosed: not fully unseen for this question).

## Choice (on the search period only)

Among the variants that are **capped** or whose MES search-period median risk is ≤ $200: keep those with net > $0
on both markets and at least 100 MES trades; choose the one with the highest MES net. If none qualifies: NO FIT.

## Marks for the chosen variant on the check period

**FITS** if, on MES: at least 20 trades, net > $0 after $7, win rate ≥ 55%, and in a $10,000 MES-only replay at 2% risk
per trade (whole contracts, margin cap 50% at $2,500 per contract) the account ends above $10,000. Otherwise
**DOES NOT FIT**. Also reported, for every variant: trades, win rate, net, drawdown, median risk, and how many of its
trades in the last two years would fit $200. Nothing changes automatically; any change to the paper rule is the
owner's decision.
