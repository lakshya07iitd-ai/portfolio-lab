# How to download company results

The analyser reads result files (XBRL, ending in `.xml`) that you download yourself. Read NSE's terms of use first.

## Start with 3 companies

These are test companies from different sectors, not suggestions to buy: **SHREECEM**, **TCS**, **MARUTI**. Their numbers get compared with the annual reports.

Get these 8 **consolidated** results for each, 24 files in all:

| Results for the period ending | NSE page |
|---|---|
| Mar 2023, Mar 2024 | [Financial Results](https://www.nseindia.com/companies-listing/corporate-filings-financial-results) |
| Mar 2025, Sep 2025, Dec 2025, Mar 2026, Jun 2026, Sep 2026 | [Integrated Filing, Financials](https://www.nseindia.com/companies-listing/corporate-integrated-filing) |

March files hold the full year and the last quarter together.

## Steps

1. Search the company on the NSE page and pick the row for the period, marked consolidated.
2. Open the XBRL link and save the file as `.xml`.
3. **Keep the original file name.** It holds the filing date, which decides when the numbers may be used.
4. Put all the files in one folder. Zip files are fine too.

```bash
uv run pflab import-filings ~/Downloads/filings
```

```bash
uv run pflab facts SHREECEM
```

The first command lists every file it refused and why. Files are copied to `$PFLAB_HOME/filings` and never go to Git.

## Later: the other 7

- HINDUNILVR, SUNPHARMA, NTPC, TATASTEEL and BHARTIARTL: the same 8 files each.
- Two companies SEBI has acted against, to see whether the flags notice anything: Brightcom Group (its final order covers accounts for 2014-15 to 2019-20) and Gensol Engineering (2025 orders on alleged diversion of funds). Take the March results up to those dates.
