<div align="center">

# portfolio-lab

**Portfolio research for Indian investors, measured after real costs and taxes.**

Fund-vs-DIY backtests · data checked against official indices · red flags · sentiment watch list

[![CI](https://github.com/lakshya07iitd-ai/portfolio-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/lakshya07iitd-ai/portfolio-lab/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)
![uv](https://img.shields.io/badge/managed%20with-uv-DE5FE9)
![Ruff](https://img.shields.io/badge/lint-ruff-D7FF64)
![Status](https://img.shields.io/badge/status-Version%20A-orange)

</div>

<p align="center">
  <img src="docs/images/wealth-2019-2026.png" alt="Growth of ₹1, Jan 2019 – Dec 2026, after costs and taxes" width="820">
</p>

---

## Overview

Most backtests ignore what an Indian retail investor actually pays: STT, stamp duty, DP charges, GST, and STCG/LTCG with first-in-first-out lots and a yearly exemption. Many also quietly use information that wasn't public yet. **portfolio-lab** avoids both. Every result is after costs and taxes, every decision only sees data that existed at the time, and every strategy is compared with simply buying an index fund.

> [!NOTE]
> This is a personal research tool, not investment advice. It shows evidence; it does not recommend buying or selling anything.

## Key results (1 Jan 2019 → 18 Dec 2026)

**₹5 lakh invested once, after all costs, selling everything and paying all tax:**

| Portfolio | Ends at | After-tax CAGR | Worst fall |
|:--|--:|--:|--:|
| **Nifty100 Low Vol 30 ETF** | **₹12.24 L** | **11.90%** | −30.5% |
| Nifty 50 index fund | ₹11.84 L | 11.44% | −38.4% |
| Nifty200 Quality 30 ETF | ₹10.90 L | 10.28% | −29.1% |
| 70 / 30 Nifty fund / liquid fund | ₹10.23 L | 9.41% | −27.2% |
| DIY: 30 lowest-volatility Nifty 100 stocks ¹ | ₹12.70 L | 12.43% | −29.2% |

¹ Dividends estimated from the official index; taxed at 30% (tax-free before 1 Apr 2020). Corrected on 22 Dec 2026, previously ₹12.26 L; see [the findings](docs/results/mini-backtest-findings.md).

**What it means:**
- **DIY vs the Low Vol ETF is a statistical tie.** DIY ends about ₹46,000 ahead (0.52% a year after tax), but the 90% interval for the yearly gap before the final sale is −1.42% to +1.55%. The frozen rule asks for more than 1% a year.
- **The low-volatility rule adds nothing visible over luck here.** It ranks at the 48th percentile of 100 random 30-stock Nifty 100 portfolios. Under the frozen rule, the answer is: **buy the fund**.
- **The rebuild matches the official index.** Using real point-in-time Nifty 100 membership, the inverse-volatility version named in the frozen plan tracks the Nifty100 Low Vol 30 TRI within 2.84%/yr, with a +0.31%/yr gap (targets ≤ 3% and ≤ 1.5%). Before the corrections this version failed at 3.01%, and the README wrongly quoted the equal-weight version instead.
- **At ₹1 lakh the ETF clearly wins**, because whole-share rounding and per-sale DP charges hurt small portfolios.
- **An outside code audit found bugs that had reached the published results.** They are fixed and tested; the before-and-after numbers are in [the findings](docs/results/mini-backtest-findings.md).

## Features

| | Feature | Description |
|:-:|:--|:--|
| ✅ | **Fund vs DIY backtest** | Index funds, factor ETFs, 70/30 and a DIY low-volatility portfolio, with placebo portfolios, bootstrap intervals and stress tests |
| ✅ | **Indian costs & tax engine** | STT, stamp, exchange/SEBI fees, GST, DP charges; FIFO lots; dated STCG/LTCG rates (pre/post 23 Jul 2024); ₹1.25 L exemption; loss set-off |
| ✅ | **Look-ahead protection** | A test feeds random junk into "future" data and fails if any past decision changes |
| ✅ | **Data checks** | Rebuilds the Nifty100 Low Vol 30 index from raw NSE prices and compares it with the official Total Return Index |
| 🚧 | **Company analyser** | Reads the results companies file with NSE into a checked facts table ([download guide](docs/filings-guide.md)). Metrics, red flags and the web page come next ([plan](docs/design/Analyser-Plan.md)) |
| 🔜 | **Portfolio import** | Broker holdings and tradebook files (Zerodha first), CAS statements, CSV template |
| 🔜 | **Portfolio health check** | Concentration, sectors, how much it falls with the market, fund overlap, a 2020-crash replay |
| 🔜 | **Tax-aware holding report** | Days until each lot turns long-term, ₹ tax if sold today, unused exemption |
| 🔜 | **Red flags** | Profit not turning into cash, rising receivable/inventory days, high debt, promoter pledges, auditor exits |
| 🔜 | **Sentiment watch list** | Exchange announcements and GDELT news, plus FII/DII flows, open interest and India VIX as context |

## How it works

```mermaid
flowchart LR
    A[Fund NAVs<br/>mfapi.in] --> D
    B[NSE bhavcopy<br/>daily prices] --> D
    C[Official indices<br/>niftyindices] --> V
    D[Raw store<br/>never edited] --> P[As-of reader<br/>no look-ahead]
    P --> S[Signals<br/>low-volatility rank]
    S --> E[Simulator<br/>costs · FIFO · tax]
    E --> R[Report<br/>wealth · risk · placebos]
    E --> V[Data check<br/>vs official TRI]
    V --> R
```

## Quick start

Requires **Python 3.12+** and [**uv**](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/lakshya07iitd-ai/portfolio-lab.git
```

```bash
cd portfolio-lab && uv sync
```

```bash
uv run pytest -q
```

```bash
uv run pflab backtest --synthetic
```

The last two commands run the test suite and do an offline dry run on invented data. To use real data:

```bash
uv run pflab fetch
```

```bash
uv run pflab backtest --real
```

`fetch` downloads about 2,200 daily price files at a polite rate (about 40 minutes, resumable). Data and reports go to `$PFLAB_HOME`, which defaults to `~/pflab-data`, **outside the repository**.

## Project structure

```
portfolio-lab/
├── src/pflab/
│   ├── cli.py            # `pflab` command
│   ├── backtest.py       # builds every portfolio and runs the checks
│   ├── data/             # fetchers, bhavcopy and filings parsers, synthetic market
│   ├── signals/          # universe, low-volatility selection, placebos
│   ├── sim/              # simulation engine, costs, tax
│   └── report/           # metrics, bootstrap, markdown + chart
├── tests/                # tax, simulation, execution, signals, data parsing
├── docs/
│   ├── design/           # frozen pipeline, repo plan, roadmap, audit, change log
│   ├── results/          # findings and sample reports
│   └── images/
├── .github/workflows/    # CI: lint + tests, offline
└── SOURCES.md            # data sources and their terms
```

## Methodology

<details>
<summary><b>Strategy, costs and tax assumptions</b></summary>

| Part | Rule |
|:--|:--|
| Universe | Point-in-time Nifty 100 membership (U1) at each decision date; fallback U2 = top 100 NSE company shares by median traded value (ETFs excluded) |
| Selection | 30 lowest 252-session volatility; current holdings kept while ranked ≤ 60 |
| Rebalance | Decide at quarter-end close, trade at the next session; 1% no-trade band; whole shares |
| Corporate actions | Applied only on evidence: a row in `actions.csv`, or a new ISIN with a matching price fall. Any other fall counts as a real loss; falls of 20% or more are listed |
| Trading | A share is sold only on a day it really traded; otherwise the sale waits |
| Dividends | Estimated from the official index (TRI − price index) |
| DIY costs | STT 0.1% each side, stamp 0.015% on buys, exchange and SEBI fees, 18% GST, ₹15.34 DP charge per share name per selling day, 0.05% slippage |
| Tax | FIFO lots; STCG 15%→20% and LTCG 10%→12.5% from 23 Jul 2024; exemption ₹1 L→₹1.25 L; 4% cess; loss set-off and carry-forward |
| Funds | Bought at NAV (+0.1% spread for ETFs); taxed once, at the final sale |
| Checks | 100 placebo portfolios, block-bootstrap 90% intervals, +1-day delay, 2× costs, tracking error vs official TRI |

</details>

<details>
<summary><b>Known limitations</b></summary>

- Nifty 100 membership comes from an independent, MIT-licensed reconstruction, not an official NSE file. 0–2 members a quarter (DVR lines, names in a non-EQ series) have no price in our data and are skipped.
- Tracking error vs the official index is 2.84%/yr, not far under the 3% target. The official methodology PDF could not be fetched, so the weighting and rebalance timing are not matched to it.
- Most rows in `actions.csv` rest on search extracts of secondary sources (news and data sites), not exchange notices. Two rows have no source and are marked INFERRED. No free official file was found that can be downloaded without a browser session.
- Demergers are approximated: the price fall on that day is treated as value put straight back into the parent. The day's real market move is lost, and tax on the child shares is ignored.
- Dividends are estimated from the same index the rebuild is checked against, so the check with dividends is partly circular. Without dividends the rebuild is 2.77%/yr from the price index, gap +0.39%/yr.
- One start date and whole shares: changing the starting capital by up to 3% moves the DIY result by about ±₹10,000 per ₹5 L, so small differences (such as 1× vs 2× costs) mean nothing.
- The tax rules are simplified, ignoring the §87A rebate and household income. Check them against official sources before acting.

</details>

## Data sources

| Source | Used for |
|:--|:--|
| [mfapi.in](https://www.mfapi.in) | Mutual fund and ETF NAV history (AMFI data) |
| NSE archives | Daily equity bhavcopy (old format and UDiFF) |
| niftyindices.com | Official index and Total Return Index history |

Data is fetched slowly for personal research and **never committed**. Terms are tracked in [SOURCES.md](SOURCES.md). X/Twitter, Reddit and Telegram are not used.

## Roadmap

- [x] Version A: data pipeline, cost/tax engine, fund-vs-DIY backtest, data checks
- [x] Real Nifty 100 membership (rebuild within 3%/yr of the official index)
- [ ] Official corporate actions and actual dividends (replace the secondary sources and the dividend estimate)
- [ ] Portfolio import, health check and tax-aware holding report
- [ ] Red-flag analyser on company financial filings
- [ ] Sentiment watch list and testing whether news comes before price moves

The full plan is in [docs/design/Build-Roadmap.md](docs/design/Build-Roadmap.md). Design decisions are frozen in [Architecture-Freeze.md](docs/design/Architecture-Freeze.md): changes need a failing test or a measured result, not opinions.

## Disclaimer

For education and personal research only. Nothing here is investment advice. Past performance does not predict future returns. Tax and fee rules are simplified.
