# CLAUDE.md: context for new Claude Code sessions

Read this first. It carries over the decisions from earlier chats so nobody has to re-derive them.

## The project in one paragraph

portfolio-lab is a personal research tool for an Indian retail investor (a student investing their own INR, small budget, about 2 h/day). It tests whether a do-it-yourself stock portfolio beats simply buying index funds **after Indian costs and taxes**. Every decision may use only data that existed at the time (point-in-time). It is **not** investment advice and never gives stock tips.

## Where things are

| What | Where |
|---|---|
| Frozen design (v2.0): the source of truth | `docs/design/` (Final-Pipeline-v2.0, Repo-Plan-v2.0, Build-Roadmap, Architecture-Freeze, Independent-Audit, Change-Log-v2.0) |
| Earlier versions, reviews, prompts | `docs/design/history/` (v1 Final-Pipeline and Repo-Plan, the Astra and ChatGPT review prompts and replies). History only; v2.0 overrides them |
| Results and findings | `docs/results/mini-backtest-findings.md` |
| Data sources and licences | `SOURCES.md` |
| Data (never committed) | `$PFLAB_HOME` (default `~/pflab-data`). In a fresh cloud session it is empty: run `uv run pflab fetch` first (the NSE daily files take a while, about 1 request per second) |

## Rules (frozen; changes need a failing test or a measured result, not opinions)

1. Point-in-time only. Look-ahead tests must keep passing.
2. Data, personal holdings, tax inputs and API keys never go in Git. The repo is private.
3. LLMs never produce a decision number and are never in the decision path. They may explain numbers the code computed.
4. No stock tips. Allowed: check any named stock, rule-based screens with reasons, gap-filling suggestions, "the fund is the default" framing. Offering advice to other people likely needs SEBI registration; check before launching. **Exception (owner, 23 Dec 2026):** a rule-based Buy / Hold / Sell mark on the private site, always shown with its test result (no edge). Never in anything other people see.
5. Only legitimate data access. No scraping of prohibited sites, and no cookie or browser-user-agent tricks against NSE's website API (an attempt was blocked; do not work around it).
6. Commit author: Claude <noreply@anthropic.com>, with the session attribution lines.

## Status (22 Dec 2026)

**Version A.1: done** (correctness repairs after an outside code audit; same window 2019 → 18 Dec 2026, Rs 5 L):
- Low Vol 30 ETF Rs 12.24 L; DIY 30 low-vol Nifty 100 stocks Rs 12.70 L (+dividends, 30% tax); Nifty 50 fund Rs 11.84 L. The earlier DIY figure of Rs 12.26 L is superseded.
- Statistical tie (bootstrap 90% interval −1.42% to +1.55%/yr). DIY sits at the 48th percentile of 100 random portfolios. At Rs 1 L the ETF clearly wins.
- **Verdict under the frozen rule: buy the fund.** DIY leads by 0.52%/yr; the rule needs more than 1%, and a placebo rank above 90.
- Replication gate = the inverse-vol variant (V) from the frozen plan, U1 + dividend proxy: 2.84%/yr tracking error, +0.31%/yr gap (targets ≤3% and ≤1.5%). It failed at 3.01% before the repairs; the "pass" quoted then was the equal-weight variant.
- Splits, bonuses, mergers and demergers apply only on evidence: `src/pflab/data/actions.csv`, or a new ISIN with a matching fall. Never infer one from the price alone. After a new fetch, review the report's list of falls of 20% or more.
- Whole-share rounding alone moves DIY by about ±Rs 10,000; ignore differences that small.

**Still open in A:**
- Repo visibility: rule 2 says private, but GitHub showed it as public on 22 Dec 2026. The owner decides.
- Official corporate actions and actual dividends. `actions.csv` rests mostly on search extracts of secondary sources (two rows are marked INFERRED); dividends are estimated as TRI minus the price index. No free official file was found that works without a browser session.
- The official index methodology PDF on niftyindices.com timed out, so the weighting and rebalance timing are not matched to it.

## In progress: company analyser (approved 23 Dec 2026)

Plan: `docs/design/Analyser-Plan.md`; decision: `DECISIONS.md`. It moves ahead of the list below.
- **Step 1 done:** `src/pflab/data/xbrl.py` reads hand-downloaded filings (`pflab import-filings`, `pflab facts`). Checked on 3 real non-financial filings; an NBFC file is refused as intended.
- **Step 2 skipped** by the owner (23 Dec 2026): figures are not compared with annual reports, and the company page must say so (plan, section 9).
- **Astra reviewed the parser and the ratios (23 Dec 2026).** Parser failures were reproduced and fixed; ratios and flags were revised (plan, sections 4, 5 and 10). Piotroski F and Beneish M are out for now.
- Backtests must call `xbrl.asof(..., estimated=False)`.
- **Step 3 done:** `pflab ratios SYMBOL...` (`data/indianapi.py`, `analyser/metrics.py`). Source: indianapi.in, a snapshot for private use, **never for backtests**. The owner's key is a network secret in the cloud environment "portfolio-lab"; elsewhere set `INDIANAPI_KEY`. Each new company or `--refresh` costs one credit; saved copies are in `$PFLAB_HOME/indianapi`.
- **Step 4 done:** `pflab flags SYMBOL...` (`analyser/flags.py`). Limits are in `analyser/flags.toml`, committed before the first run; results have been seen since, so change them only with a measured reason in `DECISIONS.md`.
- **Step 5 done:** `pflab analyse SYMBOL...` (`report/company.py`) writes `SYMBOL.json` and `SYMBOL.html` to `$PFLAB_HOME/site`. The page draws only the JSON; keep it that way. Private: these files never go in Git.
- **Step 6 done:** `pflab analyse` also rebuilds `$PFLAB_HOME/site/index.html` (`report/website.py`): one file with search, company pages and compare, from every saved company JSON. No score or ranking, by design. Private until the data licence is settled.
- **Step 7 done:** 77 Nifty 100 non-financials, 80 companies in all. `pflab analyse ALL` rebuilds every saved company. `analyser/companies.toml` holds hand-kept facts (group owns a lender, company was split up); add to it when a number misleads. About 82 of 500 free credits used by 23 Dec 2026.
- **Rivals, prices, marks and overviews done:** 128 companies. `analyser/rivals.py` compares every saved company inside its hand-made group when the site is built; `mark.py` is the mark; `about.toml` is AI-written background that dates quickly (check news before trusting it). About 263 of 500 free credits used. A refresh costs two credits a company.
- **Competitor finder done:** `pflab rivals SYMBOL [--wider]` (`analyser/finder.py`), also used on the site for companies not in `rivals.toml`. Frozen after a fresh test (20 of 23 picks right); do not tune it on those 14 companies.
- **Adding companies, in order:** (1) `pflab analyse SYM1 SYM2 ...` in one call, so downloads run together. (2) It lists what is still to be written by hand: a rival group in `rivals.toml` (fetch the direct rival if it is not saved) and an overview in `about.toml`. (3) Search the news for splits, mergers and lost licences first, because the source's descriptions go stale; put splits in `companies.toml`. (4) `pflab analyse ALL` (about 7 s), tests, then look at a few pages.
- **Code map:** `data/indianapi.py` (fetch, parse) -> `analyser/metrics.py` -> `flags.py` -> `mark.py` -> `report/company.py:document` (JSON) -> `report/website.py:build` (adds rivals, writes pages). `graphify update .` rebuilds the full graph in `graphify-out/` (not in Git).
- **Next:** refresh Bosch and Tech Mahindra once the source updates their share counts. Step 8 (do the flags work?) needs history with filing dates, which this API lacks.
- NSE's terms forbid automated collection: never automate filing downloads. Whether the existing price downloader (`pflab fetch`) may keep running is **the owner's open decision**; do not run it before then.
- The website only displays `company.json`; it never calculates (except price / EPS typed in by a visitor).

## Next (agreed order)

1. **Concentration report** (prices only, about 2 days): biggest holding, top-5 share, effective number of stocks (1/HHI), each stock's share of portfolio risk, correlation clusters, sector share, beta to Nifty, crash replay (Mar 2020, 2022). Test with sample portfolios in a small file; broker CSV upload comes later.
2. **Hedge comparison:** the honest retail hedges are spreading across uncorrelated stocks, a gold ETF, or a debt/liquid fund, measured on history. Nifty puts are shown for information only (SEBI found about 9 in 10 individual F&O traders lose money). Overnight shorting is not possible in the cash market.
3. **Gap-filling suggestions:** sectors the portfolio lacks, and Nifty 100 names with low correlation to current holdings. The fund option is always shown first. Any "good stock" screen is shown only if it beats random portfolios in a backtest (the low-vol rule did not).
4. **Red-flag analyser** (Final-Pipeline-v2.0 §6.4, non-financials only): cash conversion, accruals, change in receivable and inventory days, interest cover, net debt/EBITDA, promoter pledge %, auditor events, Piotroski F, Beneish M (flag only). Missing data means "unknown", never "clean". Thresholds go in a config file before any test run.
   - Data: NSE/BSE XBRL (official; access route unverified), CMIE Prowess through the IIT Delhi library (needs written personal-use rights), or 5–10 companies typed in from annual reports to start.
   - yfinance: fine for a **current snapshot only** (about 4 years, not point-in-time, no pledge or auditor data, unofficial). It cannot prove the flags work historically. Yahoo hosts are not on the cloud network allowlist.
5. Later: a plain-language explanation layer (the AI explains computed numbers only), sentiment watch, and broker CSV/CAS import.

## Working with the three AIs

- **Claude Code (Opus): builder.** Writes code, runs backtests and tests, pushes.
- **ChatGPT ("Astra"): critic.** Reviews diffs, reports and conclusions. Give it one focused question per fresh chat, and paste real files, not summaries. It drifted in long chats.
- **Gemini ("Neon"): researcher.** Finds data sources and summarises long PDFs. Verify every link and number it gives; users report wrong citations.
- Check tax rates, SEBI rules and data terms on official sites, never from any AI.

## Commands

```bash
uv sync
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run pflab ratios TCS ITC
uv run pflab flags TCS ITC
uv run pflab analyse TCS ITC
uv run pflab fetch
uv run pflab backtest --real
uv run pflab backtest --synthetic
```
