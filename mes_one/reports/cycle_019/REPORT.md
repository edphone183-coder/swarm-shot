# Cycle 019 — the research loop hunting for a 75%+ win rate (win-often shape)

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only. Registered before running:
`research/PREREGISTRATION_cycle_019.md` (commit `8ebe3cc`). Same loop, charts and splits as cycle 015; target = one
third of the stop distance; a rule needs ≥ 75% wins as well as profit. Output: `results.json`, `run.log`.

## Result: NO RULE FOUND (3,883 rules tried)

| Chart | Rules tried | Best search-years rule | Same rule, check years |
|---|---|---|---|
| NQ 15-minute | 490 | none: no single-indicator rule had ≥ 75% wins AND profit | — |
| NQ 1-hour | 490 | none | — |
| QQQ daily | 490 | none | — |
| SPY daily | 1,313 | SELL, 3 conditions: 51 trades, **96.1% wins**, +$1,497 | 2 trades, 50% wins, −$218 |
| QQQ weekly | 1,100 | SELL, 3 conditions: 21 trades, **95.2% wins**, +$2,370 | 0 trades |

Every SPY-daily top-10 rule lost money in the check years (2–8 trades each, 50–75% wins). This is the clearest
overfitting example so far: 95% win rates on 2000–2011, gone on 2011–2015.

## Taking every possible trade with this shape (search years, no filter)

| Chart | Side | Trades | Win % | Net |
|---|---|---|---|---|
| NQ 15-minute | buy | 26,791 | 38.0 | −$228,439 |
| NQ 1-hour | buy | 7,075 | 61.6 | −$66,466 |
| QQQ daily | buy | 2,340 | 67.6 | −$31,228 |
| SPY daily | sell | 1,926 | 70.2 | −$15,788 |

On 15-minute bars the target (a third of a stop of about 6 points ≈ 2 points ≈ $4 on MNQ) is smaller than the $7 cost,
so even trades that reach the target lose money; "wins" are only 38%. A win-often shape needs slow charts, and even
there it lost on every chart before filtering. The filters that rescued it in the search years did not hold up.

## Champion

Unchanged: NO-TRADE remains the champion; the paper-traded main version stays C_calm 3:1.
