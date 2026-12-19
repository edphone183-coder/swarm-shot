# Pre-registration — Cycle 038: a smarter learning layer ("brain v2") and a risk desk

Written 2026-12-19 before any challenger was fitted. Owner: "make it make lots but be cautious, risk management and a
smarter brain". The trading rule (RSI(2), 1.5x stop) and every hard risk limit stay frozen; a learning layer can only
SKIP signals.

## Brain: challengers vs the current layer (v1)

Data: `paper/meta_training.csv` (725 real main-rule trades, four index micros), walk-forward exactly as cycle 027:
for each year 2010–2026, fit on trades that exited before 1 January, decide that year's signals; skip when the
predicted win chance is below the training break-even win rate. v1 = gradient boosting (depth 3, 100 iterations,
seed 2026) on the 7 features (reproduces cycle 027: 348 of 572 kept, +47.9R).

- **B1 ensemble:** average win chance of v1, a random forest (300 trees, depth 4, min 10 trades a leaf, seed 2026)
  and a logistic regression (scaled, C = 1) on the same 7 features.
- **B2 more context:** v1's model with 3 more decision-time features: `breadth` (how many of the four markets had a
  main-rule trade decided the same day: a market-wide selloff vs a single-market dip), `weekday`, `market` (0–3).

**Mark (both judged the same way, Holm over 2):** a challenger is a **BETTER BRAIN** if its kept trades have
(1) total R ≥ v1's kept total R, (2) max drawdown in R ≤ v1's, and (3) Holm-adjusted Welch p (kept R > skipped R) < 0.05.
Otherwise **NOT BETTER**. Honest limit: these years were already used to build v1 (cycle 027), so a pass is a lead to
be proven on paper, not proof.

## Consequences

- BETTER BRAIN → it starts as one more paper shadow (signals logged, never overrides risk limits). The main rule,
  v1 shadow and champion are unchanged. If both pass, only the one with the higher kept total R is added.
- NOT BETTER → nothing is added.

## Risk desk (engineering, no test)

The daily STATUS gains a risk line for the main rule: open positions, dollars lost if every open stop is hit
(including the $7 cost), the current losing streak and the distance to the 17R circuit breaker. Read-only: it
changes no trade.
