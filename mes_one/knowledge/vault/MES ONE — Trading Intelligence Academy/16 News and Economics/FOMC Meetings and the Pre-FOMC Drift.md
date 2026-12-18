---
title: "FOMC Meetings and the Pre-FOMC Drift"
type: paper
tags: [fomc, macro, event-risk, anomaly]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm
  - https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr512.pdf
  - https://libertystreeteconomics.newyorkfed.org/2018/11/the-pre-fomc-announcement-drift-more-recent-evidence.html
  - https://www.skidmore.edu/economics/documents/KurovWolfeGilbert-TheDisappearingPre-FOMC-Announce-Drift-200914.pdf
related: ["[[US Economic Releases - CPI NFP PCE GDP ISM Claims]]", "[[Macro Announcement Effects on E-mini Futures]]", "[[Overnight versus Intraday Returns]]", "[[Same-Bar Stop and Target Ambiguity]]"]
testable_hypothesis: "Using data/economic/fomc_meetings.csv, compare MES returns in the 24 hours before each 2:00 p.m. ET statement with all other 24-hour windows since 2019; expect no significant difference if the drift has disappeared."
---

# FOMC Meetings and the Pre-FOMC Drift

## Definition

The **Federal Open Market Committee (FOMC)** sets US monetary policy at eight scheduled meetings a year. The policy statement is released at **2:00 p.m. ET** on the final day. Four meetings a year (March, June, September, December) also publish the Summary of Economic Projections (SEP). The **pre-FOMC announcement drift** is Lucca and Moench's finding that US stocks earned unusually large returns in the 24 hours *before* scheduled announcements.

## In simple English

Eight times a year the US central bank announces its interest-rate decision at two in the afternoon, New York time. Researchers found that for years the stock market tended to drift upward during the day before that announcement. That tendency appears to have weakened or gone since about 2011.

## Mathematical definition

Event window: from 2:00 p.m. ET on the day before a scheduled announcement to 2:00 p.m. ET on announcement day (the original study used 2:15 p.m. releases in its era).

Reported by Lucca and Moench (Journal of Finance 70(1), 2015): the S&P 500 rose on average about **49 basis points** in that window over September 1994 to March 2011; this window accounted for about **80%** of annual realised excess stock returns over the period; the gains did not reverse afterwards; no comparable drift was found for other macro announcements or in fixed income.

Later evidence: a New York Fed follow-up (2018) and Kurov, Wolfe and Gilbert ("The Disappearing Pre-FOMC Announcement Drift") indicate the drift weakened after 2011. Details of those papers were not read.

## How to recognise it

A calendar of scheduled meeting dates. The verified dates for 2019-2026 are in `data/economic/fomc_meetings.csv`.

## What it may indicate

Historically, a risk premium earned ahead of the announcement. Today, mainly a **volatility event** at 2:00 p.m. and during the Chair's press conference that follows.

## When it fails

- The effect is documented as weaker or absent in recent samples.
- Only about eight observations per year: any strategy conditioned on FOMC days has very few trades.
- Unscheduled meetings (two in March 2020) are not predictable.

## Relevant timeframes and sessions

2:00 p.m. ET statement. The press-conference start time (commonly 2:30 p.m. ET) was not confirmed at the primary source in this session (UNVERIFIED).

## Entry, stop and target implications

Bars around 2:00 p.m. ET on FOMC days are wide and two-sided; stops are commonly hit in both directions. A news blackout window around the statement is a reasonable default for a simulator, to be tested rather than assumed.

## Risk implications

Spreads widen and depth falls just before the release; stop fills are poor. See [[Macro Announcement Effects on E-mini Futures]].

## Evidence and sources

Lucca, D. O. and Moench, E. (2015), "The Pre-FOMC Announcement Drift", Journal of Finance 70(1); New York Fed Staff Report 512. Headline numbers confirmed via the authors' slides and summaries. FOMC dates and 2:00 p.m. release times were confirmed from federalreserve.gov search extracts (direct fetch was blocked).

## Experimental results

No project experiments yet.

## Open questions

- Is there any MES-era (2019+) pre-FOMC effect at all?
- Do SEP meetings differ from non-SEP meetings in realised volatility?
