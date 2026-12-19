# Pre-registration — Cycle 027: a learning layer that skips the RSI(2) trades likely to lose

Written 2026-12-19, before any VIX data was fetched and before any model was fitted.

## Idea

The main paper rule (RSI(2), 1.5x stop) wins about two trades in three, but its losses are larger than its wins.
A model trained only on earlier trades predicts, at the decision, whether a new signal will win; signals it
expects to lose are skipped. This is "meta-labelling" (López de Prado, 2018). Cycle 018 tried a similar filter on
the 3:1 rule and it failed; this is a new test on the new main rule, with more markets and the VIX.

## Trades

RSI(2) with the 1.5x stop, paper engine with rolls, one contract, $7, real futures (cached Yahoo files of cycles
022–025): MES, MNQ, MYM (from 2002), M2K (from 2017). Outcome: win = net after $7 > 0; result in R = net / risk.

## Features (known at the decision close, nothing later)

1. RSI(2) value. 2. Distance of the close above its 200-day average. 3. Volatility regime: 20-day median daily range
/ close, divided by its own 250-day median. 4. 5-day return. 5. Distance of the close above the 20-day lowest low.
6. VIX close. 7. VIX stretch: VIX close / its 10-day average − 1. VIX from Yahoo `^VIX` daily (third-party,
unverified, not committed, SHA-256 recorded), aligned by date (VIX closes before the futures decision at 17:00 ET).

## Model and walk-forward

Primary: logistic regression on standardised features (scikit-learn defaults, C = 1). Secondary (reported, no
verdict): gradient boosting (HistGradientBoosting, max_depth 3, 100 iterations, seed 2026).
For each test year 2010–2026: fit on all trades (all markets pooled) that exited before 1 January of that year
(at least 150), predict that year's trades. Skip a trade when its predicted win probability is below the
break-even win rate of the training trades (average loss / (average win + average loss), in R).

## Mark

The layer HELPS if, over 2010–2026 pooled: (1) the skipped trades' total R is below 0; (2) a one-sided Welch
t-test that kept trades have a higher mean R than skipped trades gives p < 0.05; and (3) the kept trades' maximum
drawdown in R is no larger than that of all trades. Otherwise NO HELP. Per-market results are reported. Nothing
changes on paper automatically; adding the layer is the owner's decision.
