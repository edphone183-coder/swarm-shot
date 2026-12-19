# Cycle 030 — The learning layer goes on paper

Registered: `research/PREREGISTRATION_cycle_030.md` (commit `fc5c72f`), before any paper day is processed.

## What was built

- `mesone/paper/meta.py`: the cycle 027 gradient-boosting layer as a paper component. It refits every January on
  trades that exited before then: `paper/meta_training.csv` (725 historical 1.5x-stop RSI(2) trades on MES, MNQ, MYM,
  M2K, 2003–2026, with decision-time features; derived numbers only, no raw prices) plus the main ledgers' own closed
  paper trades, which every daily run adds to `paper/meta_paper_rows.csv`. That is how it keeps learning from its
  own paper experience.
- `pullback_engine.step(..., entry_filter=...)`: the layer can only skip an entry. Tests show a filter that keeps
  everything changes nothing, and a kept trade is identical to the unfiltered one (`tests/test_meta.py`).
- Fails closed: no VIX, missing features or too little training data, so the signal is skipped (logged), and if the
  VIX feed is down the layer's ledgers simply wait and catch up the next day.
- Paper shadow ledgers `ledger_<market>_rsi2_pullback_meta.json` on all four markets, a status-page section, and a
  place in the monthly learning rule (it can become main only by beating main on 50+ closed paper trades on MNQ+MES).

## Checks

- The training table reproduces cycle 027 exactly (572 tested, 348 kept, +47.9R kept, −2.2R skipped).
- **Fragility found:** rounding the features to six decimals changed two decisions and moved 4.5R (kept +43.5R).
  The live layer computes features from a two-year price feed, which differs from full-history features by tiny
  amounts, so some borderline decisions can differ from the backtest. This is another reason it stays a shadow.
- Dry run of the full daily loop on 2025-07 to 2026-12 (offline, cached prices): works on all four markets. Those
  dates were inside cycle 027's evaluation, so the dry run checks the plumbing, not the edge.

Full test suite: 788 passed.
