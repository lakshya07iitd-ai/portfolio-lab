# Lakshya's Portfolio Risk Lab: the full pipeline

**Consolidated from the Astra ↔ Opus design reviews · 20 December 2026 · design only, no code, no hours**

## The question, as it now stands

> For an Indian resident investing their own INR, does a **fully invested low-risk stock sleeve** (selected on volatility or beta), optionally scaled with cash, beat the **cheapest investable fund alternatives** after realistic costs and **the investor's own tax**? Is the edge, if any, from low risk itself, from the lookback, or from familiar exposures (profitability, conservative investment, sector) that a fund already sells?

**What counts as success:**
- **Historical:** the falsification battery in Stage 11 doesn't kill it.
- **Forward:** the system implements its own rules faithfully, measured as tracking error to target, exposure error, costs and tax against estimates, and zero ledger residuals.
- **"Buy the index fund" is a valid, useful outcome.**

## Pipeline at a glance

```
 ┌───────────────────────────────────────────────────────────────────────────────┐
 │ 0 GOVERNANCE   question · preregistration · trial log · rights register        │
 └───────────────────────────────────────────────────────────────────────────────┘
        │ every stage writes to a run manifest (inputs, versions, hashes)
        ▼
 1 SOURCES ─► 2 SECURITY MASTER & PIT UNIVERSE ─► 3 ACTIONS, PRICES, RETURNS
        │                                                │
        ▼                                                ▼
 4 CLOCK & CALENDAR (eligibility, freeze, T+1) ─► 5 CHARACTERISTICS (β, σ, sector, quality)
                                                         │
                                                         ▼
                     6 CONSTRUCTION: selection sleeves ─► cash scaling ─► (optional optimizer)
                                                         │
                     7 CONTROLS (funds, 70/30, rolling-β, vol-matched, placebos)
                                                         │
                                                         ▼
                     8 EXECUTION SIMULATOR (frozen orders, next open, bands, whole shares)
                                                         │
                                                         ▼
                     9 LEDGER & TAX LOTS (post-tax INR wealth)
                                                         │
                     ┌───────────────────────────────────┴────────────────────┐
                     ▼                                                        ▼
       10 HISTORICAL FALSIFICATION BATTERY                    11 FORWARD IMPLEMENTATION FIDELITY
                     │                                                        │
                     └────────────► 12 EVENT / RELIABILITY FLAGS ◄────────────┘
                                                         │
                                     13 OPERATIONS & MONITORING
                                                         │
                                     14 REPORT & PERSONAL DECISION RULE
```

---

## Stage 0 · Governance (before touching data)

- **Question registry.** One primary hypothesis (above) and a short, finite list of secondary hypotheses. Each has its falsification criterion written in advance (see Stage 10).
- **Preregistration.** A frozen config holding the universe rule, lookbacks, rebalance frequency, sector budgets, cost model, tax parameters, controls and metrics. It is committed and timestamped (pushed git commit or OSF) *before* the first result. Periods already explored (French US data 1963–2026, anything Astra or Opus has looked at) are labelled **development**, never holdout.
- **Trial log.** Every configuration run, including failures, so multiple testing can be counted honestly (Holm / Deflated Sharpe).
- **Rights register.** Per source, what is allowed: download, retain, process, display, redistribute. Covers the CMIE Prowess campus licence, NSE data and website terms, AMFI, RBI and IIMA. NSE terms forbid automated website scraping. No source enters the pipeline without an entry.
- **Personal decision rule.** Written now: "If no DIY sleeve beats the best fund control after costs and tax in Stage 10, I hold the fund."

## Stage 1 · Sources

| Need | Primary (India) | Purpose | Notes |
|---|---|---|---|
| Daily prices (adjusted + unadjusted), volumes, corporate actions, **delisted companies**, identifiers (ISIN), industry history | **CMIE Prowess (IITD)** | Universe, returns, characteristics | Gate: the access audit (Stage 2) |
| Benchmarks | NSE index history: Nifty 50 **TRI**, Nifty 100/200 TRI, Nifty100 Low Volatility 30, Nifty200 Quality 30, Nifty Alpha Low-Vol 30 | Controls | Pre-launch history is **backfilled**; label it |
| Investable fund controls | AMFI daily NAVs of index funds/ETFs on those indices | Real-world controls with real expense ratios and tracking error | Use direct-plan NAVs |
| Cash | RBI 91-day T-bill yields; liquid-fund NAV | Cash leg (research / investable) | The liquid fund is taxed at slab |
| Factors | IIM Ahmedabad India factor library (market, SMB, HML, WML, ...) | Attribution | Check for profitability/investment factors; if absent, build from Prowess |
| Index membership history | NSE index reconstitution circulars / Prowess | Point-in-time universe option | |
| Corporate events | NSE/BSE announcements under SEBI LODR (results dates, auditor resignations, shareholding pattern incl. **promoter pledges**) | Reliability flags only (Stage 12) | Licensed or manual only; no scraping |
| Fees and tax | Broker tariff, exchange/SEBI circulars, Income Tax Act sections in force | Cost and tax model | **Version every rate by date** |
| US evidence (already done) | French library: beta, VAR, RESVAR portfolios, FF5 | Prior evidence, not product | Development data only |

## Stage 2 · Security master and point-in-time universe

1. **Prowess access audit (gate).** Test ten issuers covering a delisting, a merger, a demerger, a bonus issue, a rights issue, a name/symbol change, a dual NSE/BSE listing and a stock that moved into or out of surveillance (ASM/GSM). For each, verify: final proceeds on delisting, raw and adjusted prices, historical industry codes, ISIN continuity, and permission to process and store. **Outcome A:** historical study possible. **Outcome B:** forward only, with historical evidence from the published indices.
2. **Master tables.** Issuer ID ↔ security ID (ISIN) ↔ listing (NSE primary, BSE fallback), share class, symbol history, industry classification with effective dates.
3. **Universe rule (frozen in Stage 0).** At each formation date, the eligible equities must be:
   - main-board, not SME platform;
   - in EQ series only, not trade-for-trade/BE;
   - not suspended;
   - above a price floor (unadjusted, as of that date);
   - with 252 valid daily returns;
   - with trailing 60-day median traded value above a threshold.

   **Rank by liquidity and take the top N = 100–200**, or use historical Nifty 100/200 membership. Keep the full ranking. Financials stay in, with their own sector budget; the "nonfinancial only" restriction was a US filings artefact. Revisit if quality metrics are added.
4. **Surveillance flags.** Record ASM/GSM membership and F&O ban status on each date as eligibility inputs.

## Stage 3 · Corporate actions, prices, returns

- Keep **raw** OHLCV (for execution, price floors and price-band checks) separate from **total-return** series (for risk and performance).
- Apply each action exactly once: splits, bonuses, rights (with a theoretical ex-rights adjustment, and a policy on whether the simulated investor subscribes), dividends (receivable on ex-date, cash on pay date), demergers (new security received at a recorded cost-basis split) and mergers (swap ratio).
- Delistings: use the final proceeds. If they are unknown, quarantine the period and run zero-recovery and last-price sensitivities. Never drop the name silently.
- Invariant tests: a split or bonus creates zero wealth; a dividend plus its ex-date drop creates zero wealth before tax; a missing session is *unknown*, not a zero return.

## Stage 4 · Clock and calendar

- NSE trading calendar, verified against NSE holiday circulars; special sessions (Muhurat, budget-day Saturdays) are handled explicitly.
- **Decision freeze:** after the close on formation day, once that day's data is validated. **Earliest fill:** the next session's open. Nothing observed after the freeze can affect that decision.
- **Settlement:** T+1 for the period it applies (phased in during 2022–23); earlier history uses the cycle then in force. Purchases can use only cash that is already settled.
- **Eligibility time** of any datum = max(publication, vendor availability, local receipt, validation). Historical reconstructions are labelled *reconstructed*, with a lag added.

## Stage 5 · Characteristics

All computed from data up to the freeze, on **identical windows** for both risk measures:

| Characteristic | Definition | Windows |
|---|---|---|
| Market beta | OLS of daily excess return on Nifty 50 TRI excess return; shrunk toward 1 (Vasicek/Blume); Welch-style slope winsorization as a robustness check | 60 and 252 daily obs |
| Total volatility | Std of daily total returns | 60 and 252 daily obs |
| Sector | Point-in-time industry → fixed sector map | Formation date |
| Profitability (secondary) | Operating profit or gross profit / assets from statements **available at the freeze** (Prowess with announcement dates) | Latest eligible annual/TTM |
| Liquidity | 60-day median traded value | Formation date |

Guard: on the **Ind AS transition** (phased from FY2016–17) and the move to quarterly consolidated reporting, profitability series break. Flag them and don't compare across the break without adjustment.

## Stage 6 · Portfolio construction (selection separated from cash)

**6a · Selection sleeves: fully invested, no optimizer.**
- Within each sector, rank by the characteristic and take the lowest-risk third or quintile. The **sector budget equals the universe's sector weights**, so sector bets are neutral by design. Equal weight within sector.
- Minimum about 17 names, so a 6% issuer cap can be met.
- Four primary sleeves: {beta, vol} × {60d, 252d}, plus one **unscreened sector-matched** sleeve, which holds the same counts chosen without the characteristic.
- Rebalance **quarterly**. Monthly is a sensitivity run only, because of STCG and DP charges. Use a no-trade band, for example skip a trade if the weight change is under 1% of NAV.
- **Tax-aware sell ordering:** sell lots at a loss first, then long-term lots, and avoid lots under 12 months old where the target allows. This is a *rule*, identical across sleeves.

**6b · Cash scaling: a separate experiment.**
- Scaled sleeve = min(1, 0.70 / predicted sleeve beta) in stocks, the rest in a liquid fund. Flag undershoots and nonpositive betas. Never let cash allocation enter the selection rule.

**6c · Optimizer: challenger only, if ever.**
- Only after 6a/6b are understood. The objective must express the intended bet. Before solving, compute the feasible beta and equity interval and report infeasibility rather than produce a solution. Pass the market factor explicitly. A covariance target built from the cross-sectional mean is not the Nifty.

## Stage 7 · Controls (all on identical dates, cost rules and tax rules)

1. Nifty 50 index fund (investable) and Nifty 50 TRI (frictionless).
2. Fixed 70/30 Nifty fund / liquid fund, rebalanced on the same schedule.
3. Rolling-beta-matched and rolling-vol-matched Nifty/cash, using **lagged** estimates only.
4. **Nifty100 Low Volatility 30** fund, **Nifty200 Quality 30** fund and **Nifty Alpha Low-Vol 30** fund. These are the decisive "can I just buy it?" controls.
5. **Placebo portfolios:** 1,000 random sleeves matched on sector × profitability tercile × name count, with costs on their own turnover.
6. 100% liquid fund (floor) and 100% Nifty (ceiling).

## Stage 8 · Execution simulator

- Orders are frozen at the decision: quantities and limit prices.
- Fills at the next open, if within the limit and within the **price band** (an upper-circuit stock can't be bought; a lower-circuit one can't be sold). Partial or missed fills are recorded, never resized after the fact.
- Whole shares; high-priced shares are handled by dropping the name and rechecking feasibility, with the infeasible-name rate reported by account size (for example ₹1L, ₹5L, ₹25L).
- **Cost model per trade:** brokerage, STT (both sides, delivery), stamp duty (buy), exchange transaction charges, SEBI fee, GST on brokerage and exchange charges, DP charge per stock per sell day, and a spread/impact estimate scaled by participation (≤ 1% of 20-day median traded value). Each rate is versioned by date.
- Fund controls: buy and sell at NAV, applying the actual expense ratio (already in the NAV), exit loads and the investor's tax on redemption.

## Stage 9 · Ledger and tax lots

- One ledger per book, with lot-level records: acquisition date, quantity, cost (including the 31 Jan 2018 grandfathering rule where relevant), corporate-action basis adjustments, and realized lots.
- Tax engine parameters: the STCG and LTCG rates and exemption in force *by date*, dividends at slab, liquid/debt fund gains under the rules for the purchase date, and the investor's slab (with a **zero-tax run** for a low-income student). Check the rebate interaction with special-rate gains.
- Wealth identity, asserted daily: end = start + price P&L + dividends + cash interest − costs − taxes paid. External flows are logged separately.
- **Headline metric: post-tax INR terminal wealth and post-tax return**, alongside pre-tax.

## Stage 10 · Historical falsification battery (development evidence, retrospective)

Run once, as preregistered, on the Prowess panel (Outcome A) or the published index series (Outcome B):

| Test | Falsifies "low risk helps this investor" if… |
|---|---|
| **2×2 matched lookback** {β, σ} × {60d, 252d} | The averaged vol-minus-beta net contrast is ≤ 0, or its sign differs between lookbacks. This rejects "volatility itself". |
| **vs unscreened sector-matched sleeve** | The selection adds nothing over sector-neutral equal weight. |
| **Placebo percentile** | The sleeve's net return is not above about the 90th percentile of the sector- and quality-matched placebos. |
| **vs fund controls, after costs and tax** | It doesn't beat the best of the Nifty100 Low Vol 30, Nifty200 Quality 30 and Nifty 50 funds on post-tax wealth *and* drawdown. |
| **One-month signal lag** | The advantage disappears with a one-period delay (stale-signal fragility). |
| **Break-even cost per unit turnover** | The break-even is below the realistic cost (25–50 bp round trip + STCG). |
| **Factor attribution** (IIMA factors, HAC SEs) | Descriptive only. Shows *which* exposures; never a pass/fail by itself. |
| **Regime split** | Not a falsifier alone, but each period is reported: 2008, 2013 taper, 2016 demonetisation, 2020, 2022–24. |

**Statistics:** monthly returns for headlines. Paired circular-block bootstrap of 12 months, with 6 and 24 as sensitivities. Sign and consistency rules matter more than p-values, given the low power. Holm adjustment across the finite list. A tie goes to the simpler, cheaper fund.

## Stage 11 · Forward implementation fidelity

What the forward run judges (*not* return superiority):
- Target vs filled weights, and target vs realized exposure (beta, sector, names).
- Estimated vs actual costs and tax.
- Missed or partial fills, and decisions skipped because of data gaps.
- Ledger residual equal to zero.
- Gap to the published index the sleeve resembles, split into **methodology difference** and **implementation slippage**.

## Stage 12 · Event and reliability flags (no trading on text)

- From licensed or manual exchange announcements: results dates, **auditor resignation**, delayed results, qualified audit opinions, **promoter pledge increases** (shareholding pattern), credit-rating downgrades and surveillance listing.
- Action: **block new buys / increases** in that name until the flag is resolved. Never trigger sells, and never trade on sentiment. Measure what each flag would have changed in a shadow ledger.
- Any LLM use is limited to summarising cited filings for the human. No number from an LLM enters a decision.

## Stage 13 · Operations and monitoring

- Scheduled job (cloud cron or always-on machine) that runs: ingest → validate → freeze → simulate → ledger → report. It writes a dated manifest and publishes atomically.
- Degrade explicitly: a missing benchmark, calendar mismatch or ledger discrepancy blocks the snapshot; an old report never shows a fresh timestamp.
- Fault drills: duplicate run, interrupted write, three-day outage, missing corporate action, fee schedule change.

## Stage 14 · Report and personal decision

- Quarterly private report card: post-tax wealth vs every control, drawdown, time underwater, turnover, costs, taxes, exposure, data gaps and the falsification scorecard.
- **One traceable decision:** from source record → characteristic → selection → order → fill → tax lot → outcome, compared with the same decision made by the fund.
- Apply the Stage 0 decision rule. If the fund wins, the project's deliverable is the evidence for that choice.

---

## Problems, challenges, and where Astra should look next

| # | Problem | Why it matters | Direction for Astra |
|---|---|---|---|
| 1 | **Prowess coverage and rights are unverified** | The whole historical branch depends on delisted names, final proceeds and point-in-time industry data | Design the ten-issuer audit precisely: pass/fail per field, and what Outcome B looks like. Check the campus licence terms on processing and retention. |
| 2 | **Backfilled index history** (Nifty low-vol/quality before launch) | Backfills flatter; S&P low-vol's live vs backfilled gap is the warning | Find each Indian index's launch date and methodology changes; split every result into pre- and post-launch. |
| 3 | **Low-vol vs low-beta: lookback confound** | The US lead may come from the 60-day window and monthly re-formation | Run the 2×2 on Indian data. Read Liu–Stambaugh–Yuan (2018) and Asness–Frazzini–Gormsen–Pedersen (2020) first. |
| 4 | **Low-vol ≈ quality + conservative investment** (FF5 intercept ≈ 0) | The investor may get the same exposures cheaper from a quality fund | Placebo design matched on profitability; compare directly with the Nifty200 Quality 30 fund. Read Novy-Marx (2014) "Understanding defensive equity". |
| 5 | **Costs depend on turnover, not a flat drag** | Monthly 60-day vol sleeves churn; Indian costs are 25–50 bp round trip plus DP charges | Estimate turnover per sleeve and report break-even cost per unit turnover, including how much a no-trade band cuts it. |
| 6 | **Taxes dominate small, active books** | 20% STCG on monthly churn can exceed every other friction; dividends at slab; funds rebalance tax-free | Specify the tax engine (lots, grandfathering, slab, rebate trap) and the zero-tax vs taxed runs; estimate tax drag by rebalance frequency. |
| 7 | **Small universe and high share prices** | 40 names can't fill a 6% cap from a bottom quintile; ₹10k+ shares break small accounts | Specify the point-in-time top-N liquidity universe; report infeasible names by account size. |
| 8 | **Sector concentration in Indian low-vol** (FMCG, IT, pharma, utilities) | "Low-vol" may just be a sector bet | Keep sector budgets equal to the universe's; report the sector-neutral vs unconstrained difference. |
| 9 | **Accounting breaks** (Ind AS transition, quarterly consolidated reporting) | Profitability signals jump for reasons unrelated to the business | Define the comparability rules and the flag; test whether the quality results survive excluding transition years. |
| 10 | **Indian market microstructure** | Price bands, ASM/GSM surveillance, T2T series, F&O bans and the T+1 phase-in all change what is tradeable | List each rule with its effective dates and its eligibility or execution effect. |
| 11 | **Statistical power** | No forward period and few Indian independent periods (~20 years) can show small Sharpe gaps | Keep sign/consistency falsifiers; compute the minimum detectable effect for 20 years of monthly data and state it up front. |
| 12 | **Already-explored data** | The US 1963–2026 and any Indian period Astra looks at become development | Decide now which Indian window (if any) stays untouched; otherwise accept forward-only confirmation. |
| 13 | **Corporate-governance flags have unknown value** | Auditor resignations and pledges are India-specific risk signals but are sparse | Shadow-ledger only: count events and measure post-flag drawdowns vs matched non-flag names. Promote nothing without an out-of-sample record. |
| 14 | **Fund controls aren't frictionless either** | Expense ratios, tracking error, exit loads; ETF spreads and liquidity can be poor | Prefer index funds' direct-plan NAVs; measure their tracking difference vs the TRI. |
| 15 | **US exposure question** | Lakshya may still want global diversification | Keep it out of this study. If asked, compare an Indian-listed international fund against direct US holdings with LRS, TCS, FX and the tax regime, as a separate memo. |

**The intended end state:** a reviewer can see, for Lakshya's own INR, whether any low-risk stock rule survived matched lookbacks, sector and quality placebos, realistic Indian costs and post-tax accounting against funds anyone can buy. They can also trace one decision end to end. Either answer, "a DIY sleeve earned its keep" or "buy the fund", is a finished project.
