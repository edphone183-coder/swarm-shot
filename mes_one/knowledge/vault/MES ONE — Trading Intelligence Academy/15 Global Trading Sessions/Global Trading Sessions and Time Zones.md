---
title: "Global Trading Sessions and Time Zones"
type: concept
tags: [sessions, time-zones, asia, london, new-york]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.jpx.co.jp/english/corporate/news/news-releases/1030/20241105-01.html
  - https://www.jpx.co.jp/english/equities/trading/domestic/tvdivq0000006blj-att/tradinghours_eg.pdf
  - https://www.forex.com/en/trading-guides/stock-market-hours/
  - https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500.contractSpecs.html
related: ["[[Globex Trading Hours and Daily Maintenance Break]]", "[[Daylight Saving Mismatch Weeks]]", "[[Intraday Volume and Volatility Seasonality]]", "[[Kill Zones]]", "[[Overnight versus Intraday Returns]]"]
testable_hypothesis: "n/a"
---

# Global Trading Sessions and Time Zones

## Definition

The 23-hour Globex day is conventionally divided into three **sessions** named after the financial centre whose cash market is open: **Asia**, **London (Europe)** and **New York**.

## In simple English

The S&P future trades almost all day and night, but the people trading it change as the sun moves round the world: first Asia, then Europe, then America. Each hand-over brings a burst of activity.

## Mathematical definition

Cash equity market hours in **local time**:

| Centre | Exchange | Local hours | Status |
|---|---|---|---|
| Tokyo | Tokyo Stock Exchange | 9:00-11:30 and 12:30-15:30 (closing auction 15:25-15:30); afternoon close extended from 15:00 on 5 November 2024 | verified at jpx.co.jp |
| London | London Stock Exchange | 8:00-16:30 | verified from several secondary sources (not from the exchange itself) |
| New York | NYSE / Nasdaq | 9:30-16:00 | verified from secondary sources |
| Chicago | CME Globex equity index futures | Sunday-Friday 17:00-16:00 Central (18:00-17:00 Eastern) | verified at CME |

Converted to **New York time (ET)**, for a simulator's session labels:

| Event | ET when US and UK are both on winter or both on summer time | ET in mismatch weeks |
|---|---|---|
| Globex open | 18:00 | 18:00 |
| Tokyo cash open (9:00 JST) | 19:00 in US winter (EST); 20:00 in US summer (EDT) | n/a (Japan has no daylight saving; UNVERIFIED at a primary source) |
| London cash open (8:00 UK) | 03:00 | 04:00 |
| US data releases | 08:30 | 08:30 |
| New York cash open | 09:30 | 09:30 |
| London cash close (16:30 UK) | 11:30 | 12:30 |
| New York cash close / CME settlement | 16:00 | 16:00 |
| Globex close | 17:00 | 17:00 |

(ET conversions are arithmetic from the local hours and the UTC offsets: Tokyo UTC+9; London UTC+0/+1; New York UTC-5/-4.)

![[session-clock-23h.svg]]

## How to recognise it

Label each bar from its UTC timestamp using the `Asia/Tokyo`, `Europe/London` and `America/New_York` time-zone rules. Never hard-code ET offsets.

## What it may indicate

Different liquidity and volatility conditions; see [[Intraday Volume and Volatility Seasonality]].

## When it fails

- "Session" boundaries are conventions. Popular definitions (for example "London session 3:00-12:00 ET") vary between sources.
- During [[Daylight Saving Mismatch Weeks]] European events arrive one hour later in New York time.
- Local holidays (Japan, UK, US) change participation; a UK bank holiday is a normal Globex day with a quiet European morning.

## Relevant timeframes and sessions

All.

## Entry, stop and target implications

Session highs and lows (Asia range, London range, overnight range) are popular reference levels. Compute them from session labels that respect daylight-saving rules.

## Risk implications

Overnight sessions are thinner; cost and slippage assumptions should be higher there.

## Evidence and sources

Tokyo hours from Japan Exchange Group releases; London and New York hours from broker education pages (secondary); Globex hours from CME. Direct fetch of all sites was blocked; search extracts were used.

## Experimental results

No project experiments yet.

## Open questions

- Should the simulator define the Europe session by Frankfurt/Eurex hours instead of London's? (Eurex hours not researched.)
