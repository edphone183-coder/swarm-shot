---
title: "Macro Announcement Effects on E-mini Futures"
type: paper
tags: [macro, announcements, volatility, event-risk]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://resolve.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/price-drift-before-us-macroeconomic-news-private-information-about-public-announcements/E1AE41FB94D4F2CA5134410D5C82A0E2
  - https://www.skidmore.edu/economics/documents/KSSW2017-PriceDriftBeforeUSMacroeconomicNews.pdf
  - https://econpapers.repec.org/RePEc:eee:inecon:v:73:y:2007:i:2:p:251-277
  - https://www.nber.org/papers/w11312
related: ["[[US Economic Releases - CPI NFP PCE GDP ISM Claims]]", "[[FOMC Meetings and the Pre-FOMC Drift]]", "[[Data Revisions and Vintages - ALFRED]]", "[[Slippage, Queue Position and Fill Modelling]]", "[[Intraday Volume and Volatility Seasonality]]"]
testable_hypothesis: "Measure MES one-minute absolute returns in the ten minutes around 8:30 a.m. ET on release days versus non-release days; then test whether excluding entries within N minutes of scheduled releases changes net expectancy."
---

# Macro Announcement Effects on E-mini Futures

## Definition

Scheduled US macroeconomic releases move equity index futures within seconds. The literature studies (a) the **jump** at the release, driven by the *surprise* relative to forecasts, and (b) any **drift** before the release.

## In simple English

When an important number such as jobs or inflation comes out, the futures price can leap in less than a second. What matters is not whether the number is good or bad but whether it is different from what people expected. Sometimes prices even start moving in the right direction shortly before the number is published.

## Mathematical definition

Standardised surprise for announcement `k` at time `t`: `S_(k,t) = (Actual_(k,t) - Consensus_(k,t)) / sd_k`, where `sd_k` is the historical standard deviation of that announcement's surprises. Event-study regression: `r_(t, t+h) = a + b_k x S_(k,t) + e`.

Reported findings:

- **Andersen, Bollerslev, Diebold and Vega (2007, Journal of International Economics 73(2))**, using high-frequency futures data: announcement surprises produce jumps in the conditional mean of returns; the equity response **depends on the state of the economy** - bad news had a *positive* effect on stocks during expansions and the expected negative effect during contractions.
- **Kurov, Sancetta, Strasser and Wolfe (2019, Journal of Financial and Quantitative Analysis 54(1))**, using second-by-second **E-mini S&P 500** and 10-year Treasury futures data from January 2008 to March 2014 across 30 announcements: for some announcements prices begin moving in the "correct" direction about **30 minutes before** release; in the 2017 draft, nine of the twenty market-moving announcements showed such drift (four of them in the stock market), and the drift accounted for roughly **40%** of the total price adjustment. Counts differ between drafts; the published article is the authority.

## How to recognise it

A spike in one-second or one-minute range and volume exactly at 8:30:00 or 10:00:00 ET on a release day.

## What it may indicate

Direction depends on surprise **and** regime; the same surprise can push stocks either way depending on whether rate fears or growth fears dominate.

## When it fails

- A simulator without consensus forecasts as known *before* the release cannot compute surprises; using revised "actuals" is look-ahead. See [[Data Revisions and Vintages - ALFRED]].
- The pre-announcement drift is not tradable by someone without the private information that causes it.
- Retail latency: the jump is over in well under a second.

## Relevant timeframes and sessions

8:30 a.m. ET (most government statistics), 10:00 a.m. ET (ISM and others), 2:00 p.m. ET (FOMC).

## Entry, stop and target implications

Resting stops are filled at the post-jump price, not the stop price. Entries by stop-order into a release are filled at the worst moment. Default policy to test: no new entries and no resting orders in a window around tier-one releases.

## Risk implications

Release minutes contribute disproportionately to tail losses and to [[Same-Bar Stop and Target Ambiguity]].

## Evidence and sources

Both papers verified at abstract level through publisher and working-paper listings. No figure for typical E-mini spread or depth around releases was verified; statements about widening spreads are general microstructure knowledge (UNVERIFIED for MES).

## Experimental results

No project experiments yet.

## Open questions

- Which releases actually move MES most since 2019? Rank by median absolute one-minute return.
