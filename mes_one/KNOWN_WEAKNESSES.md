# Known weaknesses — ranked by estimated impact

1. **No demonstrated edge.** Cycle 001 found none in six rule-based strategies or the trade-quality model.
   The system is a sound research engine with no profitable model inside it yet. The champion is NO-TRADE.
2. **Far too little data.** 58 tradable days (35 research, 23 holdout) from one quarter of 2026. Nothing can be
   concluded about other regimes. The holdout is now used and counts as contaminated for future selection.
3. **Unverified third-party data.** A GitHub mirror of TopstepX bars with no licence and no contract identifiers.
   It is an unadjusted continuous series with a roll on 13–15 March 2026. Not an official CME feed.
4. **No tick, quote or order-book data.** Bid/ask spread, queue position, partial fills and true intrabar order are
   unknown. Order-flow features (delta, absorption, book imbalance) are disabled, not approximated.
   The one-second bars cover only parts of 28 days and are used for the same-bar study only.
5. **Costs are a blunt all-in number.** $7 per round trip stands for commission, fees, spread and slippage. Verified
   fees are roughly $1–$1.50 per round trip, so the remainder is an assumed slippage allowance, not a measurement.
6. **The 3:1 net rule forces very distant targets.** A 5-point stop needs a 20.75-point target at $7 costs
   (see DISCOVERIES.md). Whether a different exit geometry suits MES better is untested.
7. **No live or historical news.** Network policy blocks news and economic-data hosts. Only an offline FOMC schedule
   exists, compiled from search extracts rather than a direct fetch of federalreserve.gov. Event features are off.
8. **Strategy parameters are untuned priors.** Deliberate (tuning on 35 days would be noise mining), but it means the
   strategies are generic textbook versions, not the prior system's V128/V132 logic, which cannot be reproduced here.
9. **Regime model, entry-timing model, stop/target models, reinforcement learning, computer vision:** not built.
   Only the trade-quality (meta-label) model exists. Building more models before there is data to train them would
   add complexity without evidence.
10. **Minor simulator findings left open** (reports/audit_findings.md): F-02 (a scheduled exit on a bar that opens
    through the stop applies exit slippage rather than stop slippage — identical at zero slippage), F-03 (target one
    tick too far for non-dyadic minimum RR such as 2.7; exact at 3.0), F-06 (reason-code wording).
11. **Early-close sessions are not modelled** (features assume a 16:00 ET close); holidays are excluded by coverage.
12. **Monte Carlo sensitivity grids** (cost multiplier, edge decay, risk fraction) are not implemented.
13. **Dashboard is a static generated page**, not a live application with start/pause controls or a FastAPI backend.
14. **Vault facts rest on search extracts.** cmegroup.com and federalreserve.gov could not be fetched directly;
    26 lines are flagged UNVERIFIED inside the notes.


---

## Update after cycle 002 (2026-12-18)

Changes to the ranking above:

- **Item 1 (no demonstrated edge) is now firmer.** The result replicated on 318 further days. The strategy family
  tested earns nothing before costs. This is the dominant weakness and no amount of engineering around it helps.
- **Item 2 (too little data) is partly relieved.** 425 tradable days of ES one-minute data are now available, 106
  of them sealed. It is still one unverified source with patchy coverage, and it is ES, not MES.
- **New: the 3:1-after-costs rule is a structural handicap.** It pushes targets 4 to 6 times the stop away and
  makes fixed costs a large share of risk on tight stops (`DISCOVERIES.md`, D1 and D14). The rule is the owner's and
  has not been changed. Whether research may explore lower reward-to-risk is an open question for the owner.
- **New: results on the 2020–2024 file are a proxy.** ES prices with MES economics. MES spreads and fills are not
  modelled separately.
- **New: the random-walk target benchmark is biased** for time-limited trades (D13) and needs a horizon-aware
  replacement.
- **New: the trade-quality model's validation must include a cost-free measure** (D12). The existing gate test is
  correct as written but can be satisfied by stop-width selection alone.
- **New: Yahoo Finance and Stooq could not be used.** Yahoo refuses automated clients; Stooq reset the connection.
  No workaround was attempted.
- The runner's descriptive text still assumes two datasets by name; adding a third needs a small edit.

## Cycle 003 update

- **Resolved in part: reward-to-risk below 3:1 has now been researched** (owner asked for it). The default 3:1
  profile is unchanged; lower shapes live only in `mesone/learning/`.
- **New: the $7 round trip is 14 ticks on MNQ.** It is the project's standard cost and may overstate real
  micro-Nasdaq costs. Real costs have not been verified. The win-rate-first run breaks even only below $1.61.
- **New: the NQ stream uses NQ prices with MNQ economics**, a proxy, and its roll days are excluded by a price-gap
  heuristic because the file has no contract identifiers.
- **New: the two streams overlap in time (2020-11 to 2021-12)** and the markets are correlated. Replication on ES
  is weaker evidence than a truly separate market period would be.
- **New: the 127-day ES holdout from cycle 002 is spent.** Unseen data is now only the two sealed vaults.
- **New: the learner is a simple model** (one linear layer per shape with calibration). A richer model was not
  tried. With pre-cost results near zero in every cut, model capacity is unlikely to be the constraint.
- **New: no delay or cost re-simulation in cycle 003.** Cost figures in the report are arithmetic on fixed trades.
- **New: 100,000 one-at-a-time trades cannot be produced from the data held.** The best run has 4,813.
- The dashboard does not yet show cycle 003.

## Cycle 004 update

- **New: overnight costs are assumed equal to daytime costs ($7).** Night-time spreads are usually wider; real
  results in Asia hours would be worse than shown.
- **New: session boundaries are fixed in New York time.** London and Tokyo clock changes are ignored.
- **New: the economic-calendar file has poor timestamps.** Most rows carry a placeholder time; standard release
  times are substituted for listed releases. It ends 2025-04-07 and is not a live feed. No headline news is used.
- **New: published rules came from secondary sources.** The papers could not be opened from this environment.
- **New: the noise rule is an adaptation** (fixed 3:1 bracket, wider stop), not a replication of the paper.
- **New: the ES file has few overnight bars,** so its Asia and London results rest on small counts.
- **New: realised payoff at 3:1 is about 1.5,** because of session-end and four-hour exits. A trailing exit, as in
  the published method, has not been built.
- The lead in D22 is one arm of six, picked after the fact.

## Cycle 005 update

- **The NQ sealed data (2022–2025) is spent.** It was used once, as registered. The only unseen data left is the
  106-day ES vault (2024-02-13 to 2024-07-19), too short to settle anything alone.
- **No edge has survived an out-of-sample test in five cycles.** The best rule is break-even after costs.
- **Results near break-even depend on the cost assumption.** $7 per round trip has not been verified for MNQ.

## Cycle 006 update

1. **The one profitable rule is long-only and was measured in a bull market.** NQ rose about fivefold in the test
   decade. It has not been tested through 2000–2002 or 2008. Its only bear-market evidence is 2022 (4 trades).
2. **Unseen evidence is 33 trades.** Three markets that move together, under seven months.
3. **It is too large for $10,000.** Planned risk per micro contract is 3% to 10% of that account. Under the
   project's 0.5% limit it cannot be traded at all.
4. **It earns less than holding the index.** Its case rests on lower drawdown, which is a risk preference.
5. **Few large winners carry it.** Unseen-data profit is negative in each market without the five best days.
6. **Overnight and weekend gaps are borne in full.** 59 session-break jumps of 0.5% or more sit outside roll weeks.
7. **Roll handling is by calendar.** The rule holds nothing for about 12% of days. A vendor rolling outside that
   window would put a false jump into the series; none of 0.5% or more was found outside it that was not news.
8. **The learner adds nothing at this trade frequency**, and its intraday design hid an error on multi-day trades
   until it was checked.
9. **Daily intervals book a multi-day trade's profit on its entry day.**

## Cycle 008 update

1. The 75% shape loses about three times what it wins; its ten-year daily result is indistinguishable from zero
   and it turns negative at a $12 fee. 2018 alone lost $3,451.50.
2. No sealed data remains. Every future test needs new dates (forward paper-tracking) or new history.

## Cycle 009 update

1. **The challenger `swing_long` failed on Nasdaq 2000–2014** (daily QQQ, 23.3% wins, −$2,388.66). It has worked
   only in rising markets. It should not be traded on the strength of 2015–2025.
2. The daily-bar test is an approximation: ETF prices with a fixed futures ratio, no rolls, and every day that
   touches both stop and target counted as a stop.

## Answering common doubts about autonomous trading AI (2026-12-19)

| Doubt | What MES One does | What remains true |
|---|---|---|
| Leverage magnifies errors; a glitch can wipe an account | Simulation only; one contract; every trade has a stop; 17R circuit breaker pauses a version after an abnormal losing run | With a real small account one micro contract is already large (cycle 013: $1,000 accounts were wiped out in most paths) |
| Black swans: history breaks down | No averaging down, no martingale; trend and calm filters kept the main rule out of the 10 worst days of 1999–2024 | Gaps can jump stops: worst trade −3R (2011-03-15); a new kind of crisis can be worse |
| Overfitting and regime changes | Pre-registration, held-back years, Bonferroni, walk-forward models; 20 cycles, ~12,000 rules tested, nearly all rejected | The main rule itself lost money 2011–2016 (−39R); a regime change can do that again |
| Latency and slippage vs HFT | Decides once a day on daily bars, so milliseconds do not matter; $7 per round trip includes slippage | Gap slippage at the open is real and modelled; fast intraday rules all failed after costs |
| Liquidity traps, flash crashes, stop hunts | Only liquid index micros; nothing held into roll weeks; fills at the stop or worse, never better | Overnight and news gaps remain |
| Regulation, accountability | Never connected to a broker; no orders; nothing like spoofing is possible | Any live use needs the owner's own decision and broker rules |

## Cycle 021 update (2026-12-19): capital and the newest unseen data

1. **The main paper rule C_calm lost on real futures, 2025-07-18 to 2026-12-18** (never used to choose it):
   MES 31 trades, 22.6% wins, −4.8R (−$2,366); MNQ 33 trades, 18.2% wins, −12.3R (−$9,950). Not enough trades to
   reject it (about 6% chance at a 30% true win rate), but it is the newest evidence and it is negative.
2. **A $10,000 account cannot trade it at sane risk.** One contract risks about $371 (MES) or $782 (MNQ) today;
   at 0.5–2% per trade every trade is rejected; at 10% the real trade order fell below $5,000 within a dozen trades.
3. **Profit is concentrated.** All years: MNQ's net turns negative without its 10 best trades, MES's without its
   5 best; MES 2015-on is +$20 without its best 3 months.
4. **$30,000 a month is not supported:** at most 1.7% of a million resampled paths, even at a reckless 25% risk.
   Demonstrated MNQ profit (2015 on) is about $4,445 per contract per year. See `reports/cycle_021/REPORT.md`.

## Cycle 022 update (2026-12-19): real futures

1. C_calm failed the real-futures unseen test on MNQ (2024-01 to 2026-12: 52 trades, −$2,980) and would have
   tripped the 17R breaker in 2005–2006 on real futures.
2. RSI(2) held up (99 unseen trades, both markets positive) but is not statistically significant (p 0.19), its average
   loss exceeds its average win, and it lost on MNQ since 2025-07 (−$1,962).
3. Cycle 021's recent-futures C_calm figures used a two-year feed with a short warm-up; corrected figures in cycle 022.

## Cycle 024 update (2026-12-19)

1. RSI(2)'s pass on Dow and Russell rests on dollar figures that grow with the index level; in risk units the
   evidence is weaker (p ≈ 0.08–0.10) and Russell's profit comes from 2026 alone.
2. The project has no live, verified economic calendar after 2025-04-07; news inputs cannot be used on paper yet
   (and the cycle 024 news filter did not help).

## Cycle 026 update (2026-12-19)

High trade counts are not available: the RSI(2) rule on 1-minute bars trades 21 times a day at 60% wins but makes
$0.22 a trade before costs, so it loses $2.66–$6.78 a trade after costs. No intraday rule in this project has beaten
its costs.

## Cycle 040 update (2026-12-19): the main rule's edge is a recent-era effect

- On S&P 500 history 1962–1987 (never used before) the main RSI(2) rule LOST: 247 trades, −0.084R a trade. On
  1988–1999 it was about flat (+0.027R, not significant). Its positive record is 2000–2026 only. If markets return to
  the older behaviour (dips that keep falling), the main rule would lose; the paper record and the circuit breaker
  are the guard.
- The turn-of-month engine's unseen-history result (+0.27R) is probably inflated by stale cash-index prices; plan with
  the futures figure (+0.04R).
