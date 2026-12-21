# Mini backtest — what real data says (run 21 Dec 2026)

**Window:** 1 Jan 2019 → 18 Dec 2026, 8.0 years. Lump sum invested on day 1.

**Data:**
- NSE bhavcopy: 2,232 sessions
- 4 fund NAV histories from mfapi
- official Nifty100 Low Vol 30 TRI and price index from niftyindices

The full tables are in `report_real.md`; the chart is in `wealth_real.png`.

## Headline (₹5 lakh start, after all costs and after selling everything and paying all tax)

| Book | Ends at | After-tax CAGR | Worst fall |
|---|---|---|---|
| Nifty100 Low Vol 30 ETF (ICICI) | **₹12.24 L** | 11.90% | −30.5% |
| Nifty 50 index fund (UTI, direct) | ₹11.84 L | 11.44% | −38.4% |
| Nifty200 Quality 30 ETF (SBI) | ₹10.90 L | 10.28% | −29.1% |
| 70/30 Nifty fund / liquid fund | ₹10.23 L | 9.41% | −27.2% |
| DIY 30 low-vol stocks, dividends estimated, taxed 30% | ₹12.55 L | 12.25% | −30.6% |
| DIY, same, dividends tax-free (0% slab) | ₹12.99 L | 12.74% | −30.3% |
| DIY without any dividends (lower bound) | ₹11.58 L | 11.12% | −30.9% |

At **₹1 lakh** the Low Vol ETF still wins (₹2.58 L). DIY ends at ₹2.40–2.48 L. Whole-share rounding, the ₹15.34 DP charge per sale, and idle cash weigh far more on a small book.

## What this means

1. **Low Vol 30 beat the plain Nifty 50 fund in this window.** It gave about +0.5%/yr after tax with a much smaller worst fall (−30% vs −38%). This is one 8-year period, not proof it will repeat.
2. **DIY is a statistical tie with the Low Vol ETF.** With dividends taxed at 30%, DIY ends about ₹30k ahead over 8 years. But the 90% interval for the yearly gap is −1.65% to +1.56%, so the data cannot separate them.
3. **By the frozen decision rule, the answer is the fund.** DIY fails three of its required conditions:
   - drawdown slightly worse (−30.6% vs −30.5%);
   - placebo rank 78th, below the required 90th;
   - data check not passed: tracking error 3.6%/yr against the ≤ 3% target.

   It passes the wealth margin, the +1-day-delay stress and the 2× cost stress.
4. **The ₹1 lakh result is decisive. Below a few lakh, DIY loses to the ETF.**

## Bugs the data check caught (and fixed)

| Problem | Effect before fix | Fix |
|---|---|---|
| ETFs (LIQUIDBEES, GOLDBEES, NIFTYBEES) trade in NSE's "EQ" series | LIQUIDBEES, which barely moves, was picked as a "low-vol stock" | Keep only company ISINs (`INE…`) |
| NSE sometimes leaves previous close unadjusted on split/bonus days (Nestlé, Bajaj Finance, Eicher…) | Fake −90% days lost DIY money and distorted vol ranks. DIY ended at ₹9.58 L instead of ₹11.58 L. | Detect jumps matching standard split ratios; all 92 inferred events are listed in the report |
| Dividends missing from stock returns | DIY understated by about 1.7%/yr (official TRI minus price index) | Dividend proxy at the index's own daily dividend rate, taxed at 0% or 30% |

## What is still approximate (do not over-read the DIY number)

- **Universe.** It is the top 100 by traded value, not true Nifty 100 membership with F&O eligibility. This is the main cause of the 3.6% tracking error.
- **Dividend proxy.** It assumes the DIY stocks yield like the index. It is calibrated on the index the rebuild is compared with, so the near-zero gap against TRI after adding it is partly circular.
- **The ×1.5 split rule.** It misreads a few real −33% crashes (RCOM, Jet Airways, Vodafone Idea…) as 1:2 bonuses. DIY never held them, but they slightly inflate the placebos. Without this rule DIY's placebo rank is 81st instead of 78th.
- **Mergers.** HDFC Ltd → HDFC Bank (2023) is treated as a sale at the last price, which wrongly triggers a taxable sale; a merger is not a taxable event for the holder.
- **ETFs and controls.**
  - ETFs are bought at NAV plus an assumed 0.1% spread.
  - Fund taxes are deferred until the final sale, which favours funds; that is real and legal.
  - The Quality 30 ETF NAV series is labelled "IDCW" on mfapi; I saw no payout drops in it.
- **Tax rates** come from earlier planning rounds and were not re-checked against official text today.

## Update: real Nifty 100 membership (U1)

The run now picks stocks from the actual point-in-time Nifty 100 membership instead of the 100 most-traded stocks. Membership comes from [marketcalls/india-index-pit-universe](https://github.com/marketcalls/india-index-pit-universe) (MIT, commit 10bd1e2).

**Replication (no costs, no tax) vs the official Nifty100 Low Vol 30 TRI:**

| Universe | Variant | Tracking error/yr | Gap/yr |
|---|---|---|---|
| U2 (top-100 traded value) | equal weight + dividend estimate | 3.60% | +0.17% |
| **U1 (Nifty 100)** | **equal weight + dividend estimate** | **2.99%** | **−0.61%** |
| U1 (Nifty 100) | inverse-vol + dividend estimate | 3.01% | −0.43% |

U1 equal weight meets the frozen target (≤ 3% and ≤ 1.5%), but only just.

**Results at ₹5 L (2019 → Dec 2026, after all costs and tax):**

| Book | Final value |
|---|---|
| Low Vol 30 ETF | ₹12,24,309 |
| DIY-E + dividends (30% tax) | ₹12,25,625 |

- The bootstrap gap is −0.45%/yr [−1.98%, +1.26%], so the two cannot be told apart.
- Placebo percentile fell from 78 (U2) to **35**: within real Nifty 100, picking the 30 lowest-volatility names did no better than random picks.
- Verdict under the frozen rule: **fund**.
