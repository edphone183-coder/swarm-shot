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
