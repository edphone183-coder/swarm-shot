---
title: "ICT and SMC Evidence Review"
type: hypothesis
tags: [ict, smc, evidence, review]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://forextester.com/blog/fair-value-gap-backtest/
  - https://backtrex.com/en/backtests/ict-fair-value-gap-nasdaq
  - https://fxnx.com/en/blog/smart-money-concepts-work-backtest-evidence
  - https://ideas.repec.org/a/bla/jfinan/v58y2003i5p1791-1819.html
related: ["[[Fair Value Gap]]", "[[Order Block]]", "[[Liquidity Sweep and Stop Run]]", "[[Kill Zones]]", "[[Power of Three]]", "[[SMT Divergence]]", "[[Premium and Discount Zones]]", "[[Break of Structure and Change of Character]]", "[[Equal Highs and Equal Lows]]", "[[Deflated Sharpe Ratio]]", "[[Day Trader Profitability Studies]]"]
testable_hypothesis: "Pre-register one coded definition per concept, test each against a matched random baseline on untouched data with all variants counted, and reject the whole family if none survives a Reality Check at the 5% level."
---

# ICT and SMC Evidence Review

## Definition

**ICT** ("Inner Circle Trader") is a body of trading teaching originating with one online educator; **Smart Money Concepts (SMC)** is the wider community vocabulary derived from it. The shared premise is that price is driven by large "smart money" participants who engineer moves to collect the resting orders ("liquidity") of smaller traders, and that their footprints can be read from candlestick charts.

## In simple English

It is a popular school of chart reading with its own vocabulary: fair value gaps, order blocks, liquidity sweeps, kill zones. It tells a compelling story about big players hunting small ones. A good story is not evidence. This note records what evidence was actually found.

## Mathematical definition

Not applicable to the framework as a whole. Each component has been turned into a coded definition in its own note so that it can be tested.

## How to recognise it

Vocabulary: BOS, CHoCH, FVG, OB, liquidity, inducement, premium/discount, kill zone, AMD, SMT.

## What it may indicate

**Evidence found in this session (December 2026):**

1. **Peer-reviewed evidence of a persistent edge: none found.** A targeted search returned only vendor blogs, TradingView scripts and community posts.
2. **Unreviewed quantified tests** (commercial blogs; methods not audited):
   - a control-group study of 264,541 EURUSD hourly fair value gaps concluding that fills and reward curves were indistinguishable from chance levels;
   - a ten-year Nasdaq FVG strategy backtest returning +38% against +527% buy-and-hold;
   - a blog "audit of 1,000 trades" asserting some components have edge and others are coin flips, without disclosed methodology.
3. **Adjacent academic evidence** supports some *mechanisms* in other settings: stop-loss and take-profit orders do cluster at salient prices in currency markets (Osler 2003); liquidity providers do earn compensation for absorbing order imbalances (see [[Overnight versus Intraday Returns]]); order-book imbalance does predict the next tick (see [[Queue Imbalance]]). None of these tests an ICT/SMC rule, and none uses candle patterns.

**Overall grade: D.** Practitioner lore; no rigorous public evidence of persistent edge was found.

## When it fails

Structural reasons for scepticism:

- **Unobservable premise.** Intent and participant identity cannot be seen in OHLCV data, and not reliably even in order-book data. See [[Cumulative Volume Delta and Absorption]].
- **Hindsight examples.** Teaching material shows patterns that worked.
- **Flexible definitions.** Many free parameters and overlapping labels allow almost any chart to be explained afterwards. The same one-tick break is a "BOS" if it continues and a "liquidity sweep" if it reverses.
- **Base rates.** Most retail day traders lose money (see [[Day Trader Profitability Studies]]); a method being popular among them is not a point in its favour.
- **No audited track records** were found.

Reasons not to dismiss it outright: several components are re-descriptions of older, testable ideas (breakouts, failed breakouts, support and resistance, session effects), and the features they define (gap size, range position, sweep depth) may carry information as model inputs even if the stories attached to them are wrong.

## Relevant timeframes and sessions

Typically one- to fifteen-minute charts around London and New York opens.

## Entry, stop and target implications

ICT setups are popular partly because they produce tight stops and distant targets, i.e. high *planned* reward-to-risk. As shown in [[Win Rate, Payoff Ratio and Expectancy]], a planned 3:1 has a 25% no-skill win rate; high planned R is not evidence of edge.

## Risk implications

The family contains many concepts times many parameters. Testing them one after another on the same data without correction virtually guarantees a false discovery. Use [[White's Reality Check]] across the whole family.

## Evidence and sources

See the list above. The absence of evidence is a statement about what this session's searches found; it is not proof that no edge exists.

## Experimental results

No project experiments yet.

## Open questions

- Which, if any, coded ICT-derived features improve an out-of-sample model beyond time-of-day and volatility features?
