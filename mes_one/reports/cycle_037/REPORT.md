# Cycle 037 — Does the Treasury lead hold on unseen Treasury notes?

Registered before fetching: `research/PREREGISTRATION_cycle_037.md`. Script `mesone/pipeline/run_treasury_check.py`,
raw numbers `results.json`. Rule frozen as on paper (RSI(2), 1.5x stop, one contract, $7 a round trip).

## Verdict: NOT CONFIRMED (pre-registered mark: both positive in R and pooled p < 0.05)

| Market | Trades | Wins | Mean R | Net $ (one contract) | p (mean R > 0) |
|---|---:|---:|---:|---:|---:|
| ZF 5-year note | 143 | 68.5% | **+0.119** | +$11,030 | 0.032 |
| ZT 2-year note | 150 | 55.3% | **−0.093** | +$2,138 | 0.89 |
| Pooled | 293 | 61.8% | +0.010 | | 0.42 |

ZT made money in dollars but lost in R: its few large-risk trades won while most small-risk trades lost, so the
dollar figure rests on a handful of trades. ZF alone looks like ZN (cycle 036), but the lead was registered as a
Treasury effect and the 2-year note does not show it.

## Decision

Nothing is added to paper trading. Treasury notes join currencies as markets where the main rule is not shown to
work. The four stock-index micros stay the rule's only markets.
