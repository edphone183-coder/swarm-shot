# Pre-registration — Cycle 037: does the Treasury lead hold on unseen Treasury markets?

Written 2026-12-19, after cycle 036 and before any 5-year or 2-year note data was fetched.
Lead from cycle 036 (found after looking, so not evidence): the frozen main rule was positive on ZN (+0.087R) and
ZB (+0.063R) and uncorrelated with the stock indexes. Rule frozen as on paper (RSI(2), 1.5x stop, one contract,
$7 a round trip, roll-week skip as in 036).

## Markets (never used by the project)

| Market | Yahoo | Contract | $ per point | Tick |
|---|---|---|---|---|
| 5-year Treasury note | ZF=F | ZF | 1,000 | 1/128 |
| 2-year Treasury note | ZT=F | ZT | 2,000 | 1/256 |

Honest limit: these follow the same US interest rates as ZN/ZB, so a pass shows the lead is not a ZN/ZB fluke,
not that it works in an unrelated market. Yahoo series are continuous front month (not back-adjusted).

## Marks (decided now)

- **CONFIRMED** if both ZF and ZT have mean R > 0 AND the pooled one-sided t-test of R (ZF + ZT) has p < 0.05.
- **HOLDS (not significant)** if both mean R > 0 but pooled p ≥ 0.05.
- **NOT CONFIRMED** otherwise.

## Consequences

- CONFIRMED → a paper shadow ledger of the main rule on ZN, ZB, ZF and ZT starts (prices from Yahoo after each close,
  like the others). It cannot change the main rule, the risk limits or the champion.
- HOLDS or NOT CONFIRMED → nothing is added; reported.
