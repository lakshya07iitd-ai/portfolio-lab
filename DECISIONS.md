# Decisions

Each change to the frozen design answers the ten questions in `docs/design/Architecture-Freeze.md`.

## 23 Dec 2026: company analyser, display metrics and a website

**Approved by the owner** with the plan in `docs/design/Analyser-Plan.md`. The gate for starting Version B (A3, the replication check) passed on 22 Dec 2026 after the Version A.1 repairs.

1. **Motive.** The owner wants to look at one company's profit, debt, cash and P/E in one place. Four real filings were opened on 23 Dec 2026 to see what official data holds.
2. **Which question.** RQ3 for the flags. P/E, P/B, ROE, ROCE and growth are for display only.
3. **What breaks without it.** There is no fact table, so B2 cannot start.
4. **Smallest version.** Hand-downloaded filings → facts → metrics → `company.json` → static page. Non-financial companies only.
5. **Hours.** The roadmap's 10 / 25 / 50 for B1 and 8 / 15 / 25 for B2. The website and upkeep are not estimated.
6. **New parts.** Package `analyser/` (already in the frozen plan), one fact table, a static site. No new dependency: the XML is read with Python's standard library.
7. **Library instead?** Arelle is a full XBRL validator. It is far larger than needed: these files use a flat list of tags.
8. **Acceptance test.** Three companies match their annual reports on 12 figures each. *Skipped by the owner on 23 Dec 2026; the company page must say so (plan, section 9).*
9. **Paid for by.** B3 and B4 (sentiment, event study) wait until this is done.
10. **Frozen parameter changed after seeing results?** No. Two scope lines change: §6.4 gains display metrics, and "Dashboard" in §10 is allowed as a read-only site.

Test files may include one or two companies outside Nifty 100, only to check that the flags catch known problems. They never enter a backtest.

**Revised the same day after the outside review.** Ratios and red-flag limits changed before any was calculated, so no result was seen first. Piotroski F and Beneish M (in frozen §6.4) are postponed: the filings lack the inputs. Reasons are in the plan, sections 4, 5 and 10.

**Data source, same day.** The owner chose indianapi.in with a free key. Reason: NSE's terms forbid automated collection, and hand downloads do not scale. It was compared with the three filings already read (plan, section 2) before use. The red-flag limits in plan section 5 were committed before any ratio was calculated and stay as they are.

**Red flags, same day.** Limits were committed (13f4d03) before the flag code was written or run. The file is `flags.toml` inside the package, not `config/flags.yaml`: reading YAML would need a new dependency.

**Nifty 100 coverage, same day.** 77 non-financial members of 2 Dec 2026 (list: marketcalls/india-index-pit-universe, already used by the backtest) were fetched for 67 credits; the 23 financial companies were left out. Reading the results showed four ways a correct-looking number misled, so the display changed. No red-flag limit changed.
- *Price ratios held back when the price is over 20% outside its own 52-week range.* Bosch showed P/E 3.5 on the day of its 1-to-20 split and bonus, because the source had updated the price but not the share count.
- *P/E is "not meaningful" when the profit exists only because of one-off gains.* Vodafone Idea showed P/E 3.2 from a Rs 57,491 crore gain. One-offs above 20% of profit are explained in a note. That 20% is a display choice, not a tested limit.
- *`companies.toml` names groups that own a lender and companies that were split up.* It adds sentences and changes no number or flag result. It is kept by hand and is surely incomplete.
- *A quarter listed twice with the same figures is used once.* Siemens changed its year-end.
