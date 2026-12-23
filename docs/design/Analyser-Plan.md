# Company analyser: build plan (23 Dec 2026)

**Status: approved by the owner on 23 Dec 2026** (see `DECISIONS.md`). It builds B1 and B2 of Final-Pipeline-v2.0 and makes two changes to it (section 8).

## 1. What it does

You type a company name and get one page:

1. **Numbers:** profit, growth, margins, debt, cash flow, returns, P/E and P/B.
2. **Red flags:** each shows the rule, the number, and the filing it came from.
3. **What is missing:** missing data shows as "unknown", never "clean".

There is no buy/sell call, target price or overall "score out of 10". The AI may explain numbers but never produces them.

## 2. Where the data comes from

| Source | Gives | Decision |
|---|---|---|
| **Results filed by companies with NSE/BSE (XBRL)** | Revenue, profit, EPS, balance sheet, cash flow, auditor name | **Main source.** It is what the company itself filed |
| Shareholding filings (NSE/BSE) | Promoter holding, pledged % | Second source; format not opened yet |
| Annual reports (PDF) | Truth for checking | Hand check for 3 companies |
| NSE daily prices (already in the project) | Price for P/E, P/B | Private use only |
| Paid API with display rights (e.g. DalalOS) | The same filings, delivered automatically | Decide before a public website. Its site was not reachable, so price and terms are unverified |
| CMIE Prowess (IIT Delhi) | Long clean history | Research only, if the library's terms allow. Never on a website |
| Screener.in, Yahoo, Moneycontrol | | Not used as a source. Fine for a quick manual comparison |

**Added 23 Dec 2026: indianapi.in** (free key, no broker account) is now the working source for private use; filings check it. `pflab ratios SYMBOL...` uses it.

| Company, period | Lines that match its filing | Differences |
|---|---|---|
| Shree Cement, quarter to Mar 2026 | 20 of 20 | |
| Shree Cement, year to Mar 2026 | 18 of 20 | receivables 7% and inventory 10% higher in the yearly page |
| India Glycols, quarter to Jun 2025 | 5 of 7 | joint-venture profit counted before tax; EPS restated for a later split |
| Vikas Lifecare, half year to Sep 2024 | 8 of 13 | small cash-flow gaps; payables far apart; no quarterly profit data at all |

Limits: it does not say where its data comes from or whether it is licensed; it has no usable filing dates, so it is **never** used in a backtest; its ready-made ratios are ignored (its P/E was out of date for several companies).

### What three real filings showed (opened 23 Dec 2026)

| Filing | Finding | What the parser must do |
|---|---|---|
| Shree Cement, year to Mar 2026 | Has profit and loss, balance sheet, cash flow, debt, receivables, inventory, auditor name | Enough for most metrics |
| India Glycols, Apr to Jun 2025 | Its PDF adds joint-venture profit before tax; its XBRL adds it after | Accept both layouts, decided by the numbers |
| India Glycols, Apr to Jun 2025 | Profit and loss only: no balance sheet or cash flow | Debt and cash metrics come from the latest filing that has them, with its date shown |
| Vikas Lifecare, Jul to Sep 2024 | The Apr to Sep column is dated Jul to Sep in the file's own period tag | Use the stated reporting period, not the tag; reject conflicts |
| All three | Amounts are in full rupees although the label says "crores" or "lakhs" | Never multiply by the label; check scale against EPS × shares |
| Shree Cement | Its own filed ratios are 100 times too small (debt/equity 0.0007 against 0.07; interest cover 0.2664 against 26.64) | Never use a filed ratio; always calculate |
| Vikas Lifecare, Apr to Sep 2024 | EPS is +0.02 although the half year was a loss. Both EPS figures equal total comprehensive income / shares, not profit / shares | Check EPS against profit / shares; mark it doubtful |
| All three | No promoter pledge data | Needs the shareholding filing |

### Access problem to settle first

NSE's terms of use forbid "any systematic or automated data collection activities (including scraping, data mining, data extraction and data harvesting)" and using site data for simulation (quoted from search extracts; the outside review also cites clauses 2, 8 and 9 on storing and copying). **Nothing from NSE is downloaded automatically for the analyser. The same terms may also cover the daily price downloader the project already has; the owner decides what to do with it.**

So the plan starts with **files you download by hand** from the filings page. The importer reads a folder. If a licence or paid API comes later, only the fetch step changes.

## 3. How it fits together

```
filings folder ──► parse + check ──► facts table ──► metrics ──► flags ──► company.json ──► report / website
(by hand, or           │             (never edited,                         (one fixed
 licensed API)         └► quarantine  only added to)                         format)
```

- **Facts table:** one row per company, item, period, consolidated or standalone, filing, and **date it became public**. A restated figure is a new row, so past results can be rebuilt as they looked then.
- **`company.json` is the contract with the website.** The website only displays it and never calculates. Any design can be used without touching the maths.

New code: `data/xbrl.py`, `analyser/metrics.py`, `analyser/flags.py`, `report/company.py`, `config/flags.yaml`, all as named in Repo-Plan-v2.0.

## 4. Ratios (revised after the outside review, 23 Dec 2026)

Consolidated figures are used; standalone only when there are none, and labelled. The two are never mixed. Every ratio is calculated by our code from the company's results filing (XBRL); ratios printed in filings are never used.

**Conventions**
- "Average" = opening and closing year-end. Without the opening balance the ratio is "unknown".
- 12-month figures = last full year, or full year + this year so far − same months last year. Never by subtracting EPS.
- Zero or negative denominators give "not meaningful", never a huge number.
- Total profit is paired with cash flow and assets; owners' profit with ROE, P/E and P/B.
- **EBIT\*** = profit before exceptional items and tax + finance cost − other income. The star means *approximate*: filings do not split other income into operating and non-operating.
- Debt here = borrowings. **Lease debt is not in the filing**, so the page says "excludes leases" (for Shree Cement: 0.07 without leases, 0.08 with them).

### Ten headline numbers, in display order

| # | Ratio | Calculation | Data | Ready? |
|---|---|---|---|---|
| 1 | ROCE | EBIT* / average (total equity + debt) | R | Yes |
| 2 | Cash conversion, 3 years | 3 years of operating cash flow / 3 years of total profit | R | Yes |
| 3 | Finance-cost cover | EBIT* / finance cost | R | Yes |
| 4 | Net debt / EBITDA | (debt − cash and cash equivalents) / EBITDA. Other bank deposits may be locked, so they are not deducted | R | Yes |
| 5 | Cash left after capex, interest and leases | operating cash flow − purchases of fixed and intangible assets − interest paid − lease payments; yearly and 3-year sum | R | Yes; new lines added to the parser |
| 6 | EV / EBIT | (market value + debt + minority interest − cash) / EBIT* | R + P | Private use only |
| 7 | EBIT margin | EBIT* / revenue | R | Yes |
| 8 | Revenue growth | against the same quarter last year; 3-year yearly rate | R | Yes |
| 9 | Receivable days | 365 × average receivables / revenue | R | Yes |
| 10 | P/E | price / last full year's EPS, or the last four quarters if the share count was stable | R + P + `actions.csv` | Private use only |

R = results filing with NSE. P = NSE closing price.

**With indianapi.in (`pflab ratios`) five things differ from the table above:**

- **Finance cost** is not given separately, so cover uses interest paid in cash and is labelled approximate.
- **EBIT\*** = operating profit + one-off costs. For Shree Cement it is 1.8% above the filing.
- **Debt includes leases.** Lease *payments* are not given, so "cash left" is before them.
- **Receivables and inventory** come from the March quarter when both ends of the average have it; the yearly page uses a wider definition.
- **Total profit** = owners' profit + minority share. The source's own "after tax" line leaves out joint ventures (NTPC). Its "Revenue" line leaves out part of NTPC's sales, so "TotalRevenue" is used.

Price ratios use the last four quarters when all four are there, otherwise the last full year, and say which. Net debt / EBITDA is also shown less short-term investments, because Shree Cement and others hold large liquid funds.

### Supporting numbers

| Ratio | Calculation | Ready? |
|---|---|---|
| Profit growth | owners' profit; losses are shown in rupees, not as a percentage | Yes |
| EBITDA margin | (EBIT* + depreciation) / revenue; the version including other income is shown beside it | Yes |
| Net margin | total profit / revenue | Yes |
| ROE | owners' profit / average owners' equity | Yes |
| Debt/equity | debt / total equity | Yes |
| Accrual gap | (total profit − operating cash flow) / average assets | Yes |
| Inventory days | 365 × average inventory / **revenue**, labelled "on sales". Cost of sales is not in the filing | Yes |
| Current ratio | current assets / current liabilities | Yes |
| P/B | price / (owners' equity / shares) | Private use only |
| P/E against its own history | percentile over 60 month-ends, at least 36 | Later: needs history |
| Audit opinion, auditor name | as filed | Yes; now read by the parser |
| Promoter holding, pledged and encumbered % | shareholding filing | **No:** not opened yet |
| Payable days, lease debt, supplier finance, big customers, going concern | annual report notes | **No:** typed in by hand, later |

**Removed for now:** Piotroski F and Beneish M. The filing has no gross profit, true overheads or share-issue cash, so we would publish a score that is not the real one.

### Sectors

| Sector | Look at | Careful with |
|---|---|---|
| IT services | margin, receivable days | inventory days are hidden |
| FMCG | margin, inventory and payables | negative working capital is normal |
| Power, infrastructure | debt by project | general debt limits do not fit projects being built |
| Metals, cement | profit over a full cycle | a low P/E at peak profit is not cheap |
| Pharma | inventory, R&D | stock built before a launch |
| Retail, airlines | debt including leases | EBITDA looks better because rent sits below it |

**Banks, NBFCs and insurers stay excluded.** They need their own measures (bad loans, provisions, capital, combined ratio).

## 5. Red flags (revised)

They are in `src/pflab/analyser/flags.toml`, committed **before** the first run (13f4d03, 23 Dec 2026). TOML because Python reads it without a new package. `pflab flags SYMBOL...` applies them. Two kinds, never mixed:

**A. Facts.** Shown as they are.

| Flag | When |
|---|---|
| Profit does not cover finance cost | EBIT* / finance cost below 1 |
| Negative equity | total or owners' equity at or below zero |
| Cash drain | operating cash flow after interest is negative two years running although total profit is positive |
| Modified audit opinion | the filing says so; a missing statement means unknown |
| Auditor resigned early, loan default, going-concern doubt, covenant breach | confirmed disclosure, typed in with its date and source |
| Data problem | the filing contradicts itself; the affected numbers are held back |

**B. Things to look into.** The limits are **untested**. They are shown only on the private site, with that label, until step 8.

| Flag | First limit | Now | Basis |
|---|---|---|---|
| Weak cash conversion | below 0.70 | below 0.80 over 3 years, with profit in at least 2; 0.70 is tested beside it | judgement |
| High accrual gap | above 10% | shown, but raised only together with weak cash conversion | Indian research is mixed |
| Receivable days up | 25% above the 3-year median | **and** at least 10 days more | judgement; stops small numbers raising alarms |
| Inventory days up | 25% above the 3-year median | **and** at least 15 days more | judgement |
| Thin cover | below 2.5 | below 1.5; 2.5 is tested beside it | RBI: non-IT services firms averaged 2.2 in 2025-26, so 2.5 would flag a whole sector's average |
| High debt | above 3× | look into above 3×, high above 4× or with negative EBITDA; not for power projects | judgement |
| Pledged shares | above 25% | show any pledge; look into 25% or more, or a rise of 5 points in a quarter | Indian research links pledging to higher risk; the levels are judgement |

None of these limits is proven. A flag is never a buy or sell signal.

**How they are applied:** changes in days use the yearly accounts page for every year, so one definition is compared with itself. The debt limit is not applied to power companies, nor the inventory limit to software. Audit opinion is known only when we hold the company's yearly filing. Auditor changes, defaults and pledges are not in the data yet, so they always show "unknown".

**First run, 13 companies (23 Dec 2026):** Titan (cash conversion 0.57, net debt 3.55× EBITDA) and Vikas Lifecare (loss before interest, net debt with no EBITDA) were flagged. The other 11 had none. This shows the rules work as written, **not** that they predict anything; that is step 8.

## 6. Website

| Stage | Who sees it | What it shows |
|---|---|---|
| **1. Private** | You, on your machine | Everything, including P/E from NSE prices |
| **2. Public** | Anyone | Only what the rights check allows |

- **Form:** a static site that reads `company.json`: a search box, a company page and a compare page. No server, no login, no database. It can be hosted cheaply and moved easily.
- **Public P/E:** showing exchange prices is likely to need a licence. A way round that needs none of their data: the visitor types the price and the page works out P/E from the filed EPS. That one division is the only sum the website does.
- **SEBI:** the 2014 research analyst rules leave out "statistical summaries of financial data of the companies" from the meaning of a research report. Red-flag labels are closer to an opinion than plain ratios are. Check the current rules, and ask SEBI or a professional, before going public.
- Never on the site: your holdings, tax details or raw filings in bulk.

## 7. Build order

| Step | Build | Done when | Needs from you |
|---|---|---|---|
| **0. Rights** | Record terms in SOURCES.md | NSE and BSE terms read and dated | Read both pages in a browser |
| **1. Parser** | Folder of filings → facts table | The traps in section 2 have tests; bad files are quarantined | Download the filings (below) |
| **2. Hand check** | **Skipped by the owner on 23 Dec 2026** (section 9) | | |
| **3. Metrics: done 23 Dec 2026** | Section 4 | Worked examples calculated by hand pass; look-ahead test passes | |
| **4. Flags: done 23 Dec 2026** | Section 5 | `flags.toml` committed before the first run | Approve the limits |
| **5. Company page: done 23 Dec 2026** (13 companies; figures come from indianapi.in, so they trace to a saved response, not to a filing) | `pflab analyse SYMBOL` → `company.json` and an HTML page | 10 companies render, with every number traceable to a filing | Say what is unclear |
| **6. Private website: done 23 Dec 2026** (one file, `index.html`) | Search, company and compare pages | Reads only `company.json` | Pick the look |
| **7. All Nifty 100 non-financials: done 23 Dec 2026** (77 non-financial members) | Same code, more files | Coverage table with reasons for gaps | Choose hand downloads or a paid API |
| **8. Do the flags work?** | Index against index without flagged names (RQ3) | Result published either way | |
| **9. Public website** | Stage 2 above | Rights and SEBI checks written down | Final decision |

**First batch, 10 companies:** 8 ordinary large companies from different sectors, plus 2 with known accounting trouble so the flags have something to catch. For each: the last 4 March year-end results and the last 5 quarterly results, consolidated, and the latest shareholding filing. That is about 100 files, fewer where a March filing serves as both. Four year-ends are needed because averages and changes use the year before.

Step 8 matters: until it passes, flags are **things to look into**, not proof that a stock will do badly.

## 8. Changes this makes to the frozen design

1. **P/E, P/B, ROE, ROCE and growth** are added. §6.4 lists only red-flag measures. They are for display and never enter the backtest's decisions.
2. **A website** is added. §10 puts "Dashboard" out of scope. The reason is that you now want one; it stays read-only and comes after the numbers are checked.

Main risks: hand downloads become tedious at about 70 companies; older filings may use other formats; history before 2024 may be patchy.

## 9. Checked so far, and what was skipped

| Check | Status |
|---|---|
| Parser tests on invented files | Done, 51 tests |
| Outside review of the parser (Astra, 23 Dec 2026) | 21 new test cases failed on the old parser; all fixed |
| Shree Cement, year to Mar 2026 | 21 of 21 figures match those Astra took from the annual report; the report itself was not opened by us |
| Real filings: Shree Cement, India Glycols, Vikas Lifecare | Read; totals add up inside each file |
| Real NBFC filing | Refused, as intended |
| The other companies against their annual reports | **Skipped** by the owner on 23 Dec 2026 |

Until that last check is done, the company page says: "Figures are read from the company's filing and have not been compared with its annual report."

## 10. Outside review: what was not taken up

Kept for later, because no failure has been seen that needs it, or because the frozen design rules it out:

- A full XBRL validator, and a stored history of every download, receipt and withdrawal. Files are few and added by hand.
- Exact decimal storage. Ordinary numbers are exact to the rupee up to about Rs 900 lakh crore.
- Refusing every date taken from a file name. The name is the only date we have; dates that are guessed are marked, and backtests must leave them out.
- Two different companies using the same symbol. Not checked yet.
- The full test design for red flags (outcomes, base rates, separate time periods). It is the starting point for step 8.
