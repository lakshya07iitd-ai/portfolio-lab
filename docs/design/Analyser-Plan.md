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

### What three real filings showed (opened 23 Dec 2026)

| Filing | Finding | What the parser must do |
|---|---|---|
| Shree Cement, year to Mar 2026 | Has profit and loss, balance sheet, cash flow, debt, receivables, inventory, auditor name | Enough for most metrics |
| India Glycols, Apr to Jun 2025 | Profit and loss only: no balance sheet or cash flow | Debt and cash metrics come from the latest filing that has them, with its date shown |
| Vikas Lifecare, Jul to Sep 2024 | The Apr to Sep column is dated Jul to Sep in the file's own period tag | Use the stated reporting period, not the tag; reject conflicts |
| All three | Amounts are in full rupees although the label says "crores" or "lakhs" | Never multiply by the label; check scale against EPS × shares |
| Shree Cement | Its own filed ratios are 100 times too small (debt/equity 0.0007; its figures give 0.07) | Never use a filed ratio; always calculate |
| Vikas Lifecare, Apr to Sep 2024 | EPS is +0.02 although the half year was a loss | Check EPS against profit / shares; mark it doubtful |
| All three | No promoter pledge data | Needs the shareholding filing |

### Access problem to settle first

Search results say NSE's terms of use forbid automated collection and republishing without written permission. The page itself did not load, so **read it in a browser before anything is automated**. This also matters for the daily price downloader the project already has.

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

## 4. Metrics

Consolidated figures are used; standalone only when there are none, and labelled.

| Group | Metric | Formula |
|---|---|---|
| Profit | Revenue and profit growth | against the same quarter last year; 3-year yearly rate |
| | EBITDA margin, net margin | EBITDA = profit before tax and exceptional items + finance cost + depreciation − other income |
| Returns | ROE, ROCE | owners' profit / average owners' equity; EBIT / average (equity + debt) |
| Debt | Debt/equity, net debt/EBITDA, interest cover | net debt = borrowings − cash and bank balances; cover = EBIT / finance cost |
| Cash | 3-year operating cash flow / profit; free cash flow | sums over 3 years; operating cash flow − capital spending |
| | Accruals / assets | (profit − operating cash flow) / average assets |
| Working capital | Receivable days, inventory days | change against the 3-year median |
| Valuation | P/E, P/B | price / last four quarters' EPS, adjusted for splits and bonuses; losses show "not meaningful" |
| | P/E against its own history | percentile, only once enough history is loaded |
| Ownership | Promoter holding, pledged % | latest filing and change |
| Summary | Piotroski F, Beneish M | shown for information |

### Where each ratio's inputs come from

R = the company's results filing with NSE (XBRL). S = its shareholding filing. P = NSE daily closing price. Every ratio is calculated by our code; ratios printed in filings are never used.

| Ratio | Calculation | Filing lines used | Source | Input ready? |
|---|---|---|---|---|
| Revenue growth | this period / same period last year − 1 | RevenueFromOperations | R | Yes |
| Profit growth | same, on owners' profit | ProfitOrLossAttributableToOwnersOfParent | R | Yes |
| EBITDA | profit before exceptional items and tax + finance cost + depreciation − other income | ProfitBeforeExceptionalItemsAndTax, FinanceCosts, DepreciationDepletionAndAmortisationExpense, OtherIncome | R | Yes |
| EBITDA margin, net margin | EBITDA / revenue; total profit / revenue | the above, ProfitLossForPeriod | R | Yes |
| EBIT | EBITDA − depreciation | the above | R | Yes |
| ROE | owners' profit / average owners' equity | EquityAttributableToOwnersOfParent | R, year-end | Yes |
| ROCE | EBIT / average (total equity + borrowings) | Equity, BorrowingsNoncurrent, BorrowingsCurrent | R, year-end | Yes |
| Debt/equity | borrowings / total equity | same | R, latest balance sheet | Yes |
| Net debt/EBITDA | (borrowings − cash − bank balances) / last-12-month EBITDA | CashAndCashEquivalents, BankBalanceOtherThanCashAndCashEquivalents | R | Yes |
| Interest cover | EBIT / finance cost | FinanceCosts | R | Yes |
| Cash flow / profit | 3 years of operating cash flow / 3 years of total profit | CashFlowsFromUsedInOperatingActivities, ProfitLossForPeriod | R, full year | Yes |
| Free cash flow | operating cash flow − purchases of fixed and intangible assets | PurchaseOfPropertyPlantAndEquipment…, PurchaseOfIntangibleAssets… | R, full year | Yes |
| Accruals | (total profit − operating cash flow) / average assets | Assets | R, full year | Yes |
| Receivable days | receivables / revenue × 365 | TradeReceivablesCurrent, TradeReceivablesNoncurrent | R, year-end | Yes |
| Inventory days | inventory / cost of goods sold × 365 | Inventories, CostOfMaterialsConsumed, PurchasesOfStockInTrade, ChangesInInventories… | R, year-end | Yes |
| P/E | price / last four quarters' EPS, adjusted for splits and bonuses | BasicEarningsLossPerShareFromContinuingAndDiscontinuedOperations | R + P + `actions.csv` | Yes, private use only |
| P/B | price / (owners' equity / shares) | EquityAttributableToOwnersOfParent, PaidUpValueOfEquityShareCapital, FaceValueOfEquityShareCapital | R + P + `actions.csv` | Yes, private use only |
| Piotroski F | the usual 9 yes/no tests | profit, cash flow, assets, borrowings, current assets and liabilities, share capital, gross margin, revenue | R, 3 year-ends | Yes |
| Beneish M | the usual 8-part formula | receivables, revenue, gross margin, assets, depreciation, overheads, borrowings, cash flow | R, 2 year-ends | Yes; "overheads" = employee cost + other expenses, an approximation |
| Promoter holding, pledged % | as filed | not opened yet | S | **No** |
| Auditor name and opinion | as filed | AuditorsFirmName, DeclarationOfUnmodifiedOpinion… | R | **No:** seen in the file, but the parser does not read it yet |
| Auditor resignation | event | company announcement | typed in by hand | **No** |

"Ready" means the parser already collects the input. **No ratio is calculated yet;** that is step 3.

**Banks, NBFCs and insurers are excluded at first.** Debt, EBITDA and working capital mean something different for them. They show "not supported yet"; bank measures (NPA, NIM, capital ratio) would be a later module.

## 5. Red-flag limits

They go into `config/flags.yaml` and are committed **before** the first run. These are starting proposals based on judgement, not tested results:

| Flag | Raise when |
|---|---|
| Profit not becoming cash | 3-year operating cash flow / profit below 0.7 |
| High accruals | above 10% of assets |
| Receivable or inventory days jumping | more than 25% above the 3-year median |
| Weak interest cover | below 2.5 |
| High debt | net debt / EBITDA above 3, or EBITDA negative with net debt |
| Pledged promoter shares | above 25% of promoter holding |
| Auditor | resigned mid-term, or opinion modified |
| Piotroski F | 3 or lower |
| Beneish M | above −1.78 |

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
| **3. Metrics** | Section 4 | Worked examples calculated by hand pass; look-ahead test passes | |
| **4. Flags** | Section 5 | `flags.yaml` committed before the first run | Approve the limits |
| **5. Company page** | `pflab analyse SYMBOL` → `company.json` and an HTML page | 10 companies render, with every number traceable to a filing | Say what is unclear |
| **6. Private website** | Search, company and compare pages | Reads only `company.json` | Pick the look |
| **7. All Nifty 100 non-financials** | Same code, more files | Coverage table with reasons for gaps | Choose hand downloads or a paid API |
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
| Parser tests on invented files | Done, 27 tests |
| Real filings: Shree Cement, India Glycols, Vikas Lifecare | Read; totals add up inside each file |
| Real NBFC filing | Refused, as intended |
| 3 companies against their annual reports | **Skipped** by the owner on 23 Dec 2026 |

Until that last check is done, the company page says: "Figures are read from the company's filing and have not been compared with its annual report."
