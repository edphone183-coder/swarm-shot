---
title: "Mark-to-Market and Daily Settlement"
type: concept
tags: [settlement, mark-to-market, clearing, vwap]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.cmegroup.com/trading/equity-index/fairvaluefaq.html
  - https://www.cmegroup.com/articles/faqs/micro-e-mini-equity-index-futures-frequently-asked-questions.html
  - https://www.cmegroup.com/articles/2025/the-30-second-rule-tmacs-role-in-reducing-execution-costs-for-traders.html
  - https://www.cmegroup.com/content/dam/cmegroup/education/files/cme-clearing-risk-management-and-financial-safeguards.pdf
related: ["[[Futures Margin and Leverage]]", "[[Globex Trading Hours and Daily Maintenance Break]]", "[[ES E-mini S&P 500 Contract Specification]]", "[[VWAP and VWAP Bands]]"]
testable_hypothesis: "n/a"
---

# Mark-to-Market and Daily Settlement

## Definition

**Mark-to-market** means that every open futures position is revalued to the exchange's official **daily settlement price**, and the resulting gain or loss (*variation margin*) is paid in cash that day. Losses cannot accumulate unpaid.

## In simple English

Each afternoon the exchange announces an official closing price. If you are winning, cash is added to your account; if you are losing, cash is taken out. Tomorrow starts from that price.

## Mathematical definition

Daily variation for `q` contracts: `VM_t = q x multiplier x (S_t - S_(t-1))`, where `S_t` is the settlement price (for a trade opened today, replace `S_(t-1)` with the trade price).

For the S&P contracts the settlement price is a **30-second volume-weighted average price**:

- ES lead month: VWAP of Globex trades from 14:59:30 to 15:00:00 Central = **3:59:30-4:00:00 p.m. ET**, rounded to the nearest 0.10 index point (per CME settlement documents, some dated 2020-21).
- MES: settles from the **ES** VWAP in the same window, not from MES trades.
- CME notes the same 30-second VWAP is used for daily margin settlement and for deciding which options on futures expire in the money.
- CME Clearing runs mark-to-market twice a day for futures.

Final settlement at expiry is different: it uses the Special Opening Quotation on the third Friday. See [[ES E-mini S&P 500 Contract Specification]].

## How to recognise it

The settlement price is published by CME and usually differs slightly from the last trade at 4:00 p.m. ET and from the last trade at 5:00 p.m. ET when the session ends.

## What it may indicate

Heavy volume in the final thirty seconds before 4:00 p.m. ET is partly mechanical (settlement-linked orders). It is not by itself a directional signal.

## When it fails

- Charting platforms often label the 5:00 p.m. ET last trade as the "close". Indicators built on "the close" then disagree with exchange settlement.
- Before the settlement window moved to 4:00 p.m. ET, CME used 4:14:30-4:15:00 p.m. ET (seen in an older FAQ). The switch date is **UNVERIFIED**.

## Relevant timeframes and sessions

Daily accounting. Intraday strategies that are flat by the close are unaffected in cash terms, but any daily-bar feature should state which "close" it uses.

## Entry, stop and target implications

None directly. For overnight simulation, equity should be marked at settlement, not at the last bar.

## Risk implications

Mark-to-market makes losses immediate: a losing overnight position reduces available capital the same day and can trigger a margin call.

## Evidence and sources

Verification method: cmegroup.com could not be fetched directly from the build environment; facts were confirmed on 2026-12-18 through search-engine extracts of the cited CME pages.

## Experimental results

No project experiments yet.

## Open questions

- Does the project's data vendor report settlement, 4:00 p.m. last trade, or 5:00 p.m. last trade as the daily close?
