# Architecture Freeze — portfolio-lab v2.0

**Frozen:** 21 Dec 2026.

**Frozen documents:**
- Final-Pipeline-v2.0.md
- Repo-Plan-v2.0.md
- Build-Roadmap.md

This was the last unrestricted AI architecture review. From now on, reviews must be grounded in **working code, actual datasets, measured performance or observed failures**.

## What is frozen

- **Scope:** Version A (RQ1–RQ2). Version B (RQ3–RQ4) is already designed and starts only after A3 passes.
- **Shape:** 4 packages (data, signals, sim, report) + 4 modules (config, cli, universe, portfolio). Version B adds analyser/ and sentiment/.
- **Abstractions (2):** `asof(table, t)` as the only reader; strategy as `targets(t, cfg)`.
- **Data rules:** raw is immutable by download date; `available_at` on every row; derived data is never cached; conservative lags where timestamps are missing (prices +3h, quarterly +60d, annual +90d).
- **Providers:** A = AMFI, niftyindices, NSE archives, RBI/FBIL, plus manual files. B adds XBRL/filings, announcements, GDELT, one broker, and the positioning reports.
- **Runtime dependencies:** A = pandas, numpy, pyarrow, duckdb, pyyaml, typer, matplotlib, requests.
- **Parameters:**
  - 30 names; 252-session volatility; top-60 retention
  - V (inverse-vol, 6% cap) and E (equal) weighting
  - quarterly rebalance; 1% band
  - 100 placebos; window from 1 Jan 2019
  - falsification set and decision rule as in Pipeline §7–8

## The 10 questions

Every change answers all ten in `DECISIONS.md` before any code is written:

1. Which **observed** failure, measurement or dataset motivates it?
2. Which RQ or decision does it serve?
3. What breaks without it? Name the test or report line.
4. What is the smallest version?
5. Build hours, and maintenance hours per month?
6. Does it add a dependency, provider, package, abstraction or table?
7. Can a mature library do it instead?
8. Which acceptance test shows it worked?
9. What is deleted or deferred to pay for it?
10. Does it change a frozen parameter after results were seen? If yes, it is logged as a new trial.

## Rules

| Area | Rule |
|---|---|
| **Dependencies** | Add one only to replace ≥50 lines of our code or a hard-to-get-right algorithm (e.g. CPCV, FinBERT). Never for convenience. Prefer permissive licences; a GPL dependency needs a note. |
| **Abstractions** | No new class hierarchy, protocol or registry until **three** concrete uses exist in the code. |
| **Providers** | At most one provider per data type. A second is allowed only as a *cross-check* with a written reconciliation result. Terms go into `SOURCES.md` before the first fetch. No scraping of sites whose terms prohibit it. |
| **Packages** | A new sub-package needs an RQ. A Version B package can't be created before A3 passes. |
| **ML / LLMs** | Allowed only as a baseline compared against a simpler one (keywords, rules) on a time-split test. Never in the decision path. No model download in CI. |
| **Strategies** | A new variant needs its parameters committed and tagged before its first run, and it is counted in `trials.csv`. Reports show the variant count. More than 8 variants requires DSR/PBO (via skfolio) before any claim. |
| **Universe** | No expansion beyond Nifty 100 (and Nifty 200 for Quality) until RQ1 passes and a change request shows why. Small-caps are out of scope. |
| **Retiring experiments** | An experiment with no report update in 8 weeks is moved to `notebooks/archive/` with a two-line note. Its code leaves `src/` if nothing imports it. |
| **Real money** | Changes only through a dated `decision-log.md` entry citing a specific report. No automated orders, ever. |
| **Ending reviews** | An AI review is requested only at a milestone boundary (A3, A5, B2, B4). It must be given the code, the report and `trials.csv`. Its suggestions enter as change requests through the 10 questions. **Suggestions that cite no observed failure or measurement are logged and not acted on.** |

## When to unfreeze

The architecture may be reopened, through a single DECISIONS.md entry, only if one of these happens:

1. A3 fails in a way the fallback cannot fix.
2. A milestone exceeds twice its realistic hours.
3. A data source becomes unavailable or its terms forbid our use.
4. A Version B result is positive out of sample and Version C is being considered.
