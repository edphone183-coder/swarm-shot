# Cycle 038 — A smarter learning layer ("brain v2") and a risk desk

Registered before fitting: `research/PREREGISTRATION_cycle_038.md`. Script `mesone/pipeline/run_brain_v2.py`, raw numbers
`results.json`. Walk-forward 2010–2026 on the 725 real main-rule trades (572 tested), refit every January, skip when
the predicted win chance is below break-even. The trading rule and every hard limit are unchanged.

## Brain: NOT BETTER (both challengers)

| Brain | Kept | Kept total R | Kept mean R | Wins | Worst drawdown R | Losing years | Kept vs skipped p | Holm p | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| No layer (all trades) | 572 | +45.7 | +0.080 | | 20.5 | | | | |
| **v1 (current shadow)** | 348 | **+47.9** | **+0.138** | 64.4% | 9.2 | 7 of 17 | 0.024 | | stays |
| B1 ensemble (GBM + forest + logistic) | 397 | +45.5 | +0.115 | 63.0% | 11.0 | 6 of 17 | 0.079 | 0.16 | NOT BETTER |
| B2 v1 + breadth, weekday, market | 346 | +41.2 | +0.119 | 63.0% | 8.1 | 6 of 17 | 0.092 | 0.16 | NOT BETTER |

More models or more inputs did not beat the simple layer: B1 keeps more weak trades, B2 cuts the drawdown slightly but
skips some winners. Nothing is added to paper; the v1 shadow keeps running.

## Risk desk (built)

`mesone/paper/risk_desk.py` (tests `tests/test_risk_desk.py`). Every daily STATUS now shows, for the main rule: open
positions, dollars lost if every open stop is hit (cost included), the losing streak across the four markets, the
market closest to its 17R circuit breaker, and any paused market. Read-only; it changes no trade. The stale
per-contract risk text in STATUS (it quoted the old 2x stop) now gives the 1.5x figures.
