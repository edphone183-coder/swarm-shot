# Cycle 024 — RSI(2) on markets it never saw, and a news filter

Registered before running: `research/PREREGISTRATION_cycle_024.md` (commit `c81ab7f`); script committed before the
run. Raw numbers: `results.json`; console: `run.log`.

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only. The RSI(2) main paper rule, frozen, one micro
contract, $7 per round trip, paper engine, real futures daily prices from Yahoo (third-party, unverified).
Dollar figures are contract dollars at the prices of the time.

## A. Never-used markets — registered verdict: EVIDENCE OF AN EDGE (pooled p = 0.023), with a robustness warning

| Market | Data from | Trades | Win % | Avg win / loss | PF | Net | Per trade | Max drawdown | Sum of R | p |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| Dow (MYM) | 2002-04 | 203 | **68.5** | $123 / −$196 | 1.37 | **+$4,614** | $22.73 | $1,038 | +14.1R | 0.050 |
| Russell (M2K) | 2017-07 | 62 | **66.1** | $164 / −$227 | 1.41 | **+$1,974** | $31.83 | $1,526 | +0.6R | 0.129 |
| Gold (MGC, exploratory) | 2000-08 | 215 | 56.3 | $197 / −$220 | 1.16 | +$3,219 | $14.97 | $5,158 | −7.5R | 0.297 |
| Oil (MCL, exploratory) | 2000-08 | 157 | 61.1 | $178 / −$305 | 0.92 | −$1,528 | −$9.73 | $4,381 | −5.1R | 0.660 |

The rule was never shaped on any of these markets. On the two registered ones (Dow and Russell) it won about two
trades in three and made money after costs, which passes the registered mark.

**Robustness checks (run after the verdict, so they cannot change it, but they matter):**

1. **In risk units the edge is much weaker.** Dollar results grow with the index level, and both markets had their
   best years recently. Measured per unit of risk: Dow +14.1R over 203 trades (+0.07R a trade), Russell +0.6R over 62
   trades (about break-even). Pooled by month in risk units, p = 0.097; Dow alone in risk units, p = 0.080.
2. **Russell's profit is all in 2026** (+$2,371; without 2026 it lost about $400).
3. **These markets move with the S&P and Nasdaq**, so their trades are not independent evidence: 26 Dow and Russell
   trades were decided on the same day.

Plain reading: the rule's high win rate carried over to new markets, and it made money in dollars on both. It is
the first registered test in this project to clear p < 0.05, but the risk-adjusted checks put it at "promising"
rather than "proven". Gold made dollars but lost in risk units, and oil lost; the rule looks like a stock-index rule.

## B. News filter — verdict: NO HELP

Skip dips whose decision day was an FOMC, CPI or jobs-report day (ES/NQ, 2007-01 to 2025-04, calendar snapshot):

| Market | News-day dips: trades / win % / net / per trade | Other dips: trades / win % / net / per trade |
|---|---|---|
| MES | 16 / 43.8% / +$638 / **$39.88** | 139 / 66.9% / +$1,916 / $13.78 |
| MNQ | 25 / 64.0% / +$1,275 / **$51.00** | 133 / 62.4% / +$1,882 / $14.15 |

The news-day dips made **more** per trade on both markets, not less (pooled test of "worse": p = 0.16). A filter
that skipped them would have thrown away profitable trades. The "news moves continue" idea did not hold for index
dips. Whether news-day dips are actually better is a new idea, seen after the fact; with 41 trades it is not
tested here.

## Consequences

None automatic. The paper trader stays as it is. Adding Dow (MYM) and Russell (M2K) to paper trading would give
the rule more trades to learn from and is the owner's decision. A news filter will not be added.
