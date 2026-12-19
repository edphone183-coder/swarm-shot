# Pre-registration — Cycle 025: the 1.5x-stop lead on fresh markets, and a four-index portfolio

Written 2026-12-19, before running. Real futures daily (same cached Yahoo files as cycles 022–024), paper engine,
one micro contract per market, $7 per round trip, breaker off for the measurement.

## A. Does a 1.5x stop beat the current 2.0x stop?

Cycle 023 noticed, after the fact, that a 1.5x-range stop beat the current 2.0x stop on the ES/NQ check years.
Dow (MYM) and Russell (M2K) have never been run with a 1.5x stop, so they are a fair test of that idea.

**Mark A:** the 1.5x stop is BETTER if, on both MYM and M2K over their full histories, it has a higher sum of R
(risk units, which do not grow with the index level) AND a higher net in dollars than the 2.0x stop. Otherwise
NOT BETTER, and the paper rule keeps 2.0x. Even if better, changing the paper rule is the owner's decision.

## B. Four-index portfolio (descriptive, no verdict)

The current rule (2.0x) on MES, MNQ, MYM and M2K together, from 2017-07-10 (when all four have data) to
2026-12-18: trades per year, win rate, net per market, monthly results in dollars and in R, correlation of monthly
R between markets, worst month, maximum drawdown, share of profitable months, and the effect of removing the best
month. Also each market's median risk per contract over the last two years, and the account size at which one
contract of each would be at most 2% (and 1%) of the account.

These years are seen for every market (cycles 022 and 024); B describes, it does not test.
