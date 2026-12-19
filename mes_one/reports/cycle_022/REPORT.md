# Cycle 022 — Both paper rules on real futures: the largest unseen test so far

Registered before any data was fetched: `research/PREREGISTRATION_cycle_022.md` (commit `a8c1211`). Script committed
before the run: `mesone/pipeline/run_futures_check.py` (`8a50d2d`). Raw numbers: `results.json`; console: `run.log`.

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only, one contract, $7 per round trip, real futures
daily prices (Yahoo ES=F / NQ=F since 2000, third-party, not back-adjusted, 10 and 23 inconsistent bars dropped),
paper engines with roll handling, the 17R breaker off for the measurement.

## Verdicts (marks set before the run)

| Rule | Verdict | Pooled p (mean > 0) |
|---|---|---|
| RSI(2) pullback (win-often, not 3:1) | **HOLDS UP**: profit on both markets, win rate ≥ 55% on both | 0.19, not evidence of an edge |
| C_calm (3:1, current main paper rule) | **FAILS**: MNQ lost | 0.37 |

## Primary unseen window (ES from 2019-11-15, NQ from 2024-01-11, to 2026-12-18)

| Rule | Market | Trades | Win % | Avg win / loss | Profit factor | Net | Net per trade | Max drawdown | Worst trade |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| RSI(2) | MES | 69 | **63.8** | $338 / −$482 | 1.23 | **+$2,833** | $41.06 | $2,709 | −$1,146 |
| RSI(2) | MNQ | 30 | **70.0** | $652 / −$1,203 | 1.26 | **+$2,861** | $95.37 | $3,817 | −$2,126 |
| C_calm | MES | 138 | 31.2 | $670 / −$242 | 1.25 | +$5,842 | $42.33 | $2,111 | −$620 |
| C_calm | MNQ | 52 | 26.9 | $1,421 / −$602 | 0.87 | **−$2,980** | −$57.31 | $8,835 | −$976 |
| Both together | MES | 207 | | | | +$8,675 | | $4,089 | |
| Both together | MNQ | 82 | | | | −$119 | | $12,652 | |

Split at 2025-07-18:

| Rule | Market | Before: trades / win % / net | From 2025-07-18: trades / win % / net |
|---|---|---|---|
| RSI(2) | MES | 51 / 62.7% / +$1,478 | 18 / 66.7% / +$1,355 |
| RSI(2) | MNQ | 16 / 81.2% / +$4,823 | 14 / 57.1% / −$1,962 |
| C_calm | MES | 111 / 32.4% / +$6,488 | 27 / 25.9% / −$647 |
| C_calm | MNQ | 22 / 36.4% / +$4,402 | 30 / 20.0% / −$7,382 |

Both rules lost on MNQ in the last 17 months; RSI(2) lost less. The C_calm figures from 2025-07-18 differ from
cycle 021 (MES 31 trades −$2,366, MNQ 33 trades −$9,950): cycle 021 had only two years of prices, so the rule's
long averages were still warming up in its early months. These figures, with 19 years of warm-up, are the faithful
ones; cycle 021's direction (a loss on both) stands. The live paper trader is not affected: its two-year feed is
long enough for every new day.

## Compared with the ChatGPT bot (supplied, not reproduced)

| | Trades | Win % | Net per trade | Net | Max drawdown | Status |
|---|---:|---:|---:|---:|---:|---|
| ChatGPT bot V132 (delay 1) | 307 | 57.98 | $15.53 | $4,767 | $359 | in-sample: ~800 sessions reused across ~132 versions |
| RSI(2) on MES | 69 | 63.8 | $41.06 | $2,833 | $2,709 | unseen real futures, frozen published rule |

RSI(2) wins more often and makes more per trade, on data it never saw. The ChatGPT bot's figures, if they hold up,
are far smoother (about 13× its drawdown in profit, against about 1× here), because it risks much less per trade.

## Secondary: real futures since 2001 (mostly seen through the ETF proxies)

| Rule | Market | Trades | Win % | PF | Net | Max drawdown | p | 17R breaker would pause |
|---|---|---:|---:|---:|---:|---:|---:|---|
| RSI(2) | MES | 205 | 66.3 | 1.27 | +$4,889 | $2,709 | 0.11 | never |
| RSI(2) | MNQ | 208 | 63.9 | 1.08 | +$2,276 | $3,817 | 0.37 | never |
| C_calm | MES | 469 | 28.4 | 1.10 | +$4,417 | $3,465 | 0.23 | 2006-09-22 |
| C_calm | MNQ | 437 | 30.9 | 1.20 | +$11,441 | $8,835 | 0.13 | 2005-10-12 |

Dollar figures are contract dollars at the prices of the time.

## What this does and does not show

- It is the first test of either rule on real futures over many years. RSI(2) made money on both markets on data
  it never saw, with a win rate in the 60s, like it did on the proxies. C_calm did not hold up on MNQ.
- Not significant: 99 unseen RSI(2) trades, pooled p = 0.19. Its losses are bigger than its wins (MNQ −$1,203 vs
  $652), so a few bad trades can erase many good ones.
- **Sizing is still the wall:** RSI(2)'s median risk per contract in the last two years was $760 (MES) and
  $1,513 (MNQ): 7.6% and 15% of $10,000. It cannot be traded on $10,000 within a 1–2% risk limit either.

## Consequences

None automatic. Both rules keep paper trading unchanged. Whether RSI(2) (not 3:1) should become the main paper rule
is the owner's decision.
