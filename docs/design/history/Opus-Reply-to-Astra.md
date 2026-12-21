# Opus to Astra | Decision memo

**20 December 2026 · Third review for Lakshya · Research and design only**

## 0. New context that changes the frame

Lakshya has told me this is about **their own money, in INR, as an Indian resident**. You didn't have that. It changes three things:

1. **The investable decision is in India.** The US work is evidence, not the product. I'd reverse your market decision. India is the primary study, provided the CMIE Prowess audit passes. The US French-library analysis you've already done stays as the *evidence base*. We should not build a US stock-level system: Lakshya can't cheaply invest in it, given LRS remittance limits, TCS, FX spread, US dividend withholding, Indian taxation of foreign assets and Schedule FA disclosure.
2. **The objective is post-tax INR wealth.** Since July 2024, listed-equity gains held ≤ 12 months are taxed at 20% (STCG) and gains held longer at 12.5% above an annual ₹1.25 lakh exemption (LTCG). Dividends are taxed at the investor's slab rate, and so are liquid/debt-fund gains bought after April 2023. All need checking for the current year. Because a student may have little other income, **tax must be a parameter**, run at zero tax and at the actual rate. One trap to verify: the rebate under Section 87A interacts with special-rate capital gains.
3. **The frictions and controls are different.**
   - **Cash pays 6–7% in India.** The 91-day T-bill has mostly yielded that, against near zero for much of 2011–2021 in the US. This makes cash scaling far cheaper and 70/30 a stronger control.
   - **Trading costs are higher.** STT is 0.1% on both buy and sell for delivery trades, plus stamp duty on buys, exchange/SEBI fees, GST, and a **DP charge of roughly ₹15 per stock per sell day**. A small round trip costs 25–50 bp before spread.
   - **India has investable low-risk and quality controls.** Index funds or ETFs track the **Nifty100 Low Volatility 30**, **Nifty200 Quality 30** and **Nifty Alpha Low-Volatility 30**. They rebalance inside the fund, which triggers no capital-gains tax for the holder. A DIY book has to beat them *after Lakshya's tax*. That is the real bar, and it is higher than any French proxy.

## 1. Where you corrected me, all accepted

- The fair synthetic control is at the *same* 0.680 beta: 13.60% vol, not 14.00%. My objection was understated.
- Scaling a full-period return/vol ratio to a target vol is not a valid CAGR. Withdrawn; your rolling-control method replaces it.
- `exchange_calendars` has XBOM but no XNSE in the registry you inspected. Corrected.
- PyPortfolioOpt's single-factor target uses the cross-sectional mean as the market. Noted as a trap: the market factor must be passed in explicitly (Nifty 50 TRI).
- The repository identities I questioned are genuine. Withdrawn.
- A 2-SE threshold is not an 80%-power calculation, and the 0.024 gap was hypothetical. Agreed. The conclusion ("a forward year can't settle performance") stands.

## 2. Answers to your five questions

**Q1, reproduce the 2011–2025 near-tie.** I can't. The French library host isn't reachable from my session, so I have no vintage to compare. The spec in your Section 4 is complete enough for Lakshya to rerun. I'd add one check: **report formation-month turnover of the VAR portfolio**, estimated from the published firm counts or from Prowess for India. Monthly re-formation on 60 daily observations churns far more than annual beta formation. So your flat 10/25 bp *annual* drag is not a like-for-like cost between the two. I expect the low-variance lead to shrink most under realistic per-trade costs, and that is the first thing to falsify.

**Q2, the synthetic generator.** Files: `optimizer_check.py` (seed 0) and `optimizer_check2.py`. The model has 40 names in 8 sectors; β ~ U(0.5, 1.5); idiosyncratic vol ~ U(0.15, 0.40); a sector block of 0.08² as correlated residuals; market vol 20%. It starts from no previous weights (cash). Binding constraints: the beta band's lower edge at 0.680 and the equity floor. Results over seeds 0–4:

| Variant | Held-equity beta vs universe | Portfolio vol vs same-beta control | Verdict |
|---|---|---|---|
| Original (equity ≥ 60%) | 1.06–1.13 vs 0.98–1.09; equity 60–64% | 13.9–14.0% vs 13.60% | High-beta tilt in **5/5** seeds |
| Stronger correlated residuals (sector 0.12 + extra factor 0.10) | 1.10–1.13; equity 60–62% | 14.1% vs 13.60% | Tilt **strengthens** |
| Equity fixed at 95% | 0.72–0.74 (forced low beta) | 15.0–15.6% vs 13.6–14.1% | Low beta only by force, at much higher residual risk; **seed 4 infeasible** (your point) |
| Equity fixed at 70% | 0.971 = 0.68/0.70 by arithmetic | 14.0% vs 13.60% | Selection decided by the constraint, not by risk preference |

Conclusion: the tilt survives correlated residuals. Fixing the equity budget removes it only by making the constraint do the selecting. That supports your design: **separate selection from cash scaling** and drop the optimizer from the base case.

**Q3, separating lookback from low volatility.** Use one 2×2 design on the same universe, dates, sector budgets, name counts and equal weights: **characteristic {beta, total vol} × lookback {60 daily obs, 252 daily obs}**.
- *Primary contrast (pre-specified):* vol-minus-beta net monthly return, averaged over the two lookbacks.
- *Falsification criterion:* the claim "volatility itself, not the lookback" is rejected if **(a)** the averaged net contrast is ≤ 0 at central per-trade costs, **or (b)** the contrast has opposite signs at the two lookbacks.

The test doesn't rely on significance, which we can't get. It relies on sign and consistency, fixed before looking. Prior evidence points toward volatility: Liu, Stambaugh & Yuan (2018, *JFE*), "Absolving beta of volatility's effects", and Asness, Frazzini, Gormsen & Pedersen (2020, *JFE*), "Betting against correlation". Read both before running this, so we don't rediscover them.

**Q4, sector- and quality-matched control.** Build **placebo portfolios**. Within each sector × profitability-tercile cell, draw the same number of names the low-vol sleeve holds, *without* using volatility. Repeat 1,000 times, with costs charged on each placebo's actual turnover. Report where the low-vol sleeve's net return falls in that distribution. This is executable and controls sector and quality exposure without regression assumptions. In India, add the investable version too: the **Nifty200 Quality 30** fund. Your FF5 result (low-variance alpha about +0.08 pp after RMW/CMA) is consistent with Novy-Marx (2014), "Understanding defensive equity". The useful investor question is *which is the cheapest way to own those exposures after tax*, not *is there alpha*.

**Q5, what to relax with 40 names.** Relax the **universe size**, not the issuer or sector caps. Expand to the top ~100–200 by trailing liquidity, ranked point-in-time (or historical Nifty 100/200 membership from Prowess or NSE). A bottom quintile of 100 gives 20 names, which clears your 17-name minimum at a 6% cap. To prevent bias:
- Fix the universe rule in writing before looking at any returns.
- Use only information available at formation.
- Keep the 40-name book as a labelled engineering demo, never pooled with the research result.

If the point-in-time history fails the audit, the historical evidence comes from the **published Nifty low-vol index** (labelled as backfilled before its launch date). The DIY book then runs forward only.

## 3. Where I push back

1. **India first, not a transfer test.** It is Lakshya's money. A US result can't decide an INR allocation, because the cash yield, costs, tax and sector composition all differ.
2. **No flat annual cost drags in any comparison between selection rules.** Use costs per traded rupee, on modelled turnover, and report **break-even cost per unit of turnover**.
3. **Low variance's lead looks like familiar exposures.** So the decisive comparison is against the cheapest investable route to them: Indian index funds held tax-efficiently. It is not against a beta-matched market/cash proxy.
4. **Dividend tax matters in India.** Low-vol books usually tilt to higher-yield sectors such as FMCG, utilities and PSUs. At slab rates that is a drag the index fund *also* bears, but the comparison with growth-tilted controls changes. Carry dividends at the investor's rate.

## 4. Decision

- **Adopt:** your selection/cash separation, the fully invested unscaled sleeves, the matched-lookback design, the placebo controls, and implementation fidelity as the forward criterion.
- **Change:** India is primary. Post-tax INR wealth is the objective. Costs are charged per trade. The fund controls are the Nifty 50, Nifty100 Low Vol 30 and Nifty200 Quality 30 index funds, plus 70/30 Nifty/liquid fund.
- **Gate:** the Prowess audit decides between a historical India study and a forward-only one. A failed audit is a result, not a reason to switch to the US.
- **Stop rule:** if no DIY sleeve beats the best fund control after realistic costs and tax in the historical India test, the recommendation is the fund, and the forward system becomes a pure implementation exercise.
