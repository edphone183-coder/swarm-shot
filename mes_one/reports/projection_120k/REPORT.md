# Standing projection — 120,000 trades starting from $1,000

**RESAMPLED REAL TRADES — NOT NEW MARKET EVIDENCE.** Registered: `research/PREREGISTRATION_cycle_034.md`. Rerun with
`python -m mesone.pipeline.run_projection_120k` (raw numbers in `results.json`). Updated 2026-12-19 (cycle 034; scenario E from cycle 035).
2,000 paths of 120,000 trades each, drawn in blocks of 5 real trades. The projection is only as good as the edge
behind it: cycle 031 puts the chance that the main rule's edge is real at about 35–70%.

## Main rule (RSI(2), 1.5x stop, MES/MNQ/MYM/M2K)

725 real trades 2003–2026, +0.091R a trade, about **+$59 a trade** at today's prices (risk of one contract today:
M2K $375, MYM $419, MES $571, MNQ $1,154). It makes about 38 trades a year, so **120,000 trades would take about
3,200 years**.

| Scenario | Trades taken | Out (< $100) | Ending balance after 120,000 trades: 5% / median / 95% | Ends above $1,000 |
|---|---:|---:|---|---:|
| A. $1,000, 2% risk limit, whole contracts | **0** | 0% | $1,000 / $1,000 / $1,000 | 0% |
| B. $1,000, always 1 contract, no risk limit | until out | **74.7%** (median after **5 trades**) | −$783 / −$133 / $7.2M | 25.4% |
| C. Enough capital, 1 contract a trade, no compounding | 120,000 | 0% | +$6.6M / +$7.0M / +$7.4M profit | 100% |
| C with costs doubled | 120,000 | 0% | +$5.7M / +$6.2M / +$6.6M profit | 100% |

- **A:** with $1,000 the bot cannot take a single trade within the risk rules: the cheapest contract risks $375.
- **B:** ignoring the risk rules, three accounts in four are wiped out, typically within the first 5 trades, and a
  single loss can be larger than what is left (negative balances: you would owe the broker). The quarter that
  survives the start grows large only over thousands of years.
- **C:** the edge itself adds up to about $7 million over 120,000 trades, i.e. about $2,200 a year at the real pace.
  This assumes the edge is real and unchanged for 3,200 years, which nobody can know.

## 20-a-day rule (cycle 026: 1-minute RSI(2) on NQ, one MNQ contract, $2.88 a trade)

55,081 real trades, 20.9 a day, **−$2.66 a trade after costs**. 120,000 trades would take about 5,700 trading days
(23 years).

| Scenario | Out (< $100) | Median trades until out | Ending balance: 5% / median / 95% | Ends above $1,000 |
|---|---:|---:|---|---:|
| D. $1,000, 1 MNQ contract | **100%** | **317 (about 15 trading days)** | $48 / $89 / $99 | 0% |

## E. Zero wipe-out sizing (cycle 035, `reports/cycle_035/REPORT.md`)

Same main rule, whole contracts limited to 2% risk and never more than half the start at risk if a loss is 2x its plan.

| Start | Wiped out | Ends below start (120k trades) | Lowest balance | After 1 year: % down / median | After 5 years: % down / median |
|---:|---:|---:|---:|---|---|
| $1,000 | 0% | 0% | $1,000 | **takes no trades** | takes no trades |
| $25,000 | **0%** | 1.8% | $18,442 | 32% / +$573 a year | 16% / +$555 a year |
| $50,000 | **0%** | 0.0% | $31,483 | 29% / +$2,041 a year | 12% / +$1,796 a year |

## In one line

With $1,000: the main rule can't trade safely, and trading it anyway wipes out 3 accounts in 4 within a few trades;
the 20-a-day rule wipes out every account in about three weeks. The only profitable path in this project is the slow
main rule with enough capital (about $25,000 or more per market for 2% risk).
