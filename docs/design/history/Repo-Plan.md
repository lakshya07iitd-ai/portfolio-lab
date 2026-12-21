# Repo plan: `portfolio-lab`

**Companion to `Final-Pipeline.md` v1.0 · 20 December 2026 · layout and contracts only, no code yet**

Each top-level package maps to one pipeline layer (L0–L14), so a review comment like "Stage L5b" points to exactly one folder.

---

## 1 · Principles the layout enforces

1. **Point-in-time by construction.** Decision code (`portfolio/`, `controls/`, `sentiment/alerts`) can read data **only** through `pit.query(as_of=...)`. It can never open raw files or call sources. An import-linter contract enforces this in CI.
2. **Money is exact.** The ledger, tax and costs use `Decimal` INR (paise precision). Floats are allowed only in risk and statistics.
3. **Rules are data, not code.** Fees, tax rates, universe rules, overlays and the protocol are dated YAML files. Changing a rate means adding a new dated row, never editing an old one.
4. **Every run is reproducible.** A run manifest records the code commit, the protocol hash, the config hashes, source versions and the input file hashes.
5. **Private by default.** The repo is private. Data, personal tax inputs and API keys are never committed.

---

## 2 · Directory tree

```
portfolio-lab/
├── pyproject.toml            # uv-managed; Python 3.12
├── uv.lock
├── README.md                 # how to run, where things live
├── CHANGELOG.md              # protocol/config version bumps (change control)
├── .importlinter             # layer contracts (see §5)
├── .pre-commit-config.yaml   # ruff, mypy, gitleaks, no-data-files check
├── .gitignore                # data/, config/personal.yaml, .env, *.parquet, *.duckdb
│
├── protocol/                 # L0 · FROZEN preregistration (hash published)
│   ├── protocol-v1.0.yaml    # universe, signals, seats, dates, controls, tests
│   ├── decision_rule.md      # personal decision rule, verbatim
│   ├── falsification.yaml    # kill criteria for Y and each overlay
│   ├── placebo_seeds.txt     # 199 frozen seeds
│   └── HASHES.txt            # SHA-256 of each file + where the hash was published
│
├── config/
│   ├── sources.yaml          # rights register (one entry per source; see §4.1)
│   ├── schedule.yaml         # IST job times; freeze time
│   ├── universe.yaml         # N=100, liquidity window, exclusions
│   ├── overlays.yaml         # Q, G, S, F, C parameters
│   ├── costs/                # dated fee tables
│   │   ├── stt.yaml  stamp.yaml  exchange.yaml  gst.yaml  dp.yaml  brokerage.yaml
│   │   └── funds.yaml        # stamp 0.005%, STT 0.001%, loads per scheme
│   ├── tax/                  # dated tax rules
│   │   ├── equity_gains.yaml # STCG/LTCG rates, exemption, effective dates
│   │   ├── slabs.yaml  surcharge.yaml  cess.yaml  rebate.yaml
│   │   └── grandfathering.yaml  debt_funds.yaml
│   ├── calendars/nse_holidays.yaml   # from NSE circulars, incl. special sessions
│   ├── entities/aliases.yaml         # names, brands, Hindi names, ambiguous tickers
│   └── personal.example.yaml         # template; real personal.yaml is gitignored
│
├── src/pflab/
│   ├── core/                 # shared foundations (no business logic)
│   │   ├── clock.py          # event/published/received/validated/eligible times; IST↔UTC
│   │   ├── ids.py            # IssuerId, ISIN, ListingId, SchemeCode types
│   │   ├── money.py          # Decimal INR, rounding rules
│   │   ├── store.py          # Parquet zones + DuckDB catalog
│   │   ├── pit.py            # THE ONLY read API for decisions: query(table, as_of)
│   │   ├── manifest.py       # run manifests, hashing
│   │   ├── rights.py         # loads sources.yaml; blocks disallowed uses
│   │   └── errors.py  log.py
│   │
│   ├── sources/              # L1 · one adapter per source (fetch → raw, parse → typed)
│   │   ├── base.py           # SourceAdapter protocol (see §4.2)
│   │   ├── prices/           angel.py  fyers.py  upstox.py  prowess_import.py
│   │   │                     bhavcopy_manual.py  niftyindices.py  yfinance_check.py
│   │   ├── filings/          nse_rss.py  bse_xml.py  xbrl.py  transcripts.py
│   │   │                     shareholding.py  pit_sast.py  ratings.py
│   │   ├── funds/            amfi_nav.py  amfi_portfolios.py  amfi_flows.py
│   │   ├── macro/            rbi_tbill.py  fbil.py  mospi.py  fred.py  iima_factors.py
│   │   ├── flows/            fii_dii.py  nsdl_fpi.py  participant_oi.py  vix.py
│   │   │                     delivery.py  deals.py  short_selling.py  ipo_subscription.py
│   │   ├── news/             publisher_rss.py  google_news.py  gdelt.py
│   │   └── chatter/          valuepickr.py  youtube.py  reddit.py  bluesky.py
│   │                         wikipedia.py  trends.py
│   │
│   ├── ingest/               # L2
│   │   ├── raw_writer.py     # immutable raw zone + hash
│   │   ├── validators/       # schema, ranges, OHLC order, duplicates, pagination, freshness
│   │   └── pit_loader.py     # validated → pit tables with valid_from/known_at
│   │
│   ├── reference/            # L3
│   │   ├── security_master.py   universe.py   actions.py   calendar.py
│   │   ├── tradability.py    # bands, ASM/GSM, T2T, suspension per day
│   │   └── audit_gate.py     # Branch A/B checklist → signed result file
│   │
│   ├── analyser/             # L4
│   │   ├── xbrl_facts.py     # as-filed + latest-known fact versions
│   │   ├── ratios.py   comparability.py   quality.py
│   │   ├── redflags.py       # governance events with resolution rules
│   │   ├── textdiff.py       # transcript/presentation diffs
│   │   ├── verify.py         # span + XBRL verification contract
│   │   └── company_card.py
│   │
│   ├── sentiment/            # L5
│   │   ├── positioning.py    # 5a: FPI/DII, participant OI, VIX, PCR, delivery, MF changes
│   │   ├── entity.py   dedupe.py   events.py           # 5b pipeline
│   │   ├── grading/          rubric.py  finbert.py  llm_local.py  router.py (language ID)
│   │   ├── aggregate.py      # z=(g−3)/2, half-life, pseudo-events, effective count
│   │   ├── attention.py      # 5c: pageviews, trends, YouTube, forum activity, froth flag
│   │   ├── alerts.py         # 5d: robust-z rules, 5-session clustering
│   │   └── labeling/         # 5e: label UI export/import, agreement metrics
│   │
│   ├── risk/                 # L6
│   │   ├── returns.py  beta.py  vol.py  covariance.py
│   │   ├── stress.py   contributions.py   clusters.py
│   │
│   ├── portfolio/            # L7
│   │   ├── book.py           # Book protocol (see §4.3)
│   │   ├── seats.py          # sector-seat allocation, largest remainder
│   │   ├── sleeve_y.py       # core low-vol sleeve
│   │   ├── overlays/         quality.py  governance.py  sentiment_derisk.py
│   │   │                     flow_regime.py  beta_cash.py
│   │   └── optimizer.py      # LATER; feasibility-first; disabled by default
│   │
│   ├── controls/             # L8
│   │   ├── fund_books.py     # Nifty 50, Low Vol 30, Quality 30
│   │   ├── mix_70_30.py
│   │   └── placebos.py       # persistent-rank placebos from frozen seeds
│   │
│   ├── execution/            # L9
│   │   ├── orders.py         # frozen orders, limits, participation cap
│   │   ├── stock_fills.py    # open-proxy fills, bands, missed fills
│   │   ├── fund_fills.py     # NAV cut-offs, settlement, redemption lag
│   │   ├── settlement.py     # dated T+2/T+1 cycles
│   │   └── costs.py          # reads config/costs/*, per-trade itemised charges
│   │
│   ├── ledger/               # L10
│   │   ├── lots.py           # demat FIFO (shared inventory aware)
│   │   ├── ledger.py         # cash, receivables, positions; daily identity check
│   │   ├── apply_actions.py  # actions applied exactly once
│   │   ├── tax/              engine.py  rules.py  incremental.py  liquidation.py
│   │   └── wealth.py         # net-liquidation wealth series
│   │
│   ├── evaluation/           # L11
│   │   ├── metrics.py  report_card.py  falsification.py
│   │   ├── event_study.py    # overlay S study (next-open outcome, delays, baselines)
│   │   ├── stacking.py       # alone / full / full-minus-one
│   │   └── attribution.py    # IIMA factors, descriptive
│   │
│   ├── gate/                 # L12
│   │   ├── promotion.py      # Research→Shadow→Paper→Promoted, fidelity checks
│   │   └── decision_rule.py  # executes protocol/decision_rule.md logic
│   │
│   ├── ops/                  # L14
│   │   ├── jobs.py           # job registry from schedule.yaml
│   │   ├── freeze.py         # daily/quarterly freeze → snapshot
│   │   ├── monitor.py  degrade.py  purge.py  drills.py
│   │
│   └── cli.py                # `pflab ingest|freeze|decide|simulate|report|audit|drill`
│
├── app/                      # L13 · Streamlit, read-only on published snapshots
│   ├── Home.py
│   └── pages/  1_Portfolio.py  2_Company_Card.py  3_Sentiment.py
│               4_Market_Regime.py  5_Trace_Decision.py  6_Data_Health.py
│
├── tests/
│   ├── unit/                 # per module
│   ├── invariants/           # property tests (hypothesis): wealth identity, split=0 wealth…
│   ├── lookahead/            # future-poisoning tests (see §6)
│   ├── golden/
│   │   ├── corporate_actions/   # 30 real Indian events with expected ledger states
│   │   ├── tax_cases/           # 10 worked cases (student, ₹8L salary, loss year…)
│   │   ├── fills/               # band lock, partial, missed, settlement timing
│   │   ├── xbrl/                # 20 core metrics, standalone vs consolidated, scale
│   │   └── entities/            # 500-headline resolver gold set
│   ├── integration/          # end-to-end on a tiny synthetic market
│   └── drills/               # fault injection: outage, duplicate run, format change
│
├── data/                     # GITIGNORED
│   ├── raw/  staging/  validated/  pit/        # zones, date-partitioned Parquet
│   ├── catalog.duckdb
│   ├── runs/<run_id>/manifest.json
│   ├── snapshots/<date>/     # what the dashboard reads
│   └── labels/               # sentiment labels (private)
│
├── notebooks/                # exploration only; every output stamped DEVELOPMENT
├── docs/
│   ├── Final-Pipeline.md     # anchor design
│   ├── adr/                  # architecture decision records (0001-pit-store.md …)
│   ├── rights/               # copies of terms, approval emails, Prowess permission
│   ├── trial-log.md          # every configuration run
│   └── reviews/              # AI reviews, each as a diff against a stage
└── .github/workflows/ci.yml  # lint, types, tests on synthetic data only; no secrets, no data
```

---

## 3 · Tooling choices

| Need | Choice | Why |
|---|---|---|
| Env and deps | `uv` + lockfile | Fast, reproducible; pin everything |
| Data | Parquet (pyarrow) + DuckDB; pandas in analysis | Local, fast, SQL joins, no server |
| Schemas | `pydantic` for configs; `pandera` for DataFrame schemas | Validate at every zone boundary |
| Stats and risk | numpy, scipy, scikit-learn (Ledoit–Wolf), statsmodels (HAC), `arch` (bootstrap) | Standard, audited |
| Optimizer (later) | CVXPY | Explicit constraints |
| NLP | transformers (FinBERT), Ollama with a local Indic LLM, sentence-transformers | Local first; rights-aware |
| CLI | `typer` | Simple subcommands |
| Scheduling | `cron`/`launchd` calling the CLI on an always-on box | Keep it boring |
| Quality gates | ruff, mypy (strict on `core/`, `ledger/`, `execution/`), pytest, hypothesis, import-linter, gitleaks | Catch look-ahead and secrets early |
| Dashboard | Streamlit, read-only on snapshots | Never touches live stores |

---

## 4 · Key contracts

### 4.1 Rights register entry (`config/sources.yaml`)

```yaml
- id: nse_participant_oi
  owner: NSE
  access: manual_download | research_route | api | rss
  terms_url: ...
  terms_checked: 2026-12-20
  allow: {download: true, store: true, local_model: true, hosted_model: false,
          display_private: true, publish: false}
  deletion_duty: none | propagate_within_48h
  rate_limit: "..."
  status: enabled | disabled_pending_rights
```

`core/rights.py` refuses to run an adapter whose entry is missing or disabled. It also refuses to send text to a hosted model when `hosted_model: false`.

### 4.2 `SourceAdapter` (in `sources/base.py`)

- `fetch(since) -> RawBatch` writes bytes to the raw zone only, with `received_time`.
- `parse(raw) -> DataFrame` returns rows that conform to the adapter's pandera schema and carry `event_time` and `published_time`.
- `validate(df) -> ValidationReport` runs adapter-specific checks on top of the generic validators.
- Each adapter declares a `rights_id`, its `table` and its `natural_key`.

### 4.3 `Book` (in `portfolio/book.py`)

- `decide(ctx: FreezeContext) -> TargetPortfolio`
  - `ctx` exposes **only** `ctx.pit.query(table, as_of=ctx.freeze_time)` plus the current holdings.
  - Returns target shares/weights, a reason per name, and the source record IDs used (feeding "trace one decision").
- Implementations: `SleeveY`, `SleeveY+Overlay` (a decorator pattern, so overlays compose), `FundBook`, `Mix7030`, `Placebo(seed)`.
- Execution, ledger and evaluation are identical for every book. Only `decide` differs.

### 4.4 Core PIT tables (in `data/pit/`)

| Table | Key | Notable columns |
|---|---|---|
| `securities` | issuer_id, isin, listing | symbol history, series, sector (valid_from/valid_to, known_at) |
| `prices_raw` | listing, session | OHLCV unadjusted, traded value, delivery qty |
| `actions` | action_id | type, ex_date, pay_date, ratio, cash, source filing |
| `tradability` | listing, session | band, ASM/GSM stage, T2T, suspended |
| `returns_tr` | listing, session | total return (derived; version of action set) |
| `facts` | issuer, metric, period, scope, version | value, unit, scale, filing_id, filed_time, superseded_by |
| `filings` | filing_id | type, Regulation 30 category, url, published_time, received_time |
| `redflags` | issuer, flag_id | type, eligible_time, resolved_time, rule |
| `news_events` | event_id | cluster, issuer(s), type, grade probs, abstain reason, model/prompt versions |
| `positioning_daily` | session | FPI/DII flows, participant OI ratios, VIX, PCR |
| `stock_positioning` | listing, session/month | delivery z, deals, MF change, FPI/DII ownership |
| `attention` | issuer, date, source | pageviews, mentions, comment counts |
| `fund_nav` | scheme_code, date | NAV, TER, load schedule version |
| `cash_rates` | date | 91-day T-bill, liquid fund NAV |

Every table carries `published_time`, `received_time`, `validated_time`, `eligible_time` and `run_id`.

---

## 5 · Layer contracts (`.importlinter`)

- `core` imports nothing from the project.
- `sources`, `ingest` → `core` only.
- `reference`, `analyser`, `sentiment`, `risk` → `core` (reading via `pit`), never `sources`.
- `portfolio`, `controls` → `core.pit`, `risk`, `analyser` and `sentiment` outputs only. **Never `sources`, `ingest` or the raw store.**
- `execution`, `ledger` → `core` and `config`. No signals.
- `evaluation`, `gate` → ledgers and snapshots only.
- `app` → `data/snapshots` only.

A violation fails CI. This turns "no look-ahead" and "text never moves money directly" from conventions into enforced rules.

---

## 6 · Tests that matter most

| Suite | What it proves |
|---|---|
| **Look-ahead poisoning** | Insert records with `eligible_time` one second after the freeze, holding absurd values (price ×100, grade 1, flag fired). Every book's decision must be byte-identical with and without them. |
| **Wealth identity** (property-based) | For random action sequences: a split or bonus creates zero wealth; a dividend plus its ex-drop creates zero wealth before tax; ledger residual ≤ ₹1 every day. |
| **Golden corporate actions** | 30 real Indian events (bonus, rights, demerger, merger swap, delisting, symbol change) produce the expected positions, cash and basis. |
| **Golden tax** | 10 worked cases match hand calculations verified against official calculators, including FIFO across existing inventory and the rebate exclusion for special-rate gains. |
| **Execution** | Band lock → no fill; limit breached → missed; sale proceeds not spendable before settlement; whole-share rounding; participation cap. |
| **XBRL** | 20 metrics × standalone/consolidated × scale (lakh/crore) × a revised filing produce the right versions. |
| **Entity resolver** | 500-headline gold set; precision and recall reported, with a minimum precision threshold. |
| **Degrade drills** | Outage, duplicate run, interrupted write, a broker format change and a missing benchmark each produce the expected blocked or stale state. |
| **Synthetic market E2E** | A 30-stock synthetic market with known answers (for example a placebo-equivalent book must tie) runs ingest → report. |

---

## 7 · Secrets, privacy, timestamps

- Broker API keys live in the OS keychain or a `.env` loaded at runtime; **gitleaks** runs in pre-commit and CI.
- `config/personal.yaml` (income, regime, holdings) is gitignored and stays local.
- **Making the protocol timestamp provable:** a private repo's commit date isn't public evidence. After freezing, publish **only the SHA-256** of `protocol/*.yaml` (OSF registration, or a public gist or repo containing just the hashes), and record where in `protocol/HASHES.txt`.
- CI runs on synthetic data only. Licensed data never goes to GitHub, including GitHub Actions caches.

---

## 8 · Milestones (follows the build order; done = its tests pass)

| # | Milestone | Packages | Definition of done |
|---|---|---|---|
| M0 | Skeleton and governance | repo, `core`, `protocol/`, `config/sources.yaml`, CI | Import contracts pass; rights register filled; approval requests sent (NSE research, Prowess, Reddit, Trends) |
| M1 | Personal default | `sources/funds`, `macro/rbi_tbill`, `controls`, `execution/fund_fills`, `ledger` (+tax) | Nifty 50 fund and 70/30 books run with real NAVs and cut-offs; golden tax cases pass |
| M2 | Reference and prices | `sources/prices`, `ingest`, `reference` | Three-way price reconciliation; corporate-action goldens; **audit gate → Branch A or B recorded** |
| M3 | Core Y end to end | `risk`, `portfolio/sleeve_y`, `controls/placebos`, `execution/stock_fills`, `evaluation` | Look-ahead poisoning passes; first quarterly report card with placebos and the falsification table |
| M4 | Institutional positioning | `sources/flows`, `sentiment/positioning` | Market regime panel live; overlay F in shadow |
| M5 | Analyser | `sources/filings`, `analyser` | XBRL goldens; red flags with eligible times; company card; overlays Q and G in shadow |
| M6 | News sentiment | `sources/news`, `sentiment/*` (5b), `labeling` | 300 labels, agreement reported; resolver gold set; overlay S event study specified and running in shadow |
| M7 | Attention and chatter | `sources/chatter`, `sentiment/attention` | Attention panel; froth flag; purge propagation tested |
| M8 | Transcript diffs | `analyser/textdiff`, `verify` | Every claim span-verified; no unverified number reaches the features |
| M9 | Dashboard and trace | `app/` | "Trace one decision" works for any book and date |
| M10 | Hardening | `ops/` | All drills pass; two clean fidelity quarters → promotion review |

---

## 9 · Things to decide before writing code (ADRs)

1. **ADR-0001 PIT store:** Parquet + DuckDB with `known_at` versioning (recommended) vs a bitemporal database.
2. **ADR-0002 Primary price source:** Prowess (if rights allow) vs a broker API vs NSE research data. Pick one authoritative source per field.
3. **ADR-0003 Execution host:** an always-on home machine vs a small VPS. Consider data rights before putting licensed data on a VPS.
4. **ADR-0004 Local LLM:** which Indic model and quantisation fit your hardware; its licence.
5. **ADR-0005 Separate demat for the experiment:** yes or no (affects FIFO complexity if Y ever goes live).
