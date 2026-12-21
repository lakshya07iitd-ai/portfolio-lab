# Final Pipeline v2.0 — portfolio-lab

Status: **FROZEN 21 Dec 2026.** This document stands alone; it does not depend on v1.0 or v1.1.

Changes to it follow `Architecture-Freeze.md`. Facts tagged [Prior] or [Search] were not re-verified on the freeze date; re-check them before they enter config files.

---

## 1 · Purpose

The user is a student investing their own INR money as an Indian resident, with roughly 7–14 hours a week. The project has two goals:

1. **Decide** where that money goes. The choice is among:
   - a plain Nifty 50 index fund
   - a factor fund (Nifty100 Low Volatility 30, Nifty200 Quality 30)
   - a 70/30 equity/liquid mix
   - a DIY low-volatility stock portfolio
2. **Research** whether a point-in-time finance analyser and disclosure sentiment add anything to a low-volatility portfolio after Indian costs and taxes.

This is the original vision (analyser + sentiment + portfolio), built in the order that makes each layer testable.

## 2 · Research questions

| ID | Question | Version | Honest limit |
|---|---|---|---|
| RQ1 | Can a free-data reconstruction of Nifty100 LowVol30 track its official TRI closely enough to trust the data? | A | Weighting formula partly assumed (§6.2) |
| RQ2 | After STT, stamp, DP, GST and STCG/LTCG, does DIY LowVol30 beat holding the LowVol30 ETF, the Nifty 50 index fund, Quality 30 or 70/30? | A | About 8 years of common history. No significance claims are possible (IR 0.5 needs about 16 years for t ≈ 2). |
| RQ3 | Does excluding names with point-in-time red flags (accruals, cash conversion, pledges, auditor events) change the drawdown or return of the low-vol book? | B | Non-financials only. Small sample of events. |
| RQ4 | Do exchange disclosures classified negative and material precede abnormal returns or drawdowns in index names? | B | One rater; about 300 labels |

## 3 · Non-negotiables

1. **Point-in-time.** Every row has `available_at`. All reads go through `asof(t)`. Derived values are recomputed, never cached.
2. **Raw is immutable.** It is append-only by download date and never edited.
3. **Costs and taxes** are applied per lot with dated rules. Comparison is always on after-tax wealth, both pre- and post-liquidation.
4. **Controls are investable**: actual fund NAVs, not indices.
5. **Every run is a trial.** The trial count is shown in every report.
6. **Fail loudly.** A missing corporate-action ratio, a schema change or a missing cost-basis split stops the run. Nothing is silently dropped.
7. **No licensed or personal data in Git.** Data lives in `PFLAB_HOME`. Terms are recorded in `SOURCES.md`.
8. **No automated trading.** Outputs are reports. The human places any real order.

## 4 · Data sources

### Version A (Scenario A, free)

| Source | Use | Access | Rights status |
|---|---|---|---|
| AMFI NAV history | Fund controls (Nifty 50 index fund direct-growth, ICICI LowVol30 ETF, SBI or ABSL Quality 30 ETF, a liquid fund direct-growth) | Download | Public; terms to record |
| niftyindices.com index/TRI history | Replication target, TRI benchmarks | Download, rate-limited | **Unverified**: record terms before use |
| NSE equity bhavcopy (daily EOD) | Prices, traded value, sessions | Archive download, rate-limited | **Unverified**: record terms; personal research only |
| NSE corporate actions + company notices | Splits, bonus, dividends, demergers | CSV + manual entry for complex events | Public disclosures |
| NSE index-change press releases + monthly factsheets | Nifty 100 / LowVol30 membership history | Manual compilation | Public |
| RBI/FBIL T-bill yields | Cash rate (diagnostic only; the liquid fund NAV is the investable cash) | Download | Public |

### Version B (adds)

| Source | Use | Rights status |
|---|---|---|
| NSE/BSE XBRL financial results | Analyser facts | Public filings |
| Shareholding pattern filings | Promoter pledge % | Public filings |
| NSE/BSE corporate announcements (RSS + archive) | Disclosure events | Public |
| NSDL FPI, NSE participant OI, India VIX, delivery % | Positioning panel (descriptive) | Public; terms to record |
| GDELT | News coverage/tone (forward + history) | Open |
| One broker API (Angel, Upstox or Fyers) | Price cross-check; forward paper record | Account terms |

**Excluded:**
- X (paid)
- Reddit (approval required)
- Telegram (terms prohibit scraping)
- Moneycontrol boards
- Screener exports as decision inputs. They are not point-in-time; exploration only.

## 5 · Pipeline stages

The **Milestones** column uses the IDs defined in Build-Roadmap.md (A0–A5, B1–B4).

| Stage | Purpose | Inputs | Processing | Output | Validation | Failure behaviour | Repo location | Milestone |
|---|---|---|---|---|---|---|---|---|
| **S0 Config** | Freeze study parameters, costs and taxes | `config/study.yaml`, `costs.yaml`, `tax.yaml` | Load YAML into dataclasses; pick dated rule by trade date | Config objects | Schema check; every rule has `effective_from`; no overlapping dates | Stop with field name | `src/pflab/config.py` | A0 |
| **S1 Fetch** | Get raw files | Source URLs, date range | Rate-limited download; skip dates already present; write to `raw/<src>/<download_date>/` | Raw files | Non-empty, expected content type | Retry 3×, then record the gap in `gaps.csv` and continue other dates | `src/pflab/data/fetch.py` | A0–A2 |
| **S2 Parse** | Raw → typed tables | Raw files | Per-source parser; newest download per natural key wins; keep `source_file` | `PFLAB_HOME/tables/*.parquet` | Column set + dtypes per source; key uniqueness; price > 0; volume ≥ 0 | Schema mismatch: move the file to `raw/_quarantine/`, exit non-zero, leave tables untouched | `src/pflab/data/parse.py`, `validate.py` | A0–A2 |
| **S3 Sessions** | Trading calendar | Bhavcopy dates | Session = a date with a bhavcopy | `sessions.parquet` | Count per year within expected range; no weekend sessions unless circular-listed | Warn on anomaly | `src/pflab/data/parse.py` | A2 |
| **S4 Actions** | Corporate-action table | NSE actions CSV, manual `actions_manual.csv` | Normalise to (isin, ex_date, type, ratio, cash, basis_split_pct, available_at) | `actions.parquet` | Ratio > 0; demerger has basis_split_pct; ex_date is a session | Missing ratio or basis split for a held name: **stop** with ISIN and date | `src/pflab/data/actions.py` | A2 |
| **S5 Returns** | Total-return series | prices, actions | Raw close + dividends + split/bonus ratios → daily total return per ISIN | Computed on demand (not stored) | Invariant: wealth conserved across splits and bonuses (Hypothesis) | Stop on a non-positive price | `src/pflab/data/returns.py` | A2 |
| **S6 Membership** | Index universe as of t | Compiled `membership.csv` (index, isin, effective_date, announced_date) | U1: Nifty 100 members effective ≤ t **and** announced ≤ t. U2 (fallback): top 100 by 252-session median traded value | `universe(t)` function | Count = 100 (U1) for each quarter; spot-check against monthly factsheets | Gap in membership: switch to U2 for that quarter and flag it in the report | `src/pflab/universe.py` | A3 |
| **S7 PIT access** | The only reader | Tables | `asof(table, t)`: rows with `available_at ≤ t`, latest per key | DataFrames | Poisoning tests (§9) | — | `src/pflab/data/asof.py` | A1 |
| **S8 Signal: low-vol** | Rank by volatility | `asof` returns, `universe(t)`, F&O-eligibility list (if compiled; else ignored, noted) | 252-session std dev of daily log returns; rank ascending; retain existing members ranked ≤ 60; fill to 30 | Selected 30 ISINs + σ | Exactly 30 selected; no name outside the universe | Fewer than 252 sessions of history: ineligible | `src/pflab/signals/lowvol.py` | A3 |
| **S9 Portfolio** | Target weights | Selection, σ, study.yaml | Variant V (index-style): w ∝ 1/σ, issuer cap 6%, redistribute excess. Variant E: equal 1/30. | Targets per rebalance | Weights sum to 1 ± 1e-9; caps respected | Infeasible cap: stop | `src/pflab/portfolio.py` | A3 |
| **S10 Replication check** | Validate data (RQ1) | Daily book returns of Variant V with zero costs; official LowVol30 TRI | Tracking error (annualised std of the daily difference), tracking difference, correlation, rolling 63-session tracking error | `report/replication.md` + chart | **Acceptance: annual tracking error ≤ 3% and |tracking difference| ≤ 1.5%/yr over 2019–2026** (declared engineering targets, not evidence-based). Spikes > 5× median are listed with dates. | Above target: list the worst 10 days → check actions/membership; do not proceed to S11 claims until fixed or the fallback is noted | `src/pflab/report/replication.py` | A3 |
| **S11 Simulate** | DIY execution with Indian frictions | Targets, prices, costs.yaml, tax.yaml, cash-flow schedule | Rebalance at the close of the first session after each index review effective date (or the last session of Mar/Jun/Sep/Dec if not compiled). 1% no-trade band. Whole shares; leftover cash in the liquid fund. Costs per trade. FIFO lots. Realised gains taxed per lot at the dated rate. LTCG exemption per FY. 4% cess. Tax paid from the portfolio on 31 Mar of each FY (simplification). | `ledger.parquet` (trades, lots, cash, tax) | Hypothesis invariants: cash + market value + cumulative costs + cumulative tax reconcile to contributions + PnL within ₹1; lots never negative; FIFO order. Golden tax cases. | Suspended or no-price name: order carried to the next session and logged | `src/pflab/sim/` | A4 |
| **S12 Controls** | Investable alternatives | AMFI NAVs, cash-flow schedule | Same ₹ and dates; buy at NAV + stamp duty 0.005%; no interim tax; liquidation at end with LTCG/STCG; 70/30 rebalanced annually (taxed) | Control wealth series | NAV gaps ≤ 3 sessions filled forward and counted | Missing fund for the window: window starts later; stated | `src/pflab/sim/controls.py` | A0 |
| **S13 Placebos** | Where does the rule sit vs chance? | `universe(t)`, seeds 1–100 | 100 random 30-name books from the same asof universe, same rebalance dates, same cost/tax sim, equal weight | Placebo wealth distribution | Seeds logged; deterministic | — | `src/pflab/sim/placebo.py` | A5 |
| **S14 Evaluate** | Compare (RQ2) | All wealth series | CAGR, vol, max drawdown, after-tax wealth pre/post liquidation, turnover, cost and tax drag, block-bootstrap 90% CI of the annualised difference vs each control (block 63; sensitivity 21/126), placebo percentile | `report/comparison.md` + charts | Every number reproduced from the ledger; trial count shown | — | `src/pflab/report/` | A5 |
| **S15 Decide** | Personal decision rule | S14 report | Rule in §7 | One-paragraph decision + date | Human review | — | `docs/decision-log.md` | A5 |
| **S16 Trial log** | Count every run | Run metadata | Append git SHA, config hash, variant, date to `trials.csv` | trials.csv | — | — | `src/pflab/cli.py` | A0 |
| **B1 Filings** | PIT facts | XBRL filings for non-financial names ever in U1 | Parse ~20 tags (revenue, PAT, CFO, receivables, inventory, total assets, debt, cash, interest, EBITDA proxy); `available_at` = exchange timestamp, else period end + 60d (quarterly) / + 90d (annual). Restatement = new row. | `facts.parquet` | Unit and scale (lakh/crore) check; standalone vs consolidated declared; values for the same period from two filings flagged as restatement | Unparseable filing: quarantine, analyser marks that issuer-quarter missing | `src/pflab/data/xbrl.py` | B1 |
| **B2 Analyser** | Red flags | `asof` facts, shareholding, manual auditor-event list | Metrics in §6.4; flags = threshold breaches declared before running | `flags(t)` function | Golden cases on 3 hand-checked companies | Missing data: flag = unknown (never "clean") | `src/pflab/analyser/` | B2 |
| **B3 Counterfactual** | RQ3 | S9 targets, flags | Book minus flagged names (weights renormalised); per-flag and combined; name-level attribution of each difference | `report/counterfactual.md` | Excluded names listed with evidence and `available_at` | — | `src/pflab/report/counterfactual.py` | B2 |
| **B4 Announcements** | Disclosure events | Exchange announcements | Store text + timestamp; dedupe by (issuer, subject, 24h); map to ISIN | `events.parquet` | Timestamp present; ISIN mapped or dropped (logged) | Gap in fetch: record coverage gap; never backfill from another source | `src/pflab/sentiment/collect.py` | B3 |
| **B5 Labels + classifier** | RQ4 input | 300 sampled events | Human labels: 3-class + material yes/no + abstain. Baselines: keyword rules, FinBERT, one small local LLM (optional). Split by time (train older, test newer). | `labels.csv`, model scores | Macro-F1 on the time-split test set; confusion matrix; abstention rate | Classifier worse than keywords: use keywords | `src/pflab/sentiment/` | B3 |
| **B6 Event study** | RQ4 | Events, returns, Nifty 100 TRI | Abnormal return = stock − index; windows [0,+1], [0,+5], [0,+20] trading days from the first session after `available_at`; by class and materiality | `report/events.md` | Placebo dates (random same-issuer dates); counts per cell shown | Fewer than 30 events in a cell: report "insufficient" | `src/pflab/report/events.py` | B4 |
| **B7 Positioning panel** | Context only | FPI, OI, VIX, delivery | Plot; no trading use | Panel in report | Publication-time stamps | Missing day: gap shown | `src/pflab/report/positioning.py` | B4 |
| **B8 Forward paper** | Only if DIY survives RQ2 | Live EOD prices (broker API) | Same S8–S11 run each quarter on fresh data; recorded before outcomes | `paper/` ledger | Run timestamp precedes the next session | Missed quarter: recorded as missed, not reconstructed | `src/pflab/sim/` + cron | B4 |

Every stage output has a consumer:
- S0–S7 feed S8–S14.
- S10 gates the claims made in S14.
- S14 feeds S15.
- B1→B2→B3 feed the report.
- B4→B5→B6 feed the report.
- B7 is context in the report, by declaration.
- B8 feeds S15 in Version B.

There are no orphans.

## 6 · Strategy definitions

### 6.1 Universe
U1 is the Nifty 100 membership as of t (effective and announced by t). U2 is the fallback: top 100 by 252-session median traded value among EQ-series names with ≥252 sessions.

### 6.2 Selection and weights
- **Selection:** the 30 names with the lowest 252-session std dev of daily log returns. Existing members stay while ranked ≤ 60. F&O eligibility is applied if the list is compiled; otherwise it is ignored and noted.
- **Weights:** Variant V uses inverse-vol, capped at 6% with redistribution. Variant E uses equal weights. The official weighting formula and cap were not confirmed [Search]. V is an *assumption*, and RQ1 tests whether it is close enough.

### 6.3 Rebalance
- Quarterly, at the close of the first session after the index effective date.
- 1% absolute no-trade band.
- Sensitivity runs at 0% and 2%.

### 6.4 Analyser metrics (Version B, non-financials)
- 3-year CFO/PAT
- total accruals / average assets
- Δ receivable days and Δ inventory days vs the 3-year median
- interest cover
- net debt / EBITDA
- promoter pledge %
- auditor resignation or qualification
- Piotroski F (summary)
- Beneish M (flag only)

Thresholds are written into `config/flags.yaml` **before** the first B3 run.

## 7 · Decision rule (personal; declared, not inferred)

1. **Default:** Nifty 50 index fund, direct growth.
2. Prefer a factor fund (LowVol30 ETF/FOF or Quality 30) over the default only if, over the common window, it has **both** higher post-liquidation after-tax wealth **and** a max drawdown no worse than the default.
3. Consider DIY only if all of these hold:
   - **(a)** the RQ1 replication passed;
   - **(b)** DIY post-liquidation after-tax wealth beats the best fund by **> 1% per year**;
   - **(c)** its drawdown is no worse;
   - **(d)** it sits above the 90th placebo percentile;
   - **(e)** in Version B, forward paper over **≥4 quarters** shows execution within the modelled costs.

   If any one fails, the answer is a fund.
4. Ties within 1% per year: prefer the simpler option, in the order Nifty 50 fund → LowVol30 → Quality 30 → 70/30.
5. Overlays from RQ3/RQ4 can affect real money only through a **new written decision** after they pass on data not used to design them.

The statistics cannot prove superiority over about 8 years (§2). This rule is a reasoned personal preference, recorded with its date.

## 8 · Falsification: DIY fails if any of these hold

1. Post-liquidation wealth ≤ 101% of the richest fund control, or max drawdown worse than that control.
2. Placebo percentile ≤ 50.
3. The result reverses with a +1-session execution delay.
4. The result reverses at 2× modelled costs.
5. Average unintended cash > 10%, or any issuer > 6% after a rebalance.

## 9 · Tests that matter

| Test | Proves |
|---|---|
| Look-ahead poisoning | Replace all rows with `available_at > t` with garbage; S8–S11 outputs at t are byte-identical |
| Restatement golden | A new later filing does not change any decision before its `available_at` |
| Split/bonus invariant (Hypothesis) | Wealth unchanged through the event |
| Demerger golden | Basis split conserves total basis; missing split stops the run |
| FIFO golden | Hand-computed STCG/LTCG for 5 cases, including the 23 Jul 2024 rate change and the FY exemption |
| Ledger reconciliation (Hypothesis) | Accounting identity within ₹1 |
| Schema drift | Changed column → quarantine + non-zero exit + tables unchanged |
| Idempotent fetch | Running twice adds no rows |
| Replication acceptance | S10 targets on real data (local, not CI) |

## 10 · Explicitly out of scope (until a change request passes)

- Optimizers
- Beta-targeted cash (the "C" overlay)
- Flow-regime timing (the "F" overlay)
- Automatic sentiment de-risking
- 5-point sentiment
- Social media channels
- LLM agents in the decision path
- Dashboard
- Daemon scheduling in Version A
- Rights/revocation machinery
- Timestamp authorities
- Runtime sandboxes
- Household incremental tax
- Statutory section mapping
- More than one broker
- Any universe beyond Nifty 100/200
