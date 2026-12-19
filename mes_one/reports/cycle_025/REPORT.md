# Cycle 025 — The 1.5x stop on fresh markets, and the four-index portfolio

Registered before running: `research/PREREGISTRATION_cycle_025.md` (commit `5c06cbf`); script committed before the
run. Raw numbers: `results.json`; console: `run.log`.

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only; real futures daily prices (Yahoo, third-party),
paper engine, one micro contract per market, $7 per round trip. Dollar figures are at the prices of the time.

## A. 1.5x stop vs the current 2.0x stop — verdict: BETTER (on both fresh markets)

| Market | Stop | Trades | Win % | Net | Sum of R | Max drawdown |
|---|---|---:|---:|---:|---:|---:|
| Dow (MYM), 2002– | **1.5x** | 215 | 66.0 | **+$5,960** | **+27.2R** | $1,004 |
| Dow (MYM), 2002– | 2.0x (current) | 203 | 68.5 | +$4,614 | +14.1R | $1,038 |
| Russell (M2K), 2017– | **1.5x** | 67 | 65.7 | **+$2,139** | **+0.96R** | $1,411 |
| Russell (M2K), 2017– | 2.0x (current) | 62 | 66.1 | +$1,974 | +0.61R | $1,526 |

The idea came from the ES/NQ check years (cycle 023, seen after the fact). These two markets had never been run with
a 1.5x stop. It won on both, by both measures, with a slightly lower win rate and a smaller drawdown. On Dow the
gain is clear (risk-unit profit almost doubled); on Russell it is small. Against it: on the ES search years
(2001–2019) the 2.0x stop did better (+$2,056 vs +$1,407). Changing the paper rule is the owner's decision.

## B. Four-index portfolio, current rule (2.0x), one contract each, 2017-07-10 to 2026-12-18 (descriptive)

| | Value |
|---|---|
| Trades | 329 (34.9 a year) |
| Win rate | 64.1% |
| Net | +$10,409 (about $1,100 a year) |
| Sum of R | +23.3R (+0.07R a trade) |
| Max drawdown | $5,602 (15.4R) |
| Worst / best month | −$4,519 / +$3,322 |
| Profitable months | 49.1% (trades in 71.9% of months) |
| Net without best month / best 3 months | +$7,087 / +$1,458 |
| Losing years | 2018 (−$2,040), 2020 (−$1,671), 2022 (−$4,216) |

| Market | Trades | Win % | Net | Sum of R | Max drawdown | Median risk per contract, last 2 years | Account for 2% / 1% risk |
|---|---:|---:|---:|---:|---:|---:|---|
| MES | 93 | 62.4 | +$3,095 | +7.0R | $2,709 | $760 | $38,000 / $76,000 |
| MNQ | 86 | 58.1 | +$900 | +3.8R | $3,817 | $1,513 | $75,600 / $151,300 |
| MYM | 88 | 70.5 | +$4,441 | +11.9R | $799 | $556 | $27,800 / $55,600 |
| M2K | 62 | 66.1 | +$1,974 | +0.6R | $1,526 | $493 | $24,600 / $49,300 |

Correlation of monthly results: MES–MNQ 0.71, MES–MYM 0.52, Russell 0.06–0.32 with the others. Adding the Dow and
Russell spreads the risk; Russell moves the most independently.

## What this means

- **Quality improved:** a wider set of markets, a confirmed stop improvement on fresh data, and the cheapest markets
  to trade (Russell and Dow need about $25,000–$28,000 for 2% risk per trade, against $38,000 for MES).
- **Size of the edge is small:** about +0.07R a trade, roughly $1,100 a year for one contract in each of four
  markets, with three losing years out of nine. Making $30,000 a month from this edge would need hundreds of
  contracts and millions of dollars. The research has not found anything that changes that.

## Paper trading

Dow (MYM) and Russell (M2K) were added to the daily paper run with the current RSI(2) rule, from the close of
2026-12-21. They are not part of the monthly learning rule, which still compares versions on MES and MNQ.
