# Cycle 036 — Main rule on bonds and currencies

Registered before any data was fetched: `research/PREREGISTRATION_cycle_036.md`. Script `mesone/pipeline/run_diversify.py`,
raw numbers `results.json`, log `run.log`. Rule frozen as on paper (RSI(2), 1.5x stop, one contract, $7 a round trip).
Data: Yahoo daily since 2000 (third-party, unverified, not back-adjusted; SHA-256 in `results.json`).

## Verdict: DOES NOT WORK HERE (pre-registered mark)

Pooled over the six markets: 883 trades, 61.2% wins, **+0.004R a trade**, one-sided p 0.44; only 3 of 6 markets positive
(the mark needed 4).

| Market | Trades | Wins | Mean R | Net $ (one contract) | p (mean R > 0) | Holm |
|---|---:|---:|---:|---:|---:|---:|
| ZN 10-year note | 136 | 67.6% | **+0.087** | +$12,720 | 0.084 | 0.50 |
| ZB 30-year bond | 129 | 62.8% | **+0.063** | +$16,003 | 0.167 | 0.84 |
| MJY yen | 144 | 59.0% | +0.034 | +$696 | 0.30 | 1.0 |
| M6E euro | 152 | 57.9% | −0.041 | −$428 | 0.75 | 1.0 |
| M6B pound | 167 | 59.9% | −0.054 | −$366 | 0.85 | 1.0 |
| M6A Australian dollar | 155 | 60.6% | −0.041 | −$408 | 0.78 | 1.0 |

Currencies do not bounce back after sharp drops the way stock indexes do (they trend). Treasuries look like the
stock indexes (+0.09R vs +0.09R a trade), but neither passes a correction for testing six markets.

## Descriptive (decides nothing)

- Yearly R of the six new markets vs the current four, 2004–2025: correlation **−0.11** (they do not move together).
- Losing years in R, 2004–2025 (22 years): current four 9; plus all six 9; plus the three positive markets 7 (chosen
  after seeing results, so optimistic).
- Contract sizes: one ZN risks about $866 and one ZB about $1,726 — there is no micro contract of this kind, so these
  need a large account.

## Next

The Treasury result was found after looking, so it is only a lead. Cycle 037 checks it on Treasury markets the project
has never touched (5-year and 2-year notes), with marks written before fetching. Nothing changes on paper.
