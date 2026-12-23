# Data sources and terms

| Source | URL | Use | Rate | Terms reviewed? |
|---|---|---|---|---|
| mfapi.in | https://api.mfapi.in | Fund/ETF NAV history (AMFI data) | cached, one fetch per scheme | Not yet |
| NSE archives | https://nsearchives.nseindia.com | Daily equity bhavcopy | about 1 request/s, cached, resumable | **Problem:** NSE's terms forbid automated collection and use for simulation (search extracts, 23 Dec 2026). Owner to decide before the next run |
| niftyindices | https://www.niftyindices.com (via jugaad-data) | Index and TRI history | cached | **Not yet** |
| marketcalls/india-index-pit-universe | https://github.com/marketcalls/india-index-pit-universe (commit 10bd1e2, fetched via raw.githubusercontent.com) | Point-in-time Nifty 100 membership (month-end snapshots) | 3 files, cached | MIT licence (copy cached with the data). Independent reconstruction, not official NSE data |
| `src/pflab/data/actions.csv` | news and data sites named row by row; a few NSE circulars | Facts about splits, bonuses, mergers and demergers | typed in by hand | Facts only, no bulk data. Mostly read through search extracts, so **not checked against exchange notices** |
| Company results (XBRL) filed with NSE | https://nsearchives.nseindia.com/corporate/xbrl/ | Company analyser facts | downloaded by hand; 4 sample files were opened on 23 Dec 2026 to build the parser | NSE's terms forbid automated collection and restrict storing and republishing (search extracts and outside review, 23 Dec 2026). By hand only; whether hand downloads are covered is unclear |
| indianapi.in | https://stock.indianapi.in | Company accounts and latest price for `pflab ratios` | 1 request per company, saved; free plan has 500 credits | Read 23 Dec 2026 (terms updated 22 Jun 2026): "any purpose, commercial or non-commercial"; no warranty. **Origin of the data and any exchange licence are not stated: private use until the provider confirms** |

Raw data stays in `data/` (git-ignored) and is never redistributed.
