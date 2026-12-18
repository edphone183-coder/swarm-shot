---
title: "MNQ and NQ Nasdaq-100 Contract Specifications"
type: specification
tags: [mnq, nq, contract-spec, cme]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.cmegroup.com/markets/equities/nasdaq/micro-e-mini-nasdaq-100.contractSpecs.html
  - https://www.cmegroup.com/markets/equities/nasdaq/e-mini-nasdaq-100.contractSpecs.html
  - https://www.cmegroup.com/articles/faqs/frequently-asked-questions-micro-e-mini-equity-index-futures.html
related: ["[[MES Micro E-mini S&P 500 Contract Specification]]", "[[SMT Divergence]]"]
testable_hypothesis: "n/a"
---

# MNQ and NQ Nasdaq-100 Contract Specifications

## Definition

The Nasdaq-100 index futures at CME come in two sizes relevant to this project: the E-mini Nasdaq-100 (**NQ**) and the Micro E-mini Nasdaq-100 (**MNQ**).

## In simple English

These are the technology-heavy cousins of ES and MES. They matter here mainly as a comparison market (for example in [[SMT Divergence]] research), not as the traded instrument.

## Mathematical definition

| Field | MNQ | NQ |
|---|---|---|
| Contract unit | $2 x Nasdaq-100 Index | $20 x Nasdaq-100 Index |
| Outright tick | 0.25 points = $0.50 | 0.25 points = $5.00 |
| Calendar-spread tick | 0.05 points = $0.10 | 0.05 points = $1.00 |
| Quotation | US dollars and cents per index point | same |

All rows verified from CME specification pages and the Micro E-mini FAQ. Trading hours, expiry cycle and settlement conventions follow the same pattern as the S&P contracts but were **not separately verified** for the Nasdaq contracts in this session.

## How to recognise it

Symbols MNQ and NQ plus month letter and year digit.

## What it may indicate

Not applicable.

## When it fails

A one-tick move in MNQ ($0.50) is not comparable with a one-tick move in MES ($1.25); cross-market comparisons should be made in percentage or volatility-normalised terms.

## Relevant timeframes and sessions

Same Globex session structure as MES (not separately verified).

## Entry, stop and target implications

None for an MES-only simulator, beyond use as an explanatory feature.

## Risk implications

Nasdaq-100 futures are generally more volatile than S&P 500 futures (common knowledge; no figure verified here).

## Evidence and sources

Verification method: cmegroup.com could not be fetched directly from the build environment (the host is outside the session's network allow-list). The facts below were confirmed on 2026-12-18 through search-engine extracts of the cited CME pages, which quote the pages' text. Re-check against the live page before relying on any figure.

## Experimental results

No project experiments yet.

## Open questions

- Does adding NQ or MNQ data as a feature improve any MES model out of sample, after correcting for the extra trials it introduces? See [[Deflated Sharpe Ratio]].
