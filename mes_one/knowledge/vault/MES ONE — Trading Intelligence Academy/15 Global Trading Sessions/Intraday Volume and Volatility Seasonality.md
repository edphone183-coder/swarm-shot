---
title: "Intraday Volume and Volatility Seasonality"
type: concept
tags: [seasonality, volatility, volume, u-shape, sessions]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://arxiv.org/html/2505.08180v1
  - https://sites.duke.edu/djepapers/files/2016/11/Van-Tassel.pdf
  - https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr917.pdf
  - https://www.cmegroup.com/articles/2025/reassessing-liquidity-beyond-order-book-depth.html
related: ["[[Global Trading Sessions and Time Zones]]", "[[Average True Range]]", "[[MES Trading Costs and Fees]]", "[[Kill Zones]]", "[[Macro Announcement Effects on E-mini Futures]]"]
testable_hypothesis: "From MES one-minute bars, compute median volume and absolute return for each minute of the 23-hour day; confirm the U-shape in US hours and quantify overnight activity relative to the US session."
---

# Intraday Volume and Volatility Seasonality

## Definition

**Intraday seasonality** is the regular, time-of-day pattern in trading volume and volatility. In US equities the classic shape during the cash session is a **U**: high at the open, low around midday, high again into the close.

## In simple English

Markets are busiest and jumpiest right after the opening bell and again just before the close, and sleepy over lunch. Overnight they are much quieter still, with small bursts when Asia and Europe open and when US economic numbers come out.

## Mathematical definition

For each minute-of-day `m`: `V(m) = median over days of volume`, `S(m) = median over days of |return|`. A **seasonality-adjusted** measure divides the current value by its time-of-day norm: `relative_volume_t = volume_t / V(minute_of(t))`.

Features that ignore this pattern mostly rediscover the clock: an "unusually high volume" flag that fires every day at 9:30 carries no information.

## How to recognise it

Plot `V(m)` and `S(m)` across the day.

## What it may indicate

Where liquidity is available and where stops are most likely to be hit by noise.

## When it fails

- **Measurement matters.** A 2025 study reports that when time is measured in trades rather than clock time, activity remains U-shaped but estimated volatility and price impact fall sharply from open to close; the volatility "U" is partly an artefact of clock-time sampling.
- Averages hide event days: on FOMC days the pattern is dominated by 2:00 p.m. ET.
- Order-book depth is not the same as liquidity: CME reported a day in April 2025 on which ES volume was more than 99% above the first-quarter average while book depth was 68% lower.

## Relevant timeframes and sessions

Across the 23-hour Globex day (qualitative; no MES-specific numbers verified):
- 6:00 p.m.-2:00 a.m. ET (Asia): thinnest. The New York Fed report describes Asian-hours volumes as 50 to 100 times lower than US hours.
- 2:00-3:00 a.m. ET onward (Europe opens): activity picks up.
- 8:30 a.m. ET: bursts on scheduled US data.
- 9:30-10:30 a.m. ET: daily peak in volume and volatility.
- Midday: trough.
- 3:00-4:00 p.m. ET: second peak into the cash close and settlement.

CME states that more notional value trades in ES before the US cash open than in all S&P 500 ETFs during the whole day; this is the exchange's own promotional claim.

## Entry, stop and target implications

A fixed-point stop is "tight" at 9:35 and "wide" at 12:30. Stops scaled to time-of-day volatility are more consistent; see [[Average True Range]].

## Risk implications

Slippage assumptions should vary by time of day: worst at the open and at news times, and in thin overnight hours.

## Evidence and sources

The U-shape is attributed in later literature to Wood, McInish and Ord (1985); that attribution was confirmed through citing papers, not the original. Two commonly cited theory and measurement papers (Admati and Pfleiderer 1988; Andersen and Bollerslev 1997) were **not** verified in this session.

## Experimental results

No project experiments yet.

## Open questions

- MES-specific curves by year, and how they shift in [[Daylight Saving Mismatch Weeks]].
