---
title: "Daylight Saving Mismatch Weeks"
type: concept
tags: [daylight-saving, time-zones, sessions, data-hygiene]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.nist.gov/pml/time-and-frequency-division/popular-links/daylight-saving-time-dst
  - https://www.rmg.co.uk/stories/time/uk-time-british-summer-time-bst-daylight-saving
  - https://www.wikipedia.org/wiki/BDST
related: ["[[Global Trading Sessions and Time Zones]]", "[[Kill Zones]]", "[[Overnight versus Intraday Returns]]", "[[Globex Trading Hours and Daily Maintenance Break]]"]
testable_hypothesis: "Compare the timing of the early-morning volume pick-up in MES during mismatch weeks with normal weeks; if it shifts by one hour in ET, session features must follow London's clock, not New York's."
---

# Daylight Saving Mismatch Weeks

## Definition

The United States and the United Kingdom (and the EU) change their clocks on **different dates**. For a few weeks each year the usual five-hour gap between New York and London becomes **four hours**. These are the **mismatch weeks**.

## In simple English

America moves its clocks forward a few weeks before Britain does in spring, and moves them back a week after Britain does in autumn. In those in-between weeks, London opens an hour "later" than usual as seen from New York.

## Mathematical definition

- **UK**: British Summer Time runs from the **last Sunday in March** to the **last Sunday in October** (Summer Time Act 1972, as amended; verified). In 2026: 29 March to 25 October.
- **US**: daylight saving time runs from the **second Sunday in March** to the **first Sunday in November** (rule from general knowledge, consistent with NIST's verified 2026 dates: 8 March to 1 November).
- **Mismatch periods**: from the US spring change to the UK spring change (about three weeks; in 2026, 8-29 March), and from the UK autumn change to the US autumn change (one week; in 2026, 25 October-1 November).
- In mismatch periods: `London time = New York time + 4 h` instead of `+ 5 h`.

Algorithm: compute both local times from UTC with a time-zone database; flag `mismatch = (London_offset - NewYork_offset) != 5 hours`.

## How to recognise it

The London equity open (8:00 UK) falls at 04:00 ET instead of 03:00 ET; the 08:30 ET US data releases fall at 12:30 in London instead of 13:30.

## What it may indicate

Nothing about direction. It is a natural experiment: any pattern tied to European participants should move by an hour in ET during these weeks; any pattern tied to US events should not.

## When it fails

- Fixed-offset code ("London open = 03:00 ET") is wrong for about four weeks a year.
- Daylight-saving rules have changed in the past (the current US rule dates from 2007; UNVERIFIED here) and may change again; rely on a maintained time-zone database.
- Tokyo does not shift, so Tokyo events move by an hour in ET whenever the US changes its clocks (twice a year).

## Relevant timeframes and sessions

Mid-March and the last week of October/first days of November.

## Entry, stop and target implications

Session-range levels (for example "London open range") must be computed on London's clock.

## Risk implications

A silent one-hour misalignment contaminates about 8% of trading days with wrong session labels.

## Evidence and sources

NIST (US dates for 2026) and Royal Museums Greenwich / the Summer Time Act summary (UK rule and 2026 dates), via search extracts.

## Experimental results

No project experiments yet.

## Open questions

- None; this is an implementation requirement.
