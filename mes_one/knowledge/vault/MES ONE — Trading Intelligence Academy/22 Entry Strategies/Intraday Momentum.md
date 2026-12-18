---
title: "Intraday Momentum"
type: paper
tags: [intraday-momentum, entry, spy, evidence]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:2:p:394-414
  - https://profiles.wustl.edu/en/publications/market-intraday-momentum/
  - https://www.alexandria.unisg.ch/handle/20.500.14171/122124
  - https://www.cxoadvisory.com/momentum-investing/complex-intraday-time-series-momentum-strategy-applied-to-spy/
  - https://www.quantconnect.com/terminal/cache/embedded_backtest_fd22e7bd368af4d6bd31153c9f8c4dad.html
related: ["[[Opening Range and Opening Range Breakout]]", "[[Time-Series Momentum]]", "[[Win Rate, Payoff Ratio and Expectancy]]", "[[Intraday Volume and Volatility Seasonality]]", "[[VWAP and VWAP Bands]]", "[[Overnight versus Intraday Returns]]"]
testable_hypothesis: "Regress the MES return from 3:30 to 4:00 p.m. ET on the return from the prior 4:00 p.m. close to 10:00 a.m. ET; the hypothesis is rejected for this project if the out-of-sample R-squared is not positive or the implied trade does not cover a $4.50 round trip."
---

# Intraday Momentum

## Definition

**Market intraday momentum** is the finding of Gao, Han, Li and Zhou (2018) that the stock market's return in the **first half hour** of the trading day (measured from the previous close) positively predicts its return in the **last half hour**.

## In simple English

If the market is up by 10 o'clock compared with yesterday's close, it has tended to rise a little more in the final thirty minutes of the day; if it is down, it has tended to fall a little more. The effect is real in the data studied but small.

## Mathematical definition

Let `r_1 = P(10:00) / P(previous 16:00) - 1` and `r_13 = P(16:00) / P(15:30) - 1`. Predictive regression: `r_13 = a + b x r_1 + e`, with `b > 0`.

Reported (working-paper version, SPY, sample 1993-2013 in the published paper):
- R-squared using the first half-hour return: **1.6%**.
- Adding the second-to-last half-hour return: **2.6%**.
- Out-of-sample R-squared using the first half-hour return: **1.2%**.

A later study cited in the search results reports the pattern in 12 of 16 developed markets.

Simple rule: at 15:30 ET go long if `r_1 > 0`, short if `r_1 < 0`; exit at 16:00.

## How to recognise it

Needs only the previous close and the 10:00, 15:30 and 16:00 prices.

## What it may indicate

The authors link the effect to trading by investors who rebalance late in the day and to late-informed traders. More recent practitioner discussion attributes late-day continuation to hedging flows; that attribution was not verified here.

## When it fails

- **Size.** An R-squared of 1-2% means 98% of last-half-hour variation is unexplained. The expected gain per trade is a small fraction of a typical half-hour move and must pay the spread twice.
- **Instrument and period.** Evidence is for the SPY ETF, 1993-2013. Persistence after publication and transfer to MES are untested here.
- **Strategy claims built on it are weaker evidence.** Zarattini, Aziz and Barbon (2024, Swiss Finance Institute working paper, not peer-reviewed) report for an SPY intraday momentum strategy (2007 to early 2024) a total return of 1,985% net of costs, 19.6% annualised and a Sharpe ratio of 1.33. A third-party summary describes it as breakouts from a "noise area" around the open checked every half hour with VWAP-based trailing stops. A third-party implementation on QuantConnect labelled as based on the paper shows a Sharpe ratio of about 0.49 and about 9.9% annual return. Different implementations, very different results: execution assumptions dominate.

## Relevant timeframes and sessions

US cash session only: 9:30-10:00 a.m. and 3:30-4:00 p.m. ET.

## Entry, stop and target implications

The documented effect is a **time-in, time-out** trade (enter 15:30, exit 16:00) with no price target. It does not fit a planned 3:1 stop/target template; forcing one onto it creates a different, untested strategy.

## Risk implications

One trade per day, about 252 per year; by [[Multiple Testing in Finance - Harvey Liu Zhu]] reasoning, several years of data are needed for a t-statistic above 3.

## Evidence and sources

Gao, L., Han, Y., Li, S. Z. and Zhou, G. (2018), "Market intraday momentum", Journal of Financial Economics 129(2), 394-414. Publication details and abstract verified; the R-squared figures come from the working-paper version and should be checked against the published tables.

## Experimental results

No project experiments yet.

## Open questions

- Does the effect exist in ES/MES futures after 2013, net of costs?
- Is it concentrated on high-volatility or news days?
