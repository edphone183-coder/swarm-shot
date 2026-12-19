# Pre-registration — Cycle 010: paper trading and how the paper bot learns

Written 2026-12-19, before the first counted paper day (the 2026-12-21 close).

## What runs

Each weekday after the close (scheduled task, 17:41 New York time), `python -m mesone.paper.run` fetches
end-of-day MNQ and MES prices and advances the ledgers in `paper/`. Simulation only.

- **Main version at the start:** `C_calm` (the 3:1 swing rule with the turbulent-market filter, cycle 009).
- **Shadow versions on the same days:** `A_baseline`, `B_pullback`, `D_pullback_calm`. All at 3:1, one contract,
  $7 per round trip, flat in contract-roll weeks.
- Every trade records the conditions at its decision (distance above the trend, turbulence against usual, distance
  from the 10-day average, usual range) so that later reviews can see what winning and losing trades had in common.

## The learning rule, fixed now

Once per calendar month (the first run of the month), the versions are compared on paper trades only, both markets
pooled. The main version is replaced by another only if that version has at least 50 closed paper trades (the main
one too), more net profit, a win rate at least as high, and a drawdown no larger. Switches are logged in
`paper/main.json`; no ledger entry is ever rewritten. Nothing else changes the rule. No setting is tuned on paper
results.

## Why this and not more

At about one trade a week per version and market, 50 trades take roughly six months. A rule that changes on less
evidence would be learning noise (cycles 003–006 showed the praise-and-scold learner doing exactly that). The
journal is for reviews by a person or a later cycle, registered in advance like every other change.
