---
title: "Market Regimes and Regime Switching"
type: concept
tags: [regimes, markov-switching, volatility, non-stationarity]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://www.econometricsociety.org/publications/econometrica/1989/03/01/new-approach-economic-analysis-nonstationary-time-series-and
  - https://www.nber.org/papers/w17182
  - https://ideas.repec.org/a/anr/refeco/v4y2012p313-337.html
related: ["[[Kaufman Efficiency Ratio]]", "[[Volatility Targeting]]", "[[Average True Range]]", "[[Stationary Block Bootstrap]]", "[[Overnight versus Intraday Returns]]"]
testable_hypothesis: "Label each session by a volatility regime known before the open, and test whether any strategy's net expectancy differs across regimes by more than sampling error with regime-level multiple-testing correction."
---

# Market Regimes and Regime Switching

## Definition

A **market regime** is a period during which the statistical behaviour of returns (mean, volatility, autocorrelation, correlations) is roughly stable and differs from other periods. **Regime-switching models** (Hamilton, 1989) treat the regime as an unobserved state that changes according to a Markov chain.

## In simple English

Markets have moods: calm and rising, panicky and falling, choppy and directionless. A strategy that suits one mood can lose steadily in another. Regime models try to work out which mood the market is in, knowing they can only ever say "probably".

## Mathematical definition

Two-state Markov-switching model for returns:

`r_t = mu_(s_t) + sigma_(s_t) x e_t`, with `s_t` in {1, 2} and transition probabilities `P(s_t = j | s_(t-1) = i) = p_ij`.

The state is not observed; the model yields **filtered probabilities** `P(s_t = j | data up to t)` (usable in real time) and **smoothed probabilities** `P(s_t = j | all data)` (which use the future and are look-ahead in a backtest).

Simple observable regime proxies: realised volatility terciles of the previous `n` sessions; trend state from a slow moving average; [[Kaufman Efficiency Ratio]] level.

## How to recognise it

Volatility clustering: large moves follow large moves.

## What it may indicate

Hamilton (1989, Econometrica 57(2), 357-384) modelled US output growth as switching between positive- and negative-growth states. Ang and Timmermann (2012, Annual Review of Financial Economics 4, 313-337) review applications to financial markets: regime-switching models capture the tendency of markets to change behaviour abruptly, with means, volatilities, autocorrelations and cross-covariances differing across regimes. A secondary summary notes that regimes are most reliably distinguished by the **level of volatility**.

## When it fails

- **Regimes are identified with a lag**; by the time the filter is confident, the regime may be ending.
- Using smoothed probabilities, or regimes labelled with hindsight ("the 2022 bear market"), is look-ahead.
- The number of regimes is a modelling choice; later work questioned restrictions in Hamilton's original specification.
- Splitting an already small trade sample by regime leaves very few trades per regime and multiplies hypotheses.
- Structural change is not the same as recurring regimes: an effect can simply disappear, as the overnight drift apparently did after 2021.

## Relevant timeframes and sessions

Days to months for volatility regimes; intraday "regimes" (trend day versus range day) are known only late in the day.

## Entry, stop and target implications

Regime as a filter or as an input that scales stop distance. Each filter is a tunable parameter.

## Risk implications

Any backtest spans only the regimes in its sample. About 800 sessions is a little over three years and may contain only one or two volatility regimes.

## Evidence and sources

Both papers verified at abstract level.

## Experimental results

No project experiments yet.

## Open questions

- Does a pre-open volatility state (for example overnight range relative to its norm) predict the day session's range in MES well enough to adjust stops?
