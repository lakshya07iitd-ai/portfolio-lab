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

**Prices, marks, overviews and rivals, same day.** Asked for by the owner after looking at the site.
- *Prices.* Five years of weekly closes from indianapi.in, adjusted for splits. yfinance was suggested; it is unofficial and Yahoo is not reachable here, and this source was already in use. One credit a company.
- *Buy / Hold / Sell (`mark.py`).* This relaxes "no stock tips" for the owner's private use only. The rule was committed (367ac5e) before it was tested: above the 200-day average with no business flag is Buy, below it with one is Sell, the rest is Hold. **Tested on about 100 companies, Dec 2021 to Dec 2026, the price half shows no edge:** shares above their average beat those below by -0.8% over 13 weeks (standard error 0.9%, 16 periods), +0.1% over 26 weeks (1.9%, 7) and +1.0% over 52 weeks (5.7%, 3). Today's companies were used, so failed ones are missing. The flag half cannot be tested without filing dates. The site says so beside every mark. Do not tune the rule until it looks good.
- *Rivals (`rivals.toml`, `rivals.py`).* The frozen pipeline had no such step. Groups are made by hand from what companies sell, because the source's industry labels are rough. Each figure is set against the median of the rivals without the company itself, so one odd rival matters less. Studies find that industry alone gives the least accurate valuation peers (Bhojraj and Lee 2002; Knudsen, Kold and Plenborg 2017), so P/E is shown as higher or lower, never as cheap or dear. 29 rivals outside the index were added.
- *For hedging:* the page shows how closely weekly prices moved together, and the three shares that moved least alike. Pairs trading (Gatev, Goetzmann and Rouwenhorst 2006) needs short selling, which the cash market does not allow overnight, so it is not built.
- *Overviews (`about.toml`).* Written by an AI and labelled so. They feed no number, flag or mark. "Where it looks weak now" is built by code from the figures.

**Competitor finder, same day (`finder.py`, `pflab rivals SYMBOL`).** The owner asked for a general way to find 2-3 competitors of any company; the hand-made groups cover only companies already sorted.
- *Method.* Four clues added with fixed weights: shared rare words in the business descriptions (the idea of Hoberg and Phillips), weekly prices moving together after the market is taken out, the source's own peer list, and its industry label. Below a score of 0.28 nothing is suggested, because picks under that were right only about a quarter of the time.
- *Against the hand-made groups* (101 companies): the top three hold 83% of the rivals they could. In the first experiment, one clue alone reached 58% (peer list), 63% (text), 65% (price) or 67% (label), and random picks 3%. Fitted weights reached 82% on groups held out, against 80% for a plain sum, so nothing is fitted. Halving or doubling any one weight moves the result by about 2 points. The weights and the cut-off were chosen with these groups in view, so this figure flatters the method.
- *Fresh test.* 14 more companies were picked and their expected groups written down (`docs/design/finder-fresh-test.txt`, 33f16d8) before they were fetched. Of 23 rivals suggested, 20 were right. 8 of 12 had the right first pick; AUROPHARMA, ABFRL and BLUESTARCO got no suggestion; MRPL got two oil producers, one of them its owner. The two with no saved rival got none. Nothing was tuned on this. One word-trimming slip ("process" became "proces") was fixed later and changed no pick. The sample is small, and the answer key is our own judgement.
- *Limits.* It can only suggest saved companies, so `--wider` fetches up to three of the source's own peers. It cannot see unlisted rivals, divisions inside big groups, or who owns whom beyond a shared first name. Groups made by hand always win over it.

**Sixteen mid-size companies finished, and a faster rebuild, same day.** Asked for by the owner.
- *Content.* The 16 companies added with the finder now have an overview and a hand-made rival group. Voltas, Lux and Aditya Birla Lifestyle were added so that Blue Star, Page and Aditya Birla Fashion have a direct rival. "Supermarkets and fashion stores" is now two groups. News searches corrected the source on Aditya Birla Fashion (Madura left in May 2025) and added Jubilant's Dunkin' exit, the Devyani and Sapphire merger, and GRSE's corvette order.
- *Speed, 125 companies on 4 cores.* Rebuild 12.1 s to 6.9 s. Ratios are worked out once per company instead of twice, yearly rows are read as tuples, the filings table is read once, and dates are formatted together. All 125 JSON and HTML files were the same before and after. Downloads run four at a time: six requests took 2.9 s against 8.4 s one by one. What is left is spread thin, so no caching or extra processes were added.
- *Marks.* When more checks are missing than the three this source never has, the mark now says how many. Eight companies are affected; three of them are marked Buy. The rule itself did not change, and neither did any mark.
- *Wording.* Data warnings and missing-data notes are now plain sentences.
