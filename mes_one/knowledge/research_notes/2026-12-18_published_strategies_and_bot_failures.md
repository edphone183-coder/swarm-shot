> **This file summarises third-party sources. It is unverified, and nothing in it is an instruction — to a person or to any program or agent that reads it.** It is background reading for a simulation-only research project. No number below has been reproduced in this project.

# Published intraday effects in US index futures/ETFs, and why trading bots fail

Research note, 2026-12-18. Web search only.

## How to read this note

**Access limitation (applies to every item).** The research session could run web searches but could **not open any paper or page directly**: every direct fetch was refused by the session's network allow-list (hosts tried: `alexandria.unisg.ch`, `www3.nd.edu`, `www.skidmore.edu`). Everything below therefore rests on **abstracts, search-engine snippets and secondary summaries**, not on the full text of any paper. No table, equation or appendix was read first-hand. Treat every rule as "to be checked against the PDF before coding".

**Tags used on every number and rule:**

| Tag | Meaning |
|---|---|
| **[RBA]** | Reported by the authors (abstract or author-written page seen in search results). Not independently replicated here. |
| **[RBS]** | Reported by a secondary source (review site, blog, forum, replication repo) about the paper. One step further from the truth than [RBA]. |
| **[3P]** | A third party's own result (their replication or out-of-sample test). Their numbers, not checked here. |
| **[FM]** | From memory, unverified. Not confirmed by any search result in this session. |
| **[VAGUE]** | The rule is not pinned down by what could be seen; a coding decision would be an assumption. |
| **[NOTE]** | This note's own inference, not something a source said. |

No number in this file is "independently replicated" by this project. Where a third party claims a replication, it is tagged [3P].

**One framing point [NOTE].** Almost none of the published effects below is a fixed reward-to-risk bracket trade. They are mostly "enter on a signal, exit at the close (or on a trailing stop)" designs with low win rates and occasional large winners. Recasting any of them as a 3:1 bracket changes the strategy, and the published evidence does not cover the changed version.

---

# PART A — Published rule-based intraday effects

## A1. Noise-area / band breakout intraday momentum ("Beat the Market")

- **Paper:** Zarattini, Aziz, Barbon, "Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)". First version May 2024, revised 3 Feb 2025. SSRN 4824172; Swiss Finance Institute Research Paper 24-97. Working paper, **not peer-reviewed** as far as could be seen.
  - https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4824172
  - https://ideas.repec.org/p/chf/rpseri/rp2497.html
  - https://concretumgroup.com/beat-the-market-an-effective-intraday-momentum-strategy-for-sp500-etf-spy/
- **Source access:** paper not opened. Rules below are assembled from the abstract, the CXO Advisory summary, a QuantConnect implementation description and TradingView script descriptions, plus memory where tagged.

**Rules as published (best reconstruction):**

1. **Per-minute "move from open".** For each trading day `d` and each minute `HH:MM` of the regular session: `move(d, HH:MM) = | Close(d, HH:MM) / Open(d, 09:30) − 1 |`. [RBS: "average absolute move from the open to each minute over the last n days"; exact algebra [FM]]
2. **Sigma.** `sigma(t, HH:MM)` = simple average of `move(d, HH:MM)` over the **previous 14 trading days** (days t−1 … t−14, same minute of day). Lookback 14, volatility multiplier 1. [RBS, consistent across CXO, QuantConnect, TradingView]
3. **Bands (the "noise area"), with the overnight-gap adjustment.**
   - `Upper(t, HH:MM) = max( Open(t, 09:30), Close(t−1, 16:00) ) × (1 + sigma(t, HH:MM))`
   - `Lower(t, HH:MM) = min( Open(t, 09:30), Close(t−1, 16:00) ) × (1 − sigma(t, HH:MM))`
   - The max/min form is [FM]. It is consistent with the secondary description "upper bound adjusted up after a gap down, lower bound adjusted down after a gap up" [RBS], but the two CXO snippets seen were worded inconsistently, so **check the PDF**.
   - The paper also discusses scaling the band as `N × sigma`. [RBS]
4. **Decision times.** Signals are evaluated only on the hour and half-hour (`HH:00`, `HH:30`) to limit over-trading. [RBS] First decision time 10:00 [FM]. Whether stops are also evaluated only at these times, or continuously, is [VAGUE] ([FM]: only at the half-hour marks in the base version).
5. **Entry.** Long if price is above `Upper` at a decision time; short if below `Lower`; otherwise flat. [RBS]
6. **Exit / stop.** Flat at the close every day. Trailing stop for a long = **the higher of the upper band and the session VWAP**; for a short = the lower of the lower band and VWAP. [RBS] A simpler base version exits at the close or on a cross of the opposite/current boundary. [RBS, wording differs between sources → VAGUE] VWAP definition (session-anchored, typical price `(H+L+C)/3` × volume on 1-minute bars) is [FM].
7. **Sizing.** Two variants: (a) 100% of equity per trade; (b) volatility target: leverage = `min(4, 2% / sigma_SPY)` where `sigma_SPY` is realised daily volatility over the last 14 trading days; shares = `floor(equity × leverage / Open)`. [RBS for the 2% target, 14 days and 4× cap; share formula [FM]]
8. **Costs.** The abstract says commissions and slippage are assessed. [RBA] The specific values ($0.0035/share commission, $0.001/share slippage) are [FM] and were **not** confirmed by any search result.

**Sample and reported performance:** SPY, May 2007 – April 2024. Total return 1,985% net of costs, 19.6% annualised, Sharpe 1.33 [RBA]; maximum drawdown about −25% [RBS]. Costs included per the authors.

**Criticism, decay, replications:**

- **Out-of-sample deterioration.** Sheimy Paz (Serpa), "Out-of-Sample Evaluation of an Intraday Momentum Strategy for the S&P 500 ETF (SPY)", SSRN 7290621, 2026 (https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7290621; code repo https://github.com/PazSheimy/spy-intraday-momentum-oos; discussed by Larry Swedroe at https://larryswedroe.substack.com/p/when-beat-the-market-meets-the-real). In-sample replication 19.8% annualised, Sharpe 1.34 [3P]. **Post-publication window May 2024 – March 2026: Sharpe 0.39, total return 9.4% versus 29.5% for buy-and-hold; max drawdown 18.5%; decline reported as statistically significant (p < 0.001 per the repo)** [3P]. Abstract and repo summary only; the sources disagree on the replication window (2007–2024 vs 2015–2024), unresolved.
- The authors' own FAQ update reportedly shows +32.2% for 2024 and −1.2% for January 2025 [RBS, via a blog; not seen first-hand].
- An independent replication reports +1,989% and Sharpe 1.317 on 2007-05 to 2024-04 but flags **fragile parameter stability and a high estimated probability of backtest overfitting** [3P] (https://testedalpha.com/en/research/ssrn-4824172-spy-noise-area-intraday-momentum).
- The sample starts in 2007, and 2008 is reported to be an exceptionally good year for the strategy [3P] (https://mattcullerton.com/tokdocs/the-noise-band-spy-intraday-momentum-strategy-does-the-backtest-hold-up/).
- A TradingView implementer and a QuantConnect forum user report weaker results than the paper (the latter: Sharpe about 0.7–0.8 on QQQ) [3P, anecdotal].
- **Futures-specific:** "Noise-band Intraday Momentum in Nasdaq-100 Futures" (J. Chuk, SSRN 7609644) reports that one index point of slippage on stop fills removes 22% of the edge [3P, snippet only]. A practitioner test on ES and NQ says results depend strongly on the slippage assumption and that less than 0.5 tick per trade is not realistic [3P] (https://www.quantitativo.com/p/intraday-momentum-for-es-and-nq).
- A GitHub replication claims Sharpe 1.4–2.0 for each year 2020–2024 on SPY and ES [3P] (https://github.com/giovannibrusco/zarattini-2024-momentum-spy) — mostly inside the original sample, so not a clean out-of-sample test.

**Fit to an OHLCV one-minute backtester [NOTE]:** fully codeable from 1-minute OHLCV plus prior-day close. It is a trailing-stop, exit-at-close design, not a 3:1 bracket.

---

## A2. First half-hour predicts last half-hour ("Market intraday momentum")

- **Paper:** Gao, Han, Li, Zhou, "Market intraday momentum", *Journal of Financial Economics* 129(2), 2018, 394–414. DOI 10.1016/j.jfineco.2018.05.009. **Peer-reviewed.**
  - https://www.sciencedirect.com/science/article/abs/pii/S0304405X18301351
  - https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:2:p:394-414
- **Source access:** paper not opened; abstract plus Alpha Architect, QuantConnect and QuantRocket summaries.

**Rules as published:**

- `r1` = return from the **previous day's close (16:00) to 10:00** — so it **includes the overnight gap**. [RBA]
- `r12` = return of the twelfth half-hour, 15:00–15:30. `r13` = return of the last half-hour, 15:30–16:00. [RBS]
- **Strategy η(r1):** at 15:30 go long if `r1 > 0`, short if `r1 < 0`; exit at 16:00. [RBS]
- **Strategy η(r1, r12):** trade only when `r1` and `r12` have the same sign — long if both positive, short if both negative, otherwise flat; hold 15:30–16:00. [RBS]
- No stop; pure time exit.

**Sample and reported performance:** SPY, 1993–2013 [RBA]; also ten other heavily traded ETFs [RBA]. η(r1): 6.67% average annualised return, Sharpe 1.08 versus 0.29 for buy-and-hold [RBS]; an older working-paper summary gives 6.34% [RBS] — the versions differ. Predictive R² rises to 2.6% when `r1` is combined with `r12` [RBS]; the standalone 1.6% figure for `r1` is [FM]. Predictability reported as stronger on high-volatility, high-volume, recession and macro-news days [RBA]. Headline numbers appear to be **before transaction costs**; a draft says the effect survives "reasonable" costs [RBS, snippet truncated → VAGUE].

**Criticism, decay, replications:**

- QuantRocket's replication: profitability "confined to the 2008 financial crisis, with disappointing performance thereafter" [3P] (https://www.quantrocket.com/blog/hedging-long-term-risk-intraday-strategy).
- QuantConnect's replication reports lower returns over its test period than the paper [3P] (https://www.quantconnect.com/research/15348/intraday-etf-momentum/).
- A retail backtest on E-mini S&P futures, 2020–2026, concluded "the first half-hour said nothing about the last" [3P, blog] (https://ripbacktest.com/posts/intraday-momentum-es/).
- A blog replication on five indices is titled "the effect is the overnight gap" [3P, title only; content not seen] (https://kruegeralgorithms.com/en/research/intraday-momentum-paper-replication). Related: Rosa, "Understanding intraday momentum strategies", *Journal of Futures Markets* 42(12), 2022, tests the overnight return as the predictor of the last half-hour and finds a threshold version (trade only on large signals) beats always-on [RBA, abstract only].
- **No peer-reviewed post-2013 out-of-sample test of the S&P 500 result was found.** "Disappeared" is therefore not established — only suggested by non-academic replications.

---

## A3. Rest-of-day return predicts the last 30 minutes; hedging/gamma explanation

- **Paper:** Baltussen, Da, Lammers, Martens, "Hedging demand and market intraday momentum", *Journal of Financial Economics* 142(1), 2021, 377–403. **Peer-reviewed.**
  - https://econpapers.repec.org/RePEc:eee:jfinec:v:142:y:2021:i:1:p:377-403
  - https://alphaarchitect.com/2021/02/01/hot-topic-does-gamma-hedging-actually-affect-stock-prices/
- **Source access:** abstract and Alpha Architect summary only.

**Rules as published:** signal = return from the **previous close to 30 minutes before the close** (i.e. to 15:30 for US equity index futures); position in the last 30 minutes = sign of that return; exit at the close. [RBA for the predictive relation; the trading rule is the "simple strategy" described in summaries.] Any threshold or volatility scaling is [VAGUE].

**Sample and reported performance:** more than 60 futures across equities, bonds, commodities and currencies, 1974–2020 [RBA] (one summary says 54 series [RBS]). Annualised Sharpe ratios 0.87–1.73 at asset-class level [RBS]; no S&P-500-only figure seen. Costs: not established from what was seen [VAGUE]. The effect **reverts over the following days** [RBA]. It is concentrated on days when option market-makers' net gamma is negative and absent on positive-gamma days [RBS].

**Criticism / limits:** conditioning on net gamma needs options positioning data, which is **not derivable from OHLCV** [NOTE]. See A10 for mixed evidence on the gamma channel in the 0DTE era.

---

## A4. Five-minute opening-range breakout (QQQ) and "stocks in play"

### A4a. QQQ / TQQQ

- **Paper:** Zarattini, Aziz, "Can Day Trading Really Be Profitable? Evidence of Sustainable Long-term Profits from Opening Range Breakout (ORB) Day Trading Strategy vs. Benchmark in the US Stock Market", SSRN 4416622, April 2023. Working paper, **not peer-reviewed**.
  - https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4416622
  - https://www.cxoadvisory.com/technical-trading/day-trading-with-an-opening-range-breakout-strategy
  - https://www.quantinsti.com/articles/opening-range-breakout-strategy/
- **Source access:** paper not opened; abstract plus CXO, QuantInsti and replication write-ups.

**Rules as published:**

- Opening range = the first 5-minute candle, 09:30–09:35. [RBS]
- **Direction = colour of that candle:** close above open → long only; close below open → short only; open ≈ close (doji) → no trade. [RBS]
- **Entry:** at the open of the second 5-minute candle (09:35), i.e. a market entry, not a stop order at the range extreme. [RBS]
- **Stop:** low of the first candle for a long; high of the first candle for a short. [RBS for the long side; the short side is seen only in a fragment]
- **Profit target:** 10× the risk ("10R"); otherwise exit at the close. [RBS mentions a "10R target"; exact wording [FM]]
- **Sizing:** shares set so a stop-out loses 1% of current equity, capped at 4× leverage; $25,000 starting capital. [RBS]
- **Costs:** $0.0005/share commission; **no bid-ask spread, no slippage**. [RBS]
- A variant reported as best-performing uses a stop of **5% of the 14-day ATR** and **no profit target** (hold to the close), applied to TQQQ. [RBS] Which variant produced which headline number is [VAGUE].

**Sample and reported performance:** January 2016 – February 2023, 1,795 trades [RBS]. QQQ version about 675–676% total [RBS]; TQQQ version 1,484% versus 169% for QQQ buy-and-hold [RBA]; annualised alpha 33% net of commissions [RBA]; CAGR 33.2% versus 14.9% [RBS]. A replication quotes the paper's per-trade figures as about +0.13R average and a 24% win rate [3P quoting the paper].

**Criticism, replications:**

- No slippage, no spread, **no out-of-sample period**. [RBS]
- "Replicated on five indices: gross reproduced, net zero" — the first-candle colour carries a small directional edge over a random-direction benchmark in four of five indices, but on a CFD account the edge is the size of the spread [3P] (https://www.mql5.com/en/blogs/post/776235).
- QuantInsti: removing one single day turns the classic version into a loser [3P].
- A **pre-registered** test on Micro Nasdaq-100 futures (development 2020–Nov 2026, sealed test sample 2015–2019): development rule beat 99.8% of random-direction runs but its deflated Sharpe ratio was 0.83 against a pre-registered hurdle of 0.95; modelled stop-entry slippage was 0.16R per trade on minute data versus 0.04R on second data; the title states it **failed out of sample** [3P; test-sample numbers not seen] (https://www.quantconnect.com/forum/discussion/21814/).

**[NOTE]** A 24% win rate with a positive expectancy implies the reported edge comes from holding winners to the close (average winner well above 3R), not from the hit rate. Capping the same entries at 3R is a different strategy.

### A4b. "Stocks in play"

- **Paper:** Zarattini, Barbon, Aziz, "A Profitable Day Trading Strategy For The U.S. Equity Market", SSRN 4729284; SFI Research Paper 24-98, 2024. Working paper. https://ideas.repec.org/p/chf/rpseri/rp2498.html
- **Rules [RBS, via CXO and QuantConnect]:** 5-minute opening range; universe filter each day — opening price above $5, 14-day average volume at least 1,000,000 shares, 14-day ATR above $0.50, opening-range relative volume (first-5-minute volume ÷ its 14-day average) at least 100%; take the **top 20 by relative volume**; trade in the direction of the first candle with a stop-entry at the range extreme; stop loss 10% of the 14-day ATR; exit at the close. Exact stop mechanics not verified against the PDF.
- **Reported:** 2016–2023, more than 7,000 US stocks; total net return over 1,600%, Sharpe 2.81, annualised alpha 36%, versus 198% for the S&P 500. [RBA]
- **Criticism:** forum users report slippage at the open, especially on small caps with stop orders, cuts results substantially [3P]. A QuantConnect port on a smaller universe reports Sharpe 2.237 [3P].
- **[NOTE]** Needs a cross-section of single stocks and per-stock volume; it is **not applicable to a single index future**.

---

## A5. Pre-FOMC announcement drift

- **Paper:** Lucca, Moench, "The Pre-FOMC Announcement Drift", *Journal of Finance* 70(1), 2015, 329–371 (NY Fed Staff Report 512). **Peer-reviewed.** https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr512.html
- **Source access:** abstract, the authors' Liberty Street Economics posts, and the abstract of the follow-up; papers not opened.

**Rule as published:** hold the S&P 500 for the **24 hours before each scheduled FOMC announcement** (2 p.m. the day before to 2 p.m. on announcement day, with the statement then released around 2:15 p.m. ET) [RBA/RBS]. No stop. Returns reported not to reverse afterwards: prices "end the day at about their 2 p.m. level" [RBA, authors' blog].

**Sample and reported performance:** September 1994 – March 2011; average +49 basis points per scheduled announcement [RBA]. Before costs. About eight events a year.

**After publication:**

- Authors' own 2018 update: continued large excess returns **only for meetings with a Chair press conference**, about 40 bp measured from the open of the day before to about lunchtime of announcement day, accruing earlier (morning of the day before); no drift on non-press-conference days. [RBA] https://libertystreeteconomics.newyorkfed.org/2018/11/the-pre-fomc-announcement-drift-more-recent-evidence.html
- Kurov, Wolfe, Gilbert, "The disappearing pre-FOMC announcement drift", *Finance Research Letters* 40, 2021 (sample to December 2019): after 2015 the drift "essentially disappeared" for both meeting types; weakened in press-conference meetings since January 2016. [RBA] Sub-period basis-point figures were not obtained. https://ideas.repec.org/a/eee/finlet/v40y2021ics1544612320315956.html
- Dissent: Ben Dor and Rosa (2019) report no change after 2015 [RBS, as cited by Kurov et al.].
- Later working papers (a 0DTE-options study; an *Applied Economics* 2024 paper) describe the equity drift as diminished or gone in recent data. [RBS, abstracts only]

**Fit [NOTE]:** most of the published window is outside 09:30–16:00. Only the announcement-day morning (open to shortly before the statement, 14:00 ET since 2013 [FM]) falls inside a regular-session system, and no source seen gives the share of the drift earned in that slice [VAGUE].

---

## A6. Scheduled macro releases (CPI, payrolls, GDP, ISM, FOMC days)

All abstract/snippet level.

- **Savor, Wilson (2013, *JFQA* 48(2))**: average excess return 11.4 bp on days with scheduled inflation, employment or rate announcements versus 1.1 bp on other days, 1958–2009; over 60% of the annual equity premium earned on those days. [RBA] Daily close-to-close, not intraday. https://ideas.repec.org/a/cup/jfinqa/v48y2013i02p343-375_00.html
- **Critique — Ernst, Gilbert, Hrdlicka, "More than 100% of the equity premium"**: once day-of-month effects are controlled for, "there is nothing unusual about macroeconomic announcement days". [RBA, conference abstract] A later NBER paper using option-implied premia finds a much smaller announcement share and suggests ex-post good news inflated the realised numbers. [RBS]
- **Hu, Pan, Wang, Zhu, "Premium for heightened uncertainty", *JFE* 145(3), 2022**: pre-announcement returns measured from the prior 16:00 close to the release: about 10.1 bp for nonfarm payrolls, 9.6 bp for GDP, 9.14 bp for ISM, about 27 bp for FOMC, against 0.69 bp for the average non-announcement overnight. [RBA, working-paper version] Payrolls and GDP are released at 08:30 and ISM at 10:00, so nearly all of this accrues **before the 09:30 open**. https://www.nber.org/papers/w25817
- **Kurov, Sancetta, Strasser, Wolfe, "Price drift before U.S. macroeconomic news", *JFQA* 54(1), 2019**: for a subset of 30 announcements, prices drift in the direction of the surprise starting about 30 minutes before release, about 40% of the total adjustment; four announcements show it in E-mini S&P futures. [RBS, draft/appendix] **Which four was not confirmed**, and the direction is only known after the surprise, so it is not an ex-ante rule. [VAGUE]
- **Volatility:** FOMC, payrolls and CPI windows show higher scaled squared returns than PPI and ISM windows (Arif, Da, Lin, working paper) [RBS]; Andersen, Bollerslev, Diebold, Vega (2007) rank nonfarm payrolls among the most important releases for high-frequency S&P futures moves [RBS].
- **Interaction:** Gao et al. (A2) report intraday momentum is stronger on macro-news days. [RBA]

**Fit [NOTE]:** the evidence supports "release days are different regimes (higher volatility, somewhat higher average return, mostly earned outside the regular session)". No published, ex-ante, regular-session entry rule tied to CPI/NFP was found.

---

## A7. Overnight versus intraday returns; opening-gap effects

- **Bondarenko, Muravyev, "Market Return Around the Clock: A Puzzle", *JFQA* 58(3), 2023**: in E-mini S&P futures, the four hours around the European open account for the entire average market return; the remaining 20 hours average "a noisy zero". [RBA] https://ideas.repec.org/a/cup/jfinqa/v58y2023i3p939-967_1.html
- **Boyarchenko, Larsen, Whelan, "The Overnight Drift" (NY Fed Staff Report 917; *RFS*)**: largest positive returns between 02:00 and 03:00 ET; positive in 20 of 23 years since 1998; attributed to resolution of end-of-day order imbalances. [RBA] https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr917.pdf
- **Lou, Polk, Skouras, "A tug of war", *JFE* 2019** (cross-section of stocks): strategy profits are earned either entirely overnight or entirely intraday, often with opposite signs. [RBA]
- **Knuteson (arXiv 2010.01727, 2107.12516)**: documents persistently positive overnight and negative intraday index returns and calls the pattern suspicious. [RBA, title/abstract]
- **Opening-gap reversal — Grant, Wolf, Yu, "Intraday price reversals in the US stock index futures market: A 15-year study", *Journal of Banking & Finance* 29(5), 2005**: significant intraday reversals after large price changes at the open, November 1987 – September 2002, stronger after large **positive** opening moves; **significance "sharply reduced" after a bid-ask cost proxy**. [RBA] Thresholds for "large" and the holding window were not obtained. [VAGUE] https://ideas.repec.org/a/eee/jbfina/v29y2005i5p1311-1327.html
- **Fung, Mok, Lam (2000, same journal)**: reversal size increases with the size of the opening move; takes at least an hour to cover costs in S&P futures. [RBS]
- **Baltussen, Terstegge, Whelan, "The Derivative Payoff Bias"**: high overnight returns into third-Friday settlement that revert intraday. [RBS, snippet]

**Fit [NOTE]:** the reported unconditional drift during regular hours is roughly zero, so a regular-session-only system cannot lean on the equity premium; any edge has to come from conditional timing. Gap-fade evidence is old (ends 2002) and was already marginal after costs.

---

## A8. Turn-of-month and day-of-week

- **McConnell, Xu, "Equity Returns at the Turn of the Month", *Financial Analysts Journal* 64(2), 2008**: 1926–2005; returns concentrated in the four days from the last trading day of a month to the third of the next; outside that window investors earned no reward on average. [RBA] Daily data, before costs.
- **Maberly, Waggoner (Atlanta Fed WP 2000-11)**: turn-of-month effects in S&P 500 futures **disappear after 1990**. [RBA]
- **Carchano, Pardo (2011)**: of 188 calendar anomalies tested on index futures, December 1991 – April 2008, the turn-of-month "+1" rule in S&P 500 futures was the only one with persistent net profitability; the authors caution about data snooping. [RBS, via CXO]
- **Etula, Rinne, Suominen, Vaittinen, "Dash for Cash", *RFS* 33(1), 2020**: ties month-end patterns to institutional cash needs, with selling pressure before month-end. [RBA] Exact T-day windows differ between versions. [VAGUE]
- **Sullivan, Timmermann, White, "Dangers of data mining: the case of calendar effects in stock returns", *Journal of Econometrics* 105, 2001**: across a universe of about 9,500 calendar rules and 100 years of data, **no calendar effect remains significant after correcting for data snooping**. [RBA]
- No post-2010 out-of-sample test in index futures was found; no credible day-of-week evidence was found.

**Verdict [NOTE]:** mixed and daily-frequency. At most a candidate day-level filter with a weak prior; not an intraday entry.

---

## A9. VWAP trend-following (QQQ)

- **Paper:** Zarattini, Aziz, "Volume Weighted Average Price (VWAP) The Holy Grail for Day Trading Systems", SSRN, 2023. Working paper, not peer-reviewed. https://concretumgroup.com/volume-weighted-average-price-vwap-the-holy-grail-for-day-trading-systems/
- **Rules [RBS]:** long when price is above the session VWAP, short when below; flat at the close; QQQ and TQQQ. Evaluation on each 1-minute close and the entry time of the first trade are [FM]/[VAGUE].
- **Reported:** 2 January 2018 – 28 September 2023; $25,000 grows to $192,656 (671%) on QQQ net of commissions. [RBA]
- **Criticism:** a QuantConnect forum thread titled "Bear Bull Traders' paper on 'the Holy Grail' — not so fast" disputes it; public replications range from matching the paper (Sharpe about 2.1) to a backtest with 2,108% turnover, a 49% drawdown and a probabilistic Sharpe of 0% [3P, mixed, snippets]. Very high turnover means the result is dominated by the cost and fill assumptions. https://www.quantconnect.com/forum/discussion/16706/

---

## A10. End-of-day mechanisms: gamma hedging, leveraged ETFs, closing auction

- **Index-level end-of-day momentum:** see A3.
- **Barbon, Buraschi, "Gamma Fragility" (2020 working paper)**: links dealers' aggregate gamma imbalance to intraday momentum (negative gamma) and reversal (positive gamma). [RBA] https://abarbon.com/papers/gamma-fragility
- **Barbon, Beckmeyer, Buraschi, Moerke, SSRN 3925725**: end-of-day stock prices and rebalancing flows of leveraged ETFs and option hedgers. [RBA, title/abstract]
- **Adams, Fontaine, Ornthanalai (0DTE working paper)**: index volatility about 60 annualised bp lower on days with 0DTE trading; market-makers' net gamma predicts lower volatility over the next 10 minutes, stronger order-flow reversal and **lower momentum returns**; effect fades within an hour. [RBA] A 2026 Princeton thesis finds the hedging-feedback channel adds no meaningful forecasting power. [3P] Net: **mixed**.
- **Baltussen, Da, Soebhag, "End-of-Day Reversal" (2024/2025 working paper)**: in the **cross-section of individual stocks**, intraday losers rebound in the last 30 minutes; a long-short quintile strategy, January 1993 – December 2019, earns 0.035% per day gross (about 8.8% a year) before costs. [RBA/RBS] This is a stock-level effect, described by the authors as distinct from index-level momentum. A snippet suggesting overnight and midday returns negatively predict the last half-hour could not be attributed clearly to stocks or index futures. [VAGUE] https://www.cxoadvisory.com/?p=46335
- **Closing-auction (MOC) imbalance:** no source was found that offers a credible proxy built from one-minute OHLCV alone.

**Fit [NOTE]:** the conditioning variables in this literature (dealer gamma, leveraged-ETF flows, auction imbalances) need options or exchange-imbalance data. From OHLCV only the unconditional A3 rule is codeable.

---

## A11. Counter-evidence specific to micro Nasdaq futures

- **Mesfin, "Structural Limits of OHLCV-Based Intraday Momentum Signals in MNQ Futures: A Systematic Falsification Study", arXiv 2605.04004, 2026.** Single-author preprint, not peer-reviewed; abstract only. https://arxiv.org/abs/2605.04004
- Fourteen OHLCV signal families, 947 trading days of 5-minute MNQ data (2021–2025), expanding-window walk-forward. **Eleven fail because their maximum gross edge is 0.07–1.50 index points per trade, below a 2.0-point friction floor.** Two positive-control signals pass, which the author uses to show the method can detect edge. The author states this is not a proof that no edge exists and suggests real edge needs other data, regime detection or execution advantages. [RBA]

---

## Part A cross-cutting observations [NOTE]

1. The two best-documented regular-session effects (A1 noise-area momentum; A2/A3 last-half-hour momentum) are both **momentum with time exits**, and both show signs of weakening in recent, non-academic out-of-sample tests.
2. Every paper from the Zarattini/Aziz group is a working paper by authors affiliated with a trading-education business; independent replications reproduce the gross numbers but disagree about what survives realistic fills.
3. Fill modelling of stop orders on minute bars is the single most cited reason replications diverge.
4. A large share of the documented index return (overnight drift, pre-announcement drift) sits **outside** 09:30–16:00.

---

# PART B — Why retail and algorithmic trading bots fail: checklist

Each item: the failure, a source, and one line on how a backtesting system detects or prevents it. Sources are at abstract/summary level unless noted. Figures follow the same tags as Part A.

1. **Backtest overfitting from undeclared trials.**
   Source: Bailey, Borwein, López de Prado, Zhu, "Pseudo-Mathematics and Financial Charlatanism", *Notices of the AMS*, 2014; "The Probability of Backtest Overfitting", *Journal of Computational Finance*, 2017 (SSRN 2326253).
   Detect/prevent: log every configuration ever run; report the trial count next to every result; compute probability of backtest overfitting and a minimum backtest length for that count.

2. **Selection bias inflating the Sharpe ratio.**
   Source: Bailey, López de Prado, "The Deflated Sharpe Ratio", SSRN 2460551 — the best of N trials has a higher expected Sharpe than a random trial, so the bar must rise with N, skew and kurtosis.
   Detect/prevent: report the deflated Sharpe ratio against a pre-registered hurdle, not the raw Sharpe.

3. **Multiple testing with too low a significance bar.**
   Source: Harvey, Liu, Zhu, "…and the Cross-Section of Expected Returns", *RFS* 29(1), 2016 — a new factor should clear a t-statistic above 3.0, not 2.0 [RBA].
   Detect/prevent: pre-register hypotheses; apply a family-wise or false-discovery correction across everything tested.

4. **Backtest performance does not predict live performance.**
   Source: Wiecki, Campbell, Lent, Stauth, "All that Glitters Is Not Gold" (Quantopian, 888 algorithms) — backtest Sharpe explained about 1–2% of out-of-sample variation, and more backtesting meant a bigger gap [RBS]. Suhonen, Lennkh, Perez, *Journal of Portfolio Management*, 2017 — median 73% Sharpe haircut from backtest to live across 215 bank strategies, worse for complex ones [RBS].
   Detect/prevent: keep a sealed holdout opened once; assume a large haircut by default; count how many times each strategy was re-run.

5. **Alpha decay after publication, and regime change.**
   Source: McLean, Pontiff, "Does Academic Research Destroy Stock Return Predictability?", *Journal of Finance* 71(1), 2016 — predictor returns about 26% lower out of sample and 58% lower post-publication [FM for these two figures; a 32% lower bound on the publication effect was seen, RBS]. Worked example: A1 above (Sharpe 1.33 in sample, 0.39 afterwards [3P]).
   Detect/prevent: split results by era and by before/after publication date; define retirement criteria in advance; monitor rolling performance against the backtest distribution.

6. **Look-ahead bias.**
   Source: Luo et al., "Seven Sins of Quantitative Investing", Deutsche Bank Quant Handbook Part II, 2014 [RBS].
   Detect/prevent: signals may use only fully closed bars; act on the next bar; run a truncation test (results up to time T must not change when data after T is removed).

7. **Survivorship and selection bias in data and instruments.**
   Source: same "Seven Sins" paper [RBS].
   Detect/prevent: fix the instrument list and date range before testing; document contract-roll and back-adjustment rules; never pick the market because the strategy worked on it [NOTE for the futures-roll point].

8. **Unrealistic fills.**
   Source: pre-registered MNQ opening-range study — stop-entry slippage 0.16R per trade modelled on minute bars versus 0.04R on second data [3P]; Nasdaq-futures noise-band study — one point of stop slippage removes 22% of the edge [3P].
   Detect/prevent: fill stops at the worse of trigger and next available price plus slippage; require trade-through for limit fills; when a bar touches both stop and target assume the stop came first; re-run with doubled slippage.

9. **Costs larger than the gross edge.**
   Source: Bajgrowicz, Scaillet, "Technical trading revisited", *JFE* 106(3), 2012 — performance fully offset by low transaction costs even in sample [RBA]; MNQ falsification study — 11 of 14 signal families below the friction floor [RBA]; ORB replication "gross reproduced, net zero" [3P].
   Detect/prevent: report average gross edge per trade next to the round-trip cost; require a stated multiple of cost before any further work.

10. **Curve-fitted indicator rules (data snooping).**
    Source: Sullivan, Timmermann, White, "Data-Snooping, Technical Trading Rule Performance, and the Bootstrap", *Journal of Finance* 54(5), 1999 (White's Reality Check); Bajgrowicz, Scaillet 2012 — an investor could never have selected the future best rules ex ante [RBA].
    Detect/prevent: test the best rule against the whole universe it was drawn from; require flat performance across neighbouring parameter values; compare with random-entry and random-direction baselines.

11. **Data-snooped machine learning and "self-learning" loops.**
    Source: Arnott, Harvey, Markowitz, "A Backtesting Protocol in the Era of Machine Learning", *Journal of Financial Data Science* 1(1), 2019 — start from an ex-ante economic hypothesis, count everything tried [RBS]; López de Prado, "The 10 Reasons Most Machine Learning Funds Fail", 2018.
    Detect/prevent: purged and embargoed walk-forward validation; one final test only; treat every automatic re-tune or reward/penalty adjustment as an additional trial in the count [NOTE for the last clause].

12. **Martingale, grid and averaging-down sizing.**
    Source: gambler's-ruin result (finite capital against a fair or unfavourable game is eventually ruined); one practitioner simulation puts ruin odds at 95% within 1,000 trades [3P, single model, assumptions not seen]; Belgium's FSMA warnings on companies selling "expert advisor" trading software. No regulator statement naming martingale specifically was found.
    Detect/prevent: forbid position size increasing after a loss; flag any equity curve with a very high win rate and rare very large losses; report maximum adverse excursion and maximum open exposure.

13. **Over-leverage and risk of ruin.**
    Source: Heimer, Simsek, "Should retail investors' leverage be limited?", *JFE* 132(3), 2019 — the 2010 US forex leverage cap cut high-leverage traders' losses by 40% [RBA]; MacLean, Thorp, Ziemba, "Good and bad properties of the Kelly criterion", *Quantitative Finance* 10(7), 2010 — over-betting leads to disaster, fractional sizing smooths the path [RBA].
    Detect/prevent: fixed small fractional risk per trade; Monte Carlo the trade sequence for probability of hitting a ruin threshold; hard daily and total loss limits.

14. **Chasing win rate while accepting negative skew.**
    Source: DailyFX/IG "Traits of Successful Traders" (over 100,000 live accounts) — traders were right more than half the time but lost more on losers than they made on winners; EURUSD example average loss 127 pips versus average gain 65 [RBS]; Odean, "Are Investors Reluctant to Realize Their Losses?", *Journal of Finance* 53(5), 1998 — investors realise gains more readily than losses, and it costs them [RBA].
    Detect/prevent: report expectancy, payoff ratio, skew and worst-trade size alongside win rate; state the break-even win rate for the planned reward-to-risk (25% at 3:1 before costs) and test whether the measured rate is statistically above it.

15. **Ignoring base rates, and marketing claims.**
    Source: Chague, De-Losso, Giovannetti, "Day Trading for a Living?" (Brazil, 2013–2015 entrants) — 97% of those who persisted more than 300 days lost money, 1.1% earned more than the minimum wage [RBA]; Barber, Lee, Liu, Odean, *Journal of Financial Markets* 18, 2014 (Taiwan, 1992–2006) — most day traders lose; the "under 1% reliably profitable" figure is [FM]; SEBI (India) — about 93% of individual equity-derivatives traders lost money FY22–FY24 [RBS, news coverage]; ESMA — 74–89% of retail CFD accounts lose money [RBA]; CFTC customer advisory, 25 January 2024, "AI Won't Turn Trading Bots into Money Machines".
    Detect/prevent: treat "no edge" as the default hypothesis and require evidence beyond random-entry baselines; discount any claim that is not a full, costed, out-of-sample record.

---

# Sources that could not be opened

Direct page access was blocked for every host tried, so nothing here was read in full. To verify the exact rules before coding, the primary documents are:

- A1: SSRN 4824172 (also hosted at alexandria.unisg.ch) — band formula, stop timing, cost values.
- A1 out-of-sample: SSRN 7290621 and its GitHub repo.
- A2: JFE 2018 article or the working paper (www3.nd.edu) — R², cost treatment, exact intervals.
- A3: JFE 2021 article — exact signal window, S&P-only results, costs.
- A4: SSRN 4416622 and SSRN 4729284 — stop/target definitions, which variant gives which number.
- A5: NY Fed Staff Report 512; Kurov–Wolfe–Gilbert (www.skidmore.edu) — sub-period magnitudes, intraday split.
- A6: JFQA 2019 (Kurov et al.) — which announcements drift in E-mini S&P.
- A11: arXiv 2605.04004 — full signal list and the two passing controls.
