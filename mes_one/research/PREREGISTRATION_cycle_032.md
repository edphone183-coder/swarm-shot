# Pre-registration — Cycle 032: cap the number of positions open at once

Written 2026-12-19, before running. The four index markets dip together (cycle 024: 26 Dow/Russell decisions on the
same day; monthly correlation MES–MNQ 0.71). Holding three or four of the same bet at once concentrates risk.

## Rule

The main rule (RSI(2), 1.5x stop, one contract per market, $7, paper engine with rolls) on MES, MNQ, MYM, M2K, run
jointly day by day from 2003 (real futures, cached Yahoo files). A new entry signal is skipped when the number of
open positions plus entries already decided for the next open, across all four markets, has reached the cap.
Same-day signals are served in a fixed order: MES, MNQ, MYM, M2K. Primary cap: 2. Also reported: cap 1 and no cap
(no cap must reproduce the independent runs exactly).

## Measures (in R, so each trade counts by its risk; months without trades are 0)

Sum of R, number of trades, win rate, monthly Sharpe ratio, maximum drawdown in R, worst month, worst year, for
2003–2026 and for 2017-07 onward (all four markets trading).

## Mark

Cap 2 IMPROVES the rule if, over 2003–2026, its maximum drawdown in R is lower than with no cap and its monthly
Sharpe ratio is at least as high. Otherwise NO IMPROVEMENT. Nothing changes on paper automatically.
