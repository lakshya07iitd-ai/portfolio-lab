# Data sources and terms

| Source | URL | Use | Rate | Terms reviewed? |
|---|---|---|---|---|
| mfapi.in | https://api.mfapi.in | Fund/ETF NAV history (AMFI data) | cached, one fetch per scheme | Not yet |
| NSE archives | https://nsearchives.nseindia.com | Daily equity bhavcopy | about 1 request/s, cached, resumable | **Not yet: personal research only** |
| niftyindices | https://www.niftyindices.com (via jugaad-data) | Index and TRI history | cached | **Not yet** |
| marketcalls/india-index-pit-universe | https://github.com/marketcalls/india-index-pit-universe (commit 10bd1e2, fetched via raw.githubusercontent.com) | Point-in-time Nifty 100 membership (month-end snapshots) | 3 files, cached | MIT licence (copy cached with the data). Independent reconstruction, not official NSE data |

Raw data stays in `data/` (git-ignored) and is never redistributed.
