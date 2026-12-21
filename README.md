# portfolio-lab

A personal research tool for an Indian investor. It analyses a stock portfolio after **real Indian costs and taxes**. It flags risky holdings and tracks public and institutional sentiment, then compares everything against simple index funds.

> **Status:** Version A (data foundation + fund-vs-DIY backtest) working on real data. Version B (portfolio health check, red flags, sentiment) next.
> **Not investment advice.** This is a research tool for my own money. It shows evidence; it does not tell anyone what to buy.

---

## What it does

| Feature | What you get | Version |
|---|---|---|
| **Fund vs DIY backtest** | Nifty 50 fund vs Nifty100 Low Vol 30 ETF vs Nifty200 Quality 30 ETF vs 70/30 vs a DIY low-volatility stock portfolio, after STT, stamp duty, DP charges, GST and STCG/LTCG | A ✅ |
| **Data check** | Rebuilds Nifty100 Low Vol 30 from raw NSE prices and compares it with the official Total Return Index. This catches data bugs before they reach results. | A ✅ |
| **Portfolio import** | Upload a broker holdings file, a tradebook (Zerodha first), or a simple CSV | B |
| **Portfolio health check** | Concentration, sector mix, how much it falls with the market, overlap with funds you own, a "2020 crash replay" | B |
| **Tax-aware holding report** | Lot-by-lot FIFO; days until each lot turns long-term; ₹ tax if sold today; unused ₹1.25 L LTCG exemption | B |
| **Red flags** | Profit not turning into cash, rising receivable or inventory days, high debt, promoter pledges, auditor exits. Based on data that was public at the time. | B |
| **Check any stock** | "I'm considering X": red flags, volatility, news tone, effect on *your* portfolio, and a fund alternative | B |
| **Sentiment watch list** | NSE/BSE announcements and GDELT news tagged negative/neutral/positive + material. FII/DII flows, F&O open interest and India VIX as market context. | B |

**What it will not do:** give stock tips, predict prices, or place trades.

## First real result (Jan 2019 – Dec 2026, ₹5 lakh, after all costs and tax)

| Book | Ends at | After-tax CAGR | Worst fall |
|---|---|---|---|
| Nifty100 Low Vol 30 ETF | ₹12.24 L | 11.90% | −30.5% |
| Nifty 50 index fund | ₹11.84 L | 11.44% | −38.4% |
| Nifty200 Quality 30 ETF | ₹10.90 L | 10.28% | −29.1% |
| 70/30 Nifty / liquid | ₹10.23 L | 9.41% | −27.2% |
| DIY 30 low-vol stocks (dividends estimated) | ₹12.55 L | 12.25% | −30.6% |

DIY and the Low Vol ETF are a **statistical tie**: the 90% interval for the yearly gap is −1.65% to +1.56%. At ₹1 lakh the ETF clearly wins. Full details, caveats and the three data bugs the check caught are in [`docs/mini-backtest-findings.md`](docs/mini-backtest-findings.md).

## Quick start

Needs Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

```bash
uv run pytest -q
```

```bash
uv run python run.py --synthetic
```

```bash
uv run python run.py --fetch
```

```bash
uv run python run.py --real
```

The first command installs dependencies and the second runs the tests. `--synthetic` is an offline dry run on invented data. `--fetch` downloads real data into `data/` (not committed, about 30–60 min). `--real` writes `results/report_real.md` and a chart.

## Data sources (free)

| Source | Used for |
|---|---|
| [mfapi.in](https://www.mfapi.in) | Mutual fund and ETF NAV history (AMFI data) |
| NSE archives (`nsearchives.nseindia.com`) | Daily equity bhavcopy |
| niftyindices.com (via jugaad-data) | Official index and Total Return Index history |
| *Version B:* NSE/BSE filings and announcements, GDELT, NSDL FPI flows | Red flags and sentiment |

X/Twitter (paid), Reddit (approval needed) and Telegram (terms forbid scraping) are **not** used. Data is fetched slowly for personal research. **Raw data is never committed**, and terms are recorded in `SOURCES.md`.

## Design rules (frozen, see `docs/Architecture-Freeze.md`)

1. **No look-ahead.** Every number carries the time it became public, and decisions only see the past.
2. **Real Indian frictions.** Costs and taxes are applied per lot with dated rules.
3. **Always compare with a simple fund.** If the clever thing doesn't beat it after tax, the answer is the fund.
4. **Fail loudly.** Bad or changed data stops the run instead of silently giving wrong results.
5. **Every run is logged** as a trial, so results can't be cherry-picked.
6. **Changes need evidence.** Architecture changes must cite a failing test, a wrong number or a measured result.

## Repository layout

```
run.py              entry point (fetch / synthetic / real)
mb/                 data, strategy, simulation, costs & tax, metrics
tests/              19 tests: look-ahead poisoning, FIFO, tax cases, splits, schema drift
docs/               frozen pipeline, repo plan, roadmap, audit, findings
results/            generated reports (real-data results are git-ignored)
SOURCES.md          data sources and terms
```

## Roadmap

See [`docs/Build-Roadmap.md`](docs/Build-Roadmap.md).

**Next steps:**
1. Real Nifty 100 membership and NSE corporate actions, so the data check passes (≤ 3%/yr tracking error).
2. Portfolio import, health check and tax report.
3. Red flags.
4. Sentiment watch list.

## Disclaimer

This is for education and personal research only. Nothing here is investment advice, and past results do not predict future returns. Tax and fee rules are simplified; check them against official sources before acting.
