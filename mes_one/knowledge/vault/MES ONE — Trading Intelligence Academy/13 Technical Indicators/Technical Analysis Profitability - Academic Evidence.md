---
title: "Technical Analysis Profitability - Academic Evidence"
type: paper
tags: [technical-analysis, evidence, data-snooping]
evidence_grade: C
status: educational
available_from: 2026-12-18
sources:
  - https://ideas.repec.org/a/bla/jecsur/v21y2007i4p786-826.html
  - https://econpapers.repec.org/RePEc:bla:jfinan:v:47:y:1992:i:5:p:1731-64
  - https://econpapers.repec.org/RePEc:bla:jfinan:v:54:y:1999:i:5:p:1647-1691
related: ["[[White's Reality Check]]", "[[Candlestick Patterns - Academic Evidence]]", "[[Chart Patterns - Academic Evidence]]", "[[Multiple Testing in Finance - Harvey Liu Zhu]]", "[[Average True Range]]", "[[Kaufman Efficiency Ratio]]"]
testable_hypothesis: "Any technical rule added to the simulator is evaluated net of costs against a random-entry benchmark with the same holding-time distribution, with the full count of variants recorded."
---

# Technical Analysis Profitability - Academic Evidence

## Definition

**Technical analysis** forecasts prices from past prices and volume (moving averages, breakouts, oscillators, patterns). This note summarises what the academic literature, as read in this session, says about whether such rules are profitable.

## In simple English

Lots of studies have tested chart-based trading rules. More of them report profits than losses, but many of those studies made mistakes that flatter the results: they tried many rules and reported the best, ignored trading costs, or did not test on fresh data. The honest summary is "sometimes, a little, historically, and less than it looks".

## Mathematical definition

Typical rules tested: moving-average crossover (`long if MA_short > MA_long`), trading-range break (`long if close > max(high) over n days`), filters and channels.

## How to recognise it

Any rule whose inputs are only past prices and volumes of the instrument.

## What it may indicate

- **Park and Irwin (2007, Journal of Economic Surveys 21(4), 786-826)** survey the literature: of **95 modern studies, 56 report positive results, 20 negative and 19 mixed**. They stress that many positive studies suffer from data snooping, ex-post selection of rules or search technologies, and difficulties estimating risk and transaction costs. They note that early studies found profitability in foreign exchange and futures markets but not in stock markets.
- **Brock, Lakonishok and LeBaron (1992, Journal of Finance 47(5))** test moving-average and trading-range-break rules on the Dow Jones index from 1897 to 1986 with bootstrap methods and report strong support: returns after buy signals were higher and less volatile than after sell signals, and inconsistent with four standard null models. A common critique is that transaction costs were not included.
- **Sullivan, Timmermann and White (1999, Journal of Finance 54(5))** re-examine those rules within a much larger universe using [[White's Reality Check]] on about 100 years of Dow data. Their out-of-sample conclusion was not verified here.

## When it fails

- Publication and selection bias: a count of "56 positive" is not 56 independent confirmations.
- Most evidence is daily data on indices, currencies and commodity futures, mostly before the 2000s. It says little about intraday rules on MES in the 2020s.
- Costs: an effect measured at the close on an index is not obtainable by a trader paying spread and fees.

## Relevant timeframes and sessions

Predominantly daily.

## Entry, stop and target implications

Indicators are better treated as **descriptions of state** (trend, volatility, range) that feed a model than as stand-alone entry signals.

## Risk implications

The main risk is methodological: every indicator parameter tried is a trial.

## Evidence and sources

All three papers verified at abstract or summary level. Grade C: peer-reviewed evidence exists but is mixed and methodologically contested, and none of it is specific to intraday equity index futures.

## Experimental results

No project experiments yet.

## Open questions

- Is there any peer-reviewed study of technical rules on intraday E-mini data after 2015 with realistic costs? None was found in this session's searches.
