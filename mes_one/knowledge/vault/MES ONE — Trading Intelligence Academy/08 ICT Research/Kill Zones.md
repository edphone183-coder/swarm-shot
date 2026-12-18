---
title: "Kill Zones"
type: hypothesis
tags: [kill-zones, sessions, ict, time-of-day]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Global Trading Sessions and Time Zones]]", "[[Intraday Volume and Volatility Seasonality]]", "[[Daylight Saving Mismatch Weeks]]", "[[Power of Three]]", "[[ICT and SMC Evidence Review]]"]
testable_hypothesis: "Test whether any coded setup has higher net expectancy inside the stated kill-zone windows than outside them, after controlling for the higher volatility of those windows."
---

# Kill Zones

## Definition

**Kill zones** are the ICT name for fixed time-of-day windows in which setups are said to be most reliable. They coincide with the opening hours of the major financial centres.

## In simple English

The claim is that the best trades happen at particular times of day: around when London opens, around when New York opens, and so on. Stripped of the dramatic name, it is the ordinary observation that markets are most active when big financial centres start work.

## Mathematical definition

Commonly quoted windows in New York local time (they differ between teachers and are **UNVERIFIED** against any canonical source):

| Kill zone | Commonly quoted window (ET) |
|---|---|
| Asian | about 20:00-00:00 |
| London open | about 02:00-05:00 |
| New York (AM) | about 07:00-10:00 (some use 08:30-11:00) |
| London close | about 10:00-12:00 |
| New York (PM) | about 13:30-16:00 |

As code: a boolean feature `in_zone(t)` computed from the timestamp converted to `America/New_York` with a proper time-zone database.

## How to recognise it

By the clock.

## What it may indicate

Higher volume and volatility, which is well documented in general terms (see [[Intraday Volume and Volatility Seasonality]]). Higher *predictability* in those windows is the unproven part.

## When it fails

- A time filter that selects volatile hours will raise both average win size and average loss size; it changes risk, not necessarily edge.
- Windows defined in New York time do not track London's clock during the [[Daylight Saving Mismatch Weeks]]: the London equity open is at 03:00 ET for most of the year but 04:00 ET for about three weeks in March and one week in autumn.
- Choosing window boundaries after looking at results is a classic overfitting route.

## Relevant timeframes and sessions

By definition, session opens.

## Entry, stop and target implications

Only a filter on when other setups may trigger.

## Risk implications

Slippage is highest in exactly these windows.

## Evidence and sources

Definitions here are reconstructed from common practitioner usage, which varies between teachers; no canonical or peer-reviewed specification exists, and none was verified in this session. A search in this session for peer-reviewed or otherwise rigorous public evidence of a persistent edge from ICT or Smart Money Concepts found none; results were vendor blogs, community scripts and unreviewed backtests. See [[ICT and SMC Evidence Review]]. The one academically documented clock-time effect that overlaps a kill zone is the 2:00-3:00 a.m. ET overnight drift, which its authors now report has disappeared; see [[Overnight versus Intraday Returns]].

## Experimental results

No project experiments yet.

## Open questions

- Does conditioning on session windows add anything once time-of-day-normalised volatility is already a model input?
