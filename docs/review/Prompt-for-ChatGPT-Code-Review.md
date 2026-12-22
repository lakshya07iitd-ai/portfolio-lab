# Prompt for ChatGPT: rigorous review of the portfolio-lab code against its frozen design

## How to use this

1. **Give ChatGPT the code.** The repo is private, so use one of these:
   - In ChatGPT, connect GitHub (Settings → Connectors → GitHub) and allow `lakshya07iitd-ai/portfolio-lab`.
   - Or download the repo as a ZIP from GitHub (Code → Download ZIP) and upload it.
2. **Also upload these files** (all are in the repo, but upload them so ChatGPT reads them in full):
   - `docs/design/Final-Pipeline-v2.0.md`
   - `docs/design/Repo-Plan-v2.0.md`
   - `docs/design/Independent-Audit.md`
   - `docs/design/Architecture-Freeze.md`
   - `CLAUDE.md`
   - `docs/results/mini-backtest-findings.md`
   - If you have it, the latest real-data report, `report_real.md`, from your `PFLAB_HOME/results/` folder. It is not in Git.
3. Paste everything below the line into a **fresh chat**. Ask follow-ups in the same chat, but start a new chat for any new topic.

---

You are reviewing a small Python research codebase, `portfolio-lab`, against the design documents it was built from. Your job is to find **real defects**, meaning things that are wrong, untested or misleading. Do not propose a new design.

## Context

- **Owner:** an Indian resident student investing their own INR money. They have about 2 hours a day.
- **Goal of Version A:** decide whether a DIY low-volatility stock portfolio beats buying index funds or ETFs after Indian costs and taxes, using only point-in-time data.
- **Frozen design:** `Final-Pipeline-v2.0.md`, `Repo-Plan-v2.0.md` and `Architecture-Freeze.md` (frozen 21 Dec 2026). `Independent-Audit.md` explains why the design is the way it is.
- **The code:** about 1,340 lines in `src/pflab/` and 21 passing tests in `tests/`, built to answer Version A quickly. It is deliberately smaller than Repo-Plan-v2.0, so the plan and the code differ in places.
- **Current result** (₹5 lakh, 1 Jan 2019 → 18 Dec 2026, after all costs and tax):

  | Book | Final value |
  |---|---|
  | Nifty100 Low Vol 30 ETF | ₹12.24 L |
  | DIY 30 low-vol Nifty 100 stocks (with a dividend estimate, 30% tax) | ₹12.26 L |
  | Nifty 50 index fund | ₹11.84 L |

  - Bootstrap 90% interval for the yearly gap: −1.98% to +1.26%.
  - Placebo percentile: 35.
  - Replication vs the official TRI: tracking error 2.99%/yr, gap −0.61%/yr (targets ≤3% and ≤1.5%).
  - Verdict under the frozen rule: buy the fund.

## Ground rules (follow strictly)

1. **Only claim what you read.** Tag every finding:
   - **[Read]**: you opened the file and quote the line(s).
   - **[Inferred]**: reasoning from code you read, not executed.
   - **[Unverified]**: a fact about the outside world (tax law, NSE rules, fund details) that you did not check against an official source in this chat.

   Never invent file names, line numbers, functions, test results, tax rates or data facts. If you cannot open something, say so.
2. **Cite locations** as `path:line` with a short quote.
3. **Do not redesign.** Under `Architecture-Freeze.md`, a change needs an observed failure, a measurement or a failing test. For each proposed fix, give the **smallest** change and the test that would prove it.
4. **Don't pad.** If an area is fine, say "no defect found" in one line. Twenty strong findings beat sixty weak ones.
5. **Rank by impact on the conclusion.** The question that matters is: *could this change the DIY-vs-fund verdict, or the claim that the data is trustworthy?*
6. **Separate plan-vs-code gaps from bugs.** Code that differs from the plan is not automatically wrong. Say whether each gap is (a) harmless for Version A, (b) a real risk, or (c) something the plan should drop.

## What to review

### A. Plan-vs-code conformance

These differences are already known; you don't need to rediscover them. Judge each one:

| Plan says | Code does |
|---|---|
| One reader, `asof(table, t)`, over Parquet tables with `available_at` | Wide pandas frames, sliced by date inside each function |
| YAML configs (`study.yaml`, `costs.yaml`, `tax.yaml`) with dated rules | Python constants and dataclasses |
| Typer CLI and `trials.csv` logging every run | argparse; no trial log |
| Corporate-actions table from NSE plus manual entries; stop if a ratio is missing | Splits and bonuses inferred from NSE's unadjusted previous close (snapped to standard ratios); dividends estimated as TRI minus price index |
| Membership with announced and effective dates | Month-end snapshots from `marketcalls/india-index-pit-universe` (MIT, pinned commit) |
| Rebalance after the official index effective date | Decide at the last session of Mar/Jun/Sep/Dec; trade at the next session |
| Leftover cash in a liquid fund; tax paid 31 Mar | Check what the engine actually does and say whether it matters |
| `DECISIONS.md`, `decision-log.md`, pre-registration tag | Not present |

Then look for gaps **not** in this list.

### B. Correctness of the simulator (`src/pflab/sim/`)

Check each item and give a concrete failing input if you find a bug:

1. **Costs** (`costs.py`): STT 0.1% each side, stamp 0.015% on buys, exchange and SEBI fees, 18% GST on fees, DP charge per scrip per sell day, slippage. Is each applied once, on the right side, to the right base?
2. **FIFO lots**: oldest lots sold first; partial lot sales; lots across a split (base units vs actual units); cost basis after a bonus.
3. **Tax** (`tax.py`):
   - rates before and from 23 Jul 2024
   - LTCG exemption per financial year (₹1 L, then ₹1.25 L), including how FY2024-25 is handled when the rate changed mid-year
   - "long-term" = held more than 12 months; test the exact one-year boundary
   - loss set-off order (ST loss vs ST then LT gains; LT loss vs LT only) and carry-forward
   - 4% cess
   - when tax is paid and from which cash
   - liquid fund taxed at slab
4. **Split detection** (`engine.py`, `Prices`): can a genuine one-day crash of about −33%, −50% or −80% be mistaken for a split? Can a real split be missed? What happens on a stock's first day or after a gap?
5. **Dividend estimate:** the index-level dividend yield is applied to every holding. When does that bias DIY up or down? Is it taxed correctly at the 30% slab assumption?
6. **Forced exits:** a stock stale for more than 20 sessions is sold at its last price. Is that optimistic for a suspended or delisted stock?
7. **Whole shares, cash buffer, no-trade band:** check rounding, unintended cash and whether the band can leave weights drifting forever.
8. **Accounting identity:** does cash + holdings + cumulative costs + cumulative tax reconcile with the starting capital plus profit and loss? Is the existing Hypothesis test strong enough?

### C. Point-in-time and look-ahead (`signals/lowvol.py`, `backtest.py`, `data/sources.py`)

1. Does anything at decision date D use data after D's close? Check the 252-session vol window, universe coverage filters, `prefilter()` (it chooses columns using *all* decision dates; argue whether this can leak), the membership lookup `members_asof()`, and the dividend estimate.
2. The membership snapshot is month-end, and D is the last session of that month. Can an index change effective *after* D but dated inside the same month leak in?
3. Is trading at the next session's close after deciding at D's close realistic?
4. Are survivorship and delisting handled? Does the bhavcopy panel include stocks that later delisted?

### D. Statistics and evaluation (`report/metrics.py`, `report/render.py`)

1. **Stationary block bootstrap:** block length 63, 2,000 reps. Is the implementation correct (random block lengths, wraparound)? Is the 90% interval computed on the right series?
2. **Placebos:** random 30 names from the same universe, keeping held names still in the universe. Does this match the low-vol book's turnover and costs fairly? Is percentile 35 interpreted correctly?
3. **Tracking error and gap:** check annualisation, date alignment with the index, and how missing index days are handled.
4. **Multiple testing:** several variants were run (E/V, with or without dividends, U1/U2) and there is no trial log. How much does this weaken the conclusions?
5. **The falsification checks** in Final-Pipeline §8: is each one coded the way the document defines it?

### E. Controls and fairness (`backtest.py`)

1. The fund codes: Nifty 50 index fund (direct growth), Low Vol 30 ETF, **Quality 30 ETF**, liquid fund. The Quality 30 record is labelled **"Regular Plan - IDCW"** in mfapi. If that NAV excludes paid-out dividends, the Quality 30 control is understated. Check how the code treats it and whether the label matters for an ETF.
2. ETFs are bought at NAV plus a 0.1% spread, while real investors pay market price. Is that fair to DIY?
3. Funds are taxed only at the final sale, while DIY pays tax yearly. Are pre- and post-liquidation results both reported correctly?
4. The 70/30 mix: annual rebalance with a 2% band; is the liquid fund taxed at slab?

### F. Data and sources (`data/sources.py`, `SOURCES.md`)

1. Parsing of the old and new (UDiFF, from 8 Jul 2024) bhavcopy formats. Is the column mapping correct, and does the ISIN `INE` filter wrongly drop real company shares?
2. Mutual-fund unit-split back-adjustment (ratio <0.5 or >2 in one day). Could a genuine NAV move trigger it?
3. Reliance on an independent membership reconstruction rather than official NSE files. How should this be validated cheaply?
4. Licensing and terms risks (NSE archives, niftyindices via jugaad-data, mfapi). Mark any legal claim **[Unverified]** unless you cite the official terms.

### G. Tests (`tests/`)

Compare the tests with Final-Pipeline §9. For each missing test, say how dangerous its absence is and write the smallest version as a one-paragraph spec, not code. Also say which existing tests are weak, meaning they would still pass if the code were wrong.

### H. Next steps (in `CLAUDE.md`)

The planned order is concentration report → hedge comparison → gap-filling suggestions → red-flag analyser (§6.4 metrics). Data options are XBRL, Prowess, or hand-entered data, with yfinance for current snapshots only.

- Is anything in Version A unsafe to build on?
- Is any planned metric or threshold likely to mislead a retail user?
- Are any planned features likely to cross into regulated investment advice in India? Mark this [Unverified] unless you cite SEBI.

## Output format

1. **Verdict (5 lines max):** can the Version A conclusion ("buy the fund") be trusted? What is the single biggest risk to it?
2. **Findings table**, sorted by severity:

   | # | Severity | Area (A–H) | Location (`path:line`) | Evidence tag | What is wrong | Failing scenario | Smallest fix | Test that proves the fix | Could it change the verdict? |
   |---|---|---|---|---|---|---|---|---|---|

   Severity levels:
   - **Critical**: could flip the verdict or the data-trust claim
   - **Major**: biases a number materially
   - **Minor**: correctness issue with a small effect
   - **Nit**

3. **Plan-vs-code table** for section A: each gap with (a), (b) or (c) and a one-line reason.
4. **Missing tests:** a ranked list of one-paragraph specs.
5. **Questions you could not answer**, and what file or data would answer each.
6. **What is solid:** at most 5 bullets, so the owner knows what not to touch.

Do not rewrite the design documents, propose new architecture, or add features. If you find yourself writing "consider adding…" without naming a failure it prevents, delete it.
