# Cycle 023 — Can the RSI(2) rule fit a $10,000 account?

Registered before running: `research/PREREGISTRATION_cycle_023.md` (commit `e4f40fe`). Script and engine options
committed before the run (`87cacd8`). Raw numbers: `results.json`; console: `run.log`.

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only; real ES/NQ futures daily prices (Yahoo, since
2000), paper engine with rolls, one contract, $7 per round trip. Dollar figures are contract dollars at the prices
of the time.

## Verdict: DOES NOT FIT

The registered choice on the search years was `stop_2.0x_cap200` (the current stop, skipping trades that risk
more than $200). On the check years it took **1 trade**: at today's index levels almost every RSI(2) trade risks
more than $200, even with half the current stop. The one stop that still fits today (0.5× the daily range) breaks
the rule: 28–37% wins and a loss on MES in the search years.

## All variants (MES; search = 2001 to 2019-11-14, check = 2019-11-15 to 2026-12-18)

| Stop | Cap $200 | Search: trades / win % / net / median risk | Check: trades / win % / net / median risk | Last 2 years: trades that fit $200 | $10k at 2%, check years |
|---|---|---|---|---|---|
| 0.5× | no | 191 / 37.2% / −$81 / $47 | 95 / 28.4% / +$784 | 21 of 34 | $9,263 (64 taken) |
| 0.5× | yes | 191 / 37.2% / −$81 / $47 | 79 / 26.6% / −$158 | 20 of 20 | $9,263 (64 taken) |
| 0.75× | no | 182 / 47.3% / +$259 / $67 | 88 / 39.8% / +$1,802 | 3 of 31 | $10,021 (38 taken) |
| 0.75× | yes | 182 / 47.3% / +$259 / $67 | 36 / 33.3% / −$172 | 3 of 3 | $9,813 |
| 1.0× | no | 162 / 56.2% / +$1,050 / $87 | 83 / 47.0% / +$1,240 | 0 of 29 | $9,865 (14 taken) |
| 1.0× | yes | 157 / 56.7% / +$1,320 | 12 / 41.7% / +$271 | 0 of 0 | $10,271 (12 taken) |
| 1.5× | no | 141 / 63.1% / +$1,407 / $127 | **71 / 60.6% / +$3,614** | 0 of 24 | $10,367 (2 taken) |
| 1.5× | yes | 127 / 63.0% / +$902 | 2 / 100% / +$367 | 0 of 0 | $10,367 (2 taken) |
| 2.0× (current) | no | 136 / 67.6% / +$2,056 / $167 | 69 / 63.8% / +$2,833 | 0 of 23 | $10,123 (1 taken) |
| 2.0× | yes | 102 / 71.6% / +$2,164 | 1 / 100% / +$123 | 0 of 0 | $10,123 (1 taken) |

MNQ (check from 2024-01-11): no variant fits $200 in the last two years (0 trades fit); uncapped, the 1.5× stop made
+$5,254 (35 trades, 62.9%) against +$2,861 for the current 2.0× stop.

## What this shows

1. **The wall is the price of the index, not the rule.** The search years' median risks ($47–$167 a trade) were
   small because ES and NQ were far lower then. Today one MES contract with a stop of one daily range risks about
   $380, so the $200 cap (2% of $10,000) skips nearly every trade. The registration chose its variant on those
   old dollar figures; that was a weakness of the design, disclosed here.
2. **Tighter stops hurt RSI(2):** win rate and profit fall as the stop shrinks (67.6% at 2.0× → 37.2% at 0.5× on
   MES, search years). The rule needs room to work.
3. **Lead, not adopted:** a 1.5× stop did better than the current 2.0× on the check years on both markets
   (MES +$3,614 vs +$2,833; MNQ +$5,254 vs +$2,861) and on MNQ in the search years, but worse on MES in the search
   years. It was not the registered choice and its check-year advantage was seen after the fact. It still risks
   about $570 per MES trade today.
4. **Account size needed for the current main rule** at today's prices (median risk about $760 per MES contract):
   about **$38,000 at 2% risk per trade**, $76,000 at 1%. With $10,000, one MES contract is about 7.6% risk per trade.

## Consequences

None automatic. The paper rule stays the current RSI(2) (2.0× stop, one contract). The research options added to
the paper engine (`stop_ranges`, `max_risk_usd`) default off and do not change the paper ledgers.
