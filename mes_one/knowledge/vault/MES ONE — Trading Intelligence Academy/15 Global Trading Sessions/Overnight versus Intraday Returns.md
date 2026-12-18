---
title: "Overnight versus Intraday Returns"
type: paper
tags: [overnight, intraday, anomaly, sessions]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr917.pdf
  - https://libertystreeteconomics.newyorkfed.org/2021/05/the-overnight-drift-in-us-equity-returns
  - https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/
  - https://personal.lse.ac.uk/polk/research/TugOfWar.pdf
  - https://arxiv.org/html/2507.04481v1
related: ["[[Global Trading Sessions and Time Zones]]", "[[Intraday Momentum]]", "[[Kill Zones]]", "[[Stationary Block Bootstrap]]", "[[Market Regimes and Regime Switching]]"]
testable_hypothesis: "Compute mean MES return for each clock hour of the Globex day by calendar year; test whether the 2:00-3:00 a.m. ET mean is positive before 2021 and indistinguishable from zero afterwards, as the New York Fed authors report for ES."
---

# Overnight versus Intraday Returns

## Definition

The **overnight return anomaly** is the finding that, historically, most or all of the US equity market's average return was earned between the cash close and the next open, with average open-to-close returns near zero. The **overnight drift** is a specific version: positive average returns in S&P 500 futures in a narrow window around the European open.

## In simple English

For many years, if you had held the S&P 500 only overnight and sold every morning, you would have collected nearly all of the market's gains; holding only during the day earned almost nothing on average. A large part of that came in one hour in the middle of the New York night, when Europe opens. Recently that hour's effect seems to have vanished.

## Mathematical definition

`r_overnight,t = P_open,t / P_close,t-1 - 1`; `r_intraday,t = P_close,t / P_open,t - 1`.

Findings as reported:

- Cooper, Cliff and Gulen (2008), as described by a later paper: using S&P 500 data for 1993-2003, the equity premium was earned entirely overnight.
- Lou, Polk and Skouras (2019, Journal of Financial Economics): for individual-stock strategies, profits are earned either entirely overnight (momentum and others) or entirely intraday, often with opposite signs; the authors warn that transaction costs make exploiting the pattern much less attractive.
- Boyarchenko, Larsen and Whelan (New York Fed Staff Report 917; Review of Financial Studies 36(9), 2023): in S&P 500 **futures**, 1998-2019, the largest returns came between **2:00 and 3:00 a.m. ET**, about **3.7% annualised (1.48 basis points per day)**. They interpret it as compensation to market makers who absorb end-of-day order imbalances, with a stronger positive reversal after sell-offs than a negative one after rallies.
- The same report notes that volumes during Asian hours (18:00-2:00 ET) were 50 to 100 times lower than during US hours.
- **July 2026 update by the same authors** ("The Disappearing Overnight Drift", Liberty Street Economics): the 2:00-3:00 a.m. window that previously earned roughly 3.7% a year **has averaged close to zero since 2021**.

## How to recognise it

Split each Globex day into clock-hour buckets in ET and average returns per bucket, by year.

## What it may indicate

A liquidity-provision premium rather than a forecasting edge, and a textbook case of an effect that was real, was published, and then faded.

## When it fails

- It has apparently already failed since 2021.
- 1.48 basis points is roughly 0.9 index points at an index level of 6,000 (illustrative arithmetic), i.e. under four ticks, comparable with the project's $4.50 cost scenario of 0.90 points. Even at its historical strength the effect did not clearly cover a retail round trip.
- Overnight depth is thin, so slippage is worse than in US hours.

## Relevant timeframes and sessions

Asia and early Europe (2:00-3:00 a.m. ET). During the [[Daylight Saving Mismatch Weeks]] the European open falls at a different New York time, which is a natural test of whether the effect follows Europe's clock.

## Entry, stop and target implications

A time-based hold, not a stop/target trade. It does not fit a 3:1 template.

## Risk implications

Overnight positions need full exchange margin and face the 7% overnight limit and gap risk.

## Evidence and sources

New York Fed Staff Report 917 and two Liberty Street Economics posts (2021 and 2026) were seen through search extracts; the 2026 post's methodology was not read in full.

## Experimental results

No project experiments yet.

## Open questions

- Does MES data from 2019 show the same disappearance?
- Has the intraday (9:30-16:00 ET) average return changed since 2021 as the overnight effect faded?
