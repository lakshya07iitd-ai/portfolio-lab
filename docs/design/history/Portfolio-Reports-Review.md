# Review of the Portfolio Research Design and Repository Audit

20 December 2026 · second-opinion review of `Portfolio-Research-Design.md` and `Portfolio-Repository-Audit.md`

## Verdict in one paragraph

Both reports are careful about data and time: the two clocks, filing vintages, survivorship and licensing. I rechecked the arithmetic and all of it holds: the 37 bp / 61 bp hurdle, the X budget, the cost examples, the feasibility examples, the sentiment aggregation and the 1.5% error bound. The weak points are elsewhere. **(1)** The base optimizer, as specified, takes the wrong side of the low-risk effect the report cites as motivation. **(2)** The primary statistical test cannot reach a conclusion in any time a student has. **(3)** The market choice is driven by a secondary module (filings), not by what the main question needs. Since this is your own INR money, India should be the base case. There, cash yield, transaction charges and short-term capital-gains tax change the conclusions (Section 3). **(4)** About half the design (social sentiment, hedging menu, India fee detail, LLM text pipeline) costs hours and is unlikely to change the answer. The fixes are below, most important first.

---

## 1 · The base optimizer tilts toward *high*-beta stocks

**The problem.** Section F minimizes total variance subject to portfolio beta in 0.68–0.72, an equity floor of 60% and free cash. Under a one-factor model, variance = β²σ²ₘ + Σ wᵢ²σ²ᵢ (idiosyncratic). With β pinned by the constraint, the optimizer can only reduce the idiosyncratic part. The solution is approximately

  **wᵢ ∝ βᵢ / σ²ᵢ,idio**

That is, it prefers **high-beta** stocks with low idiosyncratic risk, because they deliver the required beta with less capital, and it parks the rest in cash. This is a levered-looking index tracker: the opposite of the low-beta / betting-against-beta portfolios in Section 2 that motivated the project.

**Check I ran** (`optimizer_check.py`, synthetic 40 stocks, 8 sectors, your exact constraints):

| Result | Value |
|---|---|
| Equity / cash | 62% / 38%, sitting on the 60% equity floor |
| Portfolio beta | 0.680, sitting on the band's lower edge |
| Average beta of held stocks | **1.105** vs universe mean 1.037 |
| Correlation of weights with βᵢ/σ²ᵢ | **0.96** |
| Volatility | 13.96% vs 14.00% for 70/30 SPY/cash |

*Correction (Astra):* the fair control is market/cash at the **same 0.680 beta**: 13.60% vol, not 14.00%. The stock book is about 0.36 pp riskier, which strengthens the objection. So the "constrained minimum variance" book is a noisier copy of 70/30 SPY/cash. Section 8 already proves it can't beat that control on variance. It has no other source of return either. Testing it is close to a guaranteed loss.

**Fix: decide which economic bet you're making, and build the book to express it.**

- **Bet A, the low-risk anomaly (recommended main hypothesis).** Hold about 100% equities and reach β ≈ 0.70 by *choosing low-beta stocks*, not by holding cash. For example, set the equity floor at 95% and minimize variance, or use inverse-volatility weights within sector caps. This is the long-only version of Frazzini–Pedersen / Blitz–van Vliet. The question becomes: *is a fully invested low-beta stock book better than 70/30 SPY/cash?* That has 50+ years of literature behind it and a clear answer to look for.
- **Bet B, pure risk control.** If you only want 0.70 market exposure, 70/30 SPY/cash *is* the answer, and the stock book is unnecessary.
- Promote **USMV (and SPLV)** from "optional" to **primary controls**. They are the off-the-shelf version of Bet A. If your book can't beat USMV net of costs, the result is "buy USMV", and that is still a useful finding.

*Correction (Astra): the next paragraph's arithmetic is invalid.* Scaling a full-period return/volatility ratio uses future volatility and ignores compounding and the bill-rate path. Keep it only as an intuition; Astra's rolling-control results replace it. A quick reality check from numbers already in the report: S&P 500 Low Volatility ran at 11.63% vol in its live period. At that same vol, an SPY+cash mix would have returned about 0.94 × 11.63 ≈ **10.9%** (more with positive cash yield), against 10.45% for low-vol. So since launch, the low-vol index trailed a vol-matched passive mix by roughly 0.5 pp/yr. Your hypothesis needs to beat a record that the best-known product hasn't beaten live.

## 2 · The primary test can't pass: answer the economic question with long, free history first

**The problem.** Section H's main test is a positive lower bound on paired net Sharpe improvement over 70/30, run on forward paper data. The standard error of a Sharpe-ratio *difference* between two highly correlated strategies is (Jobson–Korkie/Memmel):

  SE ≈ √{[2 − 2ρ + ½(SR₁² + SR₂² − 2SR₁SR₂ρ²)] / T}

With SR ≈ 0.30 and 0.276 (the report's own example), the years needed to detect the 0.024 gap at 2 SE are:

| Correlation with 70/30 | SE after 1 year | Years needed |
|---:|---:|---:|
| 0.95 | 0.33 | ~750 |
| 0.99 | 0.15 | ~150 |

A 12-month forward run will certainly end "inconclusive". The design half-admits this, but the schedule and success criteria still treat it as the main test.

**Fix: split the work into two questions, each answered by the evidence that can answer it.**

1. **Does the economic idea work?** Answer it in week 1 for $0, with no survivorship bias, from long published portfolio data:
   - Ken French Data Library: *Portfolios Formed on Beta*, *on Variance*, *on Residual Variance*, plus RMW (profitability) and the market/RF series. These are monthly from 1963, value- and equal-weighted, and include delisted firms. `pandas-datareader` reads them directly.
   - AQR data sets: *Betting Against Beta* and *Quality Minus Junk* factors (free download).
   - Test: low-beta quintile (value-weighted) vs a beta-matched market+RF mix, by decade, including post-2011. Add a 10–25 bp cost haircut. This one notebook replaces most of Sections 7–8's hypotheticals with real 60-year evidence.
2. **Can I implement it correctly?** This is what the forward stock-level system is for: a correct ledger, correct clocks, tracking error vs the long-history version, realized costs and beta stability. Judge the forward run on **implementation fidelity**: tracking error to the target portfolio, beta inside the band, cost vs estimate, zero ledger residuals. Don't judge it on Sharpe.

Keep the Sharpe/bootstrap machinery, but label it *descriptive*, and pre-commit to "inconclusive" being the expected outcome.

## 3 · Decision: this is your own INR money, so India becomes the base case

The report picks the US because EDGAR makes filing vintages reconstructable. But the base book (Section F) uses **no filings at all**; filings feed only the quality challenger. For an Indian resident investing their own money, the objective is INR wealth after Indian costs and Indian tax. So the whole design moves to India, and the US work becomes optional.

### What changes in the design

| Item | US design (report) | INR replacement |
|---|---|---|
| Benchmark | SPY | **Nifty 50 TRI** (or Nifty 500 TRI for breadth), via a low-cost index fund/ETF as the investable control |
| Cash proxy | 3-month T-bill (FRED) | **91-day T-bill yield** (RBI) for research; a **liquid / overnight fund** as the investable cash leg |
| Low-vol control (replaces USMV) | USMV, SPLV | **Nifty 100 Low Volatility 30** index and an index fund/ETF that tracks it. Check the fund's tracking error and expense ratio. |
| Long history | French library | **IIM Ahmedabad's India Fama–French–Momentum data library** (free, from the 1990s). Check whether it has beta- or volatility-sorted portfolios; if not, build quintiles from Prowess. Also use NSE's published history for the low-vol and Nifty TRI indices. |
| Prices, universe, delistings | Alpaca / CRSP | **CMIE Prowess via IITD**. In session one, confirm daily adjusted prices, delisted companies and corporate actions. |
| Calendar | NYSE | NSE. `exchange_calendars` has XBOM but no XNSE; `pandas_market_calendars` has an NSE calendar. Verify either against NSE holiday circulars, including Muhurat and special sessions. |
| Filings (later) | EDGAR | NSE/BSE results filings with exchange timestamps. Harder; deferred. |

### Two India-specific facts that change the conclusions

**1. Cash pays much more in India, so 70/30 is a stronger competitor.** T-bills have mostly yielded about 6–7%, against near zero for much of the US live period. Holding cash costs far less return, which raises the hurdle for any stock book. Rerun Section 8's hurdle table in INR with the actual T-bill series.

**2. Tax and fixed charges dominate the costs. The report's 10 bp assumption is far too low for you.**

- **Transaction costs per round trip on delivery equity:** STT 0.1% on buy and on sell, stamp duty 0.015% on buys, exchange and SEBI fees, GST on brokerage and exchange fees, and a **DP charge of about ₹15+ per stock per sell day**. On a ₹5,000 sale, the DP charge alone is about 0.3%. A realistic round trip for small trades is **25–50 bp**, before any spread.
- **Tax:** listed equity held ≤ 12 months is taxed as STCG, ≥ 12 months as LTCG with an annual exemption. The rates since the July 2024 budget are 20% and 12.5% above ₹1.25 lakh; confirm them for the current financial year. **Monthly rebalancing turns gains into short-term gains.** A 10%-of-NAV monthly turnover that sells winners can cost more in STCG than every other friction combined.
- **Index funds rebalance internally without triggering tax for you**, and that changes the comparison. A DIY stock book must beat the index fund **after your tax**, while the fund's rebalancing is tax-free to you until you sell.

**Design consequences:**

1. **Rebalance quarterly or semi-annually, not monthly.** Use new contributions to rebalance first; that sells nothing.
2. **Make the optimizer tax-lot aware.** Penalize selling lots held under 12 months, and prefer selling lots with losses or held long.
3. **Make the primary metric post-tax INR wealth**, with STCG/LTCG computed lot by lot in the ledger. Section G already keeps tax lots; switch the headline from pre-tax to post-tax.
4. **Watch share-price granularity.** Several Indian large caps trade above ₹10,000 per share, a few far above. With a ₹1–5 lakh book, the 6% issuer cap makes those names impossible to buy. Report the infeasible-name rate by account size, as the report suggests.

### US exposure, if you want it at all

Keep it as a separate, small diversification decision, not part of this experiment. If you hold US assets, the relevant return is (1 + USD return) × (1 + change in INR/USD) − 1. Add LRS remittance rules and TCS, FX spread, US dividend withholding, and Indian taxation of foreign assets, including Schedule FA disclosure. Check current rules before acting. For a student-size portfolio, these frictions usually favour an Indian-listed fund with international exposure over direct US stocks.

**Rule that stays: don't mix markets in the first portfolio.**

## 4 · Cut scope hard; the report's own "cut first" list should be the starting plan

| Module | Recommendation | Reason |
|---|---|---|
| X / Reddit sentiment (Section D, most of Section 7) | **Remove from the project**, not just defer | $5 buys 0.83 reads per issuer-day. Reddit research data is six months delayed. The cited literature (Tetlock, Lachanski–Pav, WSB study) points to small or decaying effects. It is the largest design section with the lowest prior. |
| News sentiment, five-grade rubric, ordinal calibration | Replace with an **event log**: earnings dates, 8-K items (2.02, 4.02, 5.02), guidance changes, all from EDGAR for free | Deterministic and timestamped. Earnings drift (PEAD) has far more evidence than headline sentiment. |
| Five-part health score | First test **one** published measure: gross profits / assets (Novy-Marx 2013), or RMW/QMJ on the factor data in step 2 | Five equal-weighted percentiles add researcher degrees of freedom. If a single published metric shows nothing in 60 years of factor data, a composite on 40 stocks won't either. |
| Hedge menu (shorts, futures, puts) and Indian SLB detail | Collapse to one paragraph: "cash only; derivatives out of scope" | The report already concludes that at $10k the micro future's correct size is zero contracts. |
| LLM text pipeline (Section C text/calls) | Keep only after the ledger and the long-history test exist; use XBRL for every number | Correct as specified, but it is a separate project's worth of hours. |

The 120-hour schedule is optimistic even before these cuts. Weeks 6–8 (ten-company vintage audit + five-year cards + quality challenger in 30 hours) alone would likely take 60+.

## 5 · Smaller design fixes

1. **Beta band vs turnover cap.** A ±0.02 band on a 252-day beta, plus a 10% monthly turnover cap, will often be infeasible as betas drift. The simulation sits on the band edge. Use a wider band (0.60–0.80, matching the evaluation band) or a penalty term λ(β − 0.70)² instead of a hard constraint.
2. **Shrinkage target.** scikit-learn's Ledoit–Wolf shrinks toward a scaled identity, which ignores the market factor that dominates equity covariance. Add a single-index (market-model) target, as in Ledoit–Wolf 2003 "Improved estimation…" (PyPortfolioOpt has `CovarianceShrinkage.ledoit_wolf(shrinkage_target="single_factor")`). Compare it as one diagnostic.
3. **Beta estimation.** Since beta is the central constraint, use Vasicek/Blume shrinkage toward 1, or Welch's slope-winsorized beta (already cited). Raw 252-day OLS betas are noisy, and the optimizer will exploit their errors (the error-maximization problem in a new place).
4. **Operational reliability of the forward record.** That record is the only clean evidence, and a sleeping laptop breaks it. If the data terms allow, run the nightly freeze on a scheduled cloud job (for example a GitHub Actions cron in a private repo) and keep the Mac for analysis.
5. **Preregistration that is actually timestamped.** Commit the frozen config and hypotheses, then push them or register on OSF. A public commit hash or OSF timestamp is cheap proof that rules came before results.
6. **Evaluate monthly, not daily, for the headline.** The decisions are monthly. Daily Sharpe inflates apparent precision through autocorrelation, and the bootstrap only partly fixes that.

## 6 · Repository audit: improvements

**Decision column isn't discriminating.** 11 of 23 repos are "Study". Replace with what actually matters: *Will I import it?* (Yes/No), *pinned version*, *license compatible with my use*, *test I'll write against it*. Only about 6 packages end up imported. Audit those deeply and drop the rest to a one-line "ideas" list.

**Missing tools that map directly onto the design's needs:**

| Need in the design | Package |
|---|---|
| Paired moving-block / stationary bootstrap (Section H) | `arch` (bashtage), `arch.bootstrap` |
| HAC (Newey–West) factor regressions | `statsmodels` |
| French library / FRED download | `pandas-datareader` |
| Exchange calendars (alternative to pandas_market_calendars). *Correction:* the registry has XBOM/BSE but no XNSE entry; verify NSE sessions against official notices | `exchange_calendars` |
| Signal / factor evaluation, IC and turnover | `alphalens-reloaded` (stefan-jansen) |
| Tearsheet metrics as an independent check on your own | `quantstats` or `empyrical-reloaded` |
| Inline-XBRL validation, to adjudicate EdgarTools output | `Arelle` |
| Low-beta shrinkage covariance | `PyPortfolioOpt` single-factor target (already listed) |

**Facts I could not re-verify.** GitHub API access is blocked from my session, so I could not refresh the table. *Update: Astra rechecked all three through GitHub's API. The identities are genuine, so my suspicion is withdrawn.* Before relying on the audit, check these by hand because they look surprising:

- OpenBB listed under `openbq-org` (a rename/transfer). Confirm on the official OpenBB site that this is the real home and not a look-alike fork before you `pip install`.
- TradingAgents described as a TypeScript CLI with ~127k stars (it was a Python project).
- The PyPortfolioOpt org move from `robertmartin8` to `PyPortfolio`.

Pin every dependency in a lockfile and install from PyPI names you've verified. Typosquats are a real risk in this ecosystem.

## 7 · Revised plan (≈120 hours)

| Weeks | Hours | Milestone | Done when |
|---|---:|---|---|
| 1 | 10 | **Prowess access audit** (delisted names, corporate actions, adjusted prices) + **long-history test**: Nifty 100 Low Vol 30 vs a Nifty 50 TRI + T-bill mix matched on volatility and on beta, net of Indian costs; IIMA factor data for momentum/size context. The US French-library run is optional, as a cross-check. | One notebook: does low-vol beat a risk-matched Nifty+T-bill mix after costs, by sub-period (2008, 2020, 2022–24)? |
| 2–3 | 20 | INR ledger with tax lots, STT, stamp duty, DP and GST; controls: Nifty 50 index fund, 70/30 Nifty/liquid fund, low-vol index fund | Wealth conservation, split, bonus, dividend and delisting tests pass; post-tax wealth computed lot by lot |
| 4–5 | 20 | Shrunk betas, single-factor covariance, Bet A optimizer with a tax-lot penalty and quarterly rebalance; freeze and timestamp the policy | Tests show the intended low-beta tilt; forward run starts on a scheduled job |
| 6–8 | 30 | **One** quality metric (profitability) tested on Prowess history; results-date event log from exchange filings | Quality result recorded; event dates reconciled to exchange timestamps for 10 issuers |
| 9–10 | 20 | Implementation-fidelity report: tracking error to target, beta, cost and tax vs estimate | Quarterly private report card generated automatically |
| 11–12 | 20 | Write-up and **personal decision**: index fund, low-vol fund, or DIY book | Decision rule written down *before* seeing the final numbers |
| Later | — | LLM filing diffs, news alerts, US diversification sleeve | Only if weeks 1 and 6–8 show something worth extending |

**The key change in one line:** use long free history to answer *whether* the idea works, and use your own system to show you can *implement* it faithfully. Don't ask 12 months of paper trading to prove either one.

**For your actual money, in the meantime.** The evidence-backed default while the project runs is a low-cost broad index fund, plus a debt/liquid allocation sized to your risk tolerance and time horizon. The project's real question is whether a low-volatility tilt or a DIY stock book beats that default **after Indian costs and tax**. A "no" is a perfectly good and useful answer. This is general information, not personalised advice. If the amounts matter, a SEBI-registered investment adviser can check the tax and allocation details for your situation.
