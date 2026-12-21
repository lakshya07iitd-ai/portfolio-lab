# Repo Plan v2.0 — `portfolio-lab`

Status: **FROZEN 21 Dec 2026**, with Final-Pipeline-v2.0.md. This file stands alone.

**Shape:** a research-first modular monolith. That means one small Python package, notebooks for exploration and one CLI. Version B adds two packages and changes nothing else.

---

## 1 · Principles

1. **One reader.** All data access goes through `pflab.data.asof` / `pflab.data.load`. No module or notebook reads Parquet directly.
2. **Raw is immutable.** Tables are rebuilt from raw; derived values are recomputed per run.
3. **Strategy code is a pure function** of `(t, data views, config)` and returns targets. The simulator owns costs, taxes and lots.
4. **Fail loudly.** Exceptions name the source, ISIN and date.
5. **Data outside Git.** `PFLAB_HOME` (default `~/pflab-data`) holds raw files, tables, reports and personal inputs.
6. **Promotion rule.** Notebook code moves into the package, with a test, once it is used twice or feeds a report.

## 2 · Directory tree

### 2.1 Version A

```
portfolio-lab/
├── pyproject.toml            # uv-managed; extras: [dev], [b] (Version B)
├── uv.lock
├── README.md                 # what it is, how to run, current status
├── SOURCES.md                # each source: URL, terms link, date read, permitted use, rate limit
├── DECISIONS.md              # dated change requests answering the 10 questions; ADR-lite
├── config/
│   ├── study.yaml            # frozen study parameters (window, universe, N=30, bands, seeds)
│   ├── costs.yaml            # dated fee schedule (STT, stamp, exchange, SEBI, GST, DP, brokerage)
│   ├── tax.yaml              # dated equity/debt rates, exemption, cess; effective_from per rule
│   └── funds.yaml            # AMFI scheme codes for controls (chosen at A0)
├── src/pflab/
│   ├── __init__.py
│   ├── config.py             # load + validate YAML into dataclasses; rule_at(date)
│   ├── cli.py                # Typer: fetch, build, run, report; appends trials.csv
│   ├── universe.py           # universe(t): U1 membership as-of, U2 liquidity fallback
│   ├── portfolio.py          # targets(selection, sigma, variant) -> weights
│   ├── data/
│   │   ├── __init__.py       # exports asof, load only
│   │   ├── fetch.py          # rate-limited downloads -> raw/<src>/<download_date>/
│   │   ├── parse.py          # raw -> tables/*.parquet; sessions table
│   │   ├── validate.py       # per-source schema + sanity checks; quarantine
│   │   ├── actions.py        # corporate actions normalisation (+ actions_manual.csv)
│   │   ├── returns.py        # total-return series from raw close + actions
│   │   └── asof.py           # asof(table, t), load(table)
│   ├── signals/
│   │   ├── __init__.py
│   │   └── lowvol.py         # 252-session vol, ranking with top-60 retention
│   ├── sim/
│   │   ├── __init__.py
│   │   ├── engine.py         # rebalance loop, no-trade band, whole shares, cash to liquid fund
│   │   ├── costs.py          # per-trade cost lines from costs.yaml
│   │   ├── ledger.py         # FIFO lots, trades, cash, tax rows -> ledger.parquet
│   │   ├── tax.py            # per-lot STCG/LTCG, FY exemption, cess, dated rates
│   │   ├── controls.py       # fund NAV books, 70/30
│   │   └── placebo.py        # 100 seeded random books
│   └── report/
│       ├── __init__.py
│       ├── metrics.py        # CAGR, vol, MDD, TE/TD, block bootstrap CI, placebo percentile
│       ├── replication.py    # RQ1 report
│       └── comparison.py     # RQ2 report
├── notebooks/
│   ├── 00_template.ipynb     # imports from pflab only; outputs stripped (nbstripout)
│   └── README.md
├── tests/
│   ├── fixtures/             # 10-name synthetic market, 3 years; hand-built actions; NAV stubs
│   ├── test_asof_poison.py
│   ├── test_returns_actions.py   # Hypothesis: split/bonus wealth invariant; demerger golden
│   ├── test_ledger.py            # Hypothesis: accounting identity; FIFO order; no negative lots
│   ├── test_tax_golden.py        # 5 hand-computed cases incl. 23 Jul 2024 change
│   ├── test_validate.py          # schema drift -> quarantine, non-zero exit, tables untouched
│   ├── test_fetch_idempotent.py  # with a fake transport, no network
│   ├── test_universe.py
│   ├── test_lowvol.py
│   └── test_boundaries.py        # signals/portfolio never import data.fetch/parse; notebooks don't read_parquet
├── docs/
│   ├── pipeline.md           # copy of Final-Pipeline-v2.0
│   ├── freeze.md             # copy of Architecture-Freeze
│   └── decision-log.md       # dated personal decisions (S15)
└── .github/workflows/ci.yml  # uv sync; ruff; pytest (fixtures only, no network, no secrets)
```

### 2.2 Version B additions

Nothing else moves.

```
src/pflab/
├── data/xbrl.py              # B1 filings -> facts.parquet
├── analyser/
│   ├── __init__.py
│   ├── metrics.py            # CFO/PAT, accruals, days, cover, leverage, Piotroski, Beneish
│   └── flags.py              # thresholds from config/flags.yaml -> flags(t)
├── sentiment/
│   ├── __init__.py
│   ├── collect.py            # announcements -> events.parquet
│   ├── label.py              # CLI-assisted labelling -> labels.csv (in PFLAB_HOME)
│   └── classify.py           # keyword baseline, FinBERT, optional local LLM
└── report/
    ├── counterfactual.py     # RQ3
    ├── events.py             # RQ4
    └── positioning.py        # B7 panel
config/flags.yaml
tests/test_xbrl_scale.py, test_restatement.py, test_flags_golden.py, test_events_timing.py
```

### 2.3 Private workspace (`PFLAB_HOME`, never in Git)

```
~/pflab-data/
├── raw/<source>/<yyyy-mm-dd>/...    # immutable downloads
├── raw/_quarantine/                 # files that failed validation
├── manual/membership.csv            # compiled index membership (announced_date, effective_date)
├── manual/actions_manual.csv        # complex actions, basis splits, evidence link
├── tables/*.parquet                 # rebuilt from raw by `pflab build`
├── runs/<run_id>/                   # ledger.parquet, reports, charts, config snapshot
├── trials.csv                       # every run
├── gaps.csv                         # fetch gaps
└── personal/                        # real holdings, tax inputs (Version B+ only)
```

## 3 · Counts (measured from this plan)

| Item | Version A | Version B |
|---|---|---|
| Sub-packages | 4 (data, signals, sim, report) | 6 (+ analyser, sentiment) |
| Top-level modules | 4 (config, cli, universe, portfolio) | 4 |
| `.py` files in `src/` (incl. `__init__`) | 25 | 36 |
| Parquet tables | 5 (prices, sessions, actions, nav, index_tri) + ledger per run | 8 (+ facts, shareholding, events) |
| Providers | 4 (AMFI, niftyindices, NSE archives, RBI/FBIL) + manual files | 7–8 (+ XBRL/filings, announcements, GDELT, one broker; positioning reports) |
| Core abstractions | 2: `asof()` reader; strategy-as-function `targets(t, views, cfg)` | 2 |
| YAML configs | 4 | 5 |
| Test files | 9 | 13 |

## 4 · Key contracts

```python
# data/asof.py
def asof(table: str, t: pd.Timestamp, keys: dict | None = None) -> pd.DataFrame:
    """Rows with available_at <= t; latest per natural key. The only reader."""

# strategy shape (signals + portfolio)
def targets(t: pd.Timestamp, cfg: Study) -> pd.Series:  # index: ISIN, values: weights summing to 1

# sim/engine.py
def simulate(target_fn, cfg: Study, costs: Costs, tax: Tax, flows: pd.Series) -> Ledger
```

**Table columns.** Every table has its natural key, `available_at` (tz-aware IST) and `source_file`. Prices add `session`, OHLC, `close`, `traded_value` and `series`. Actions add `ex_date`, `type`, `ratio`, `cash`, `basis_split_pct` and `evidence`.

## 5 · Tooling

| Need | Choice |
|---|---|
| Environment | Python 3.12, uv, lockfile |
| Data | pandas, numpy, pyarrow; DuckDB optional for ad-hoc SQL |
| Config | PyYAML + dataclasses |
| CLI | Typer |
| Charts | matplotlib |
| HTTP | requests (with a fixed User-Agent naming the project, no personal details) |
| Tests | pytest, Hypothesis |
| Lint | ruff; mypy optional |
| CI | GitHub Actions, fixtures only |
| Version B extras | transformers + torch CPU (FinBERT), alphalens-reloaded, optional Ollama |
| Real-holdings tracking | **Portfolio Performance** (existing desktop app), not built here |

## 6 · Secrets and privacy

- **No secrets in Version A.** Broker API keys (Version B) go in the OS keychain or `~/.config/pflab/secrets.toml` with mode 600. They are never kept in the repo or in env files inside it.
- `.gitignore` covers `*.parquet`, `*.csv` outside `tests/fixtures/`, and `notebooks/*-checkpoint*`.
- nbstripout runs as a pre-commit hook.
- The repo is private. No licensed data enters CI.

## 7 · Pre-registration (replaces timestamp authorities)

Before the first real-data run of each RQ:
1. Commit `config/study.yaml` (and `flags.yaml` for RQ3).
2. Tag the commit `prereg-rqN`.
3. Paste the tag's SHA into a dated public gist or OSF note.

Every later run appends to `trials.csv`. Changing a frozen parameter after seeing results is allowed, but it counts as a new trial and the report shows it.

## 8 · Milestones

Defined in Build-Roadmap.md: A0–A5, then B1–B4. Each milestone's definition of done is a named test or report.

## 9 · Decisions recorded at freeze (DECISIONS.md, entries 0001–0005)

1. **0001 Storage.** Parquet tables rebuilt from immutable raw; no cache of derived data; no catalog.
2. **0002 PIT.** `available_at` + `asof()`. Conservative lags where timestamps are missing: prices close+3h; quarterly results +60d; annual +90d.
3. **0003 Universe.** U1 compiled Nifty 100 membership; U2 liquidity fallback.
4. **0004 Window.** Simulation starts 1 Jan 2019, when the ETF controls exist. This avoids grandfathering.
5. **0005 Scope.** Version A only. Version B starts only after A3 (replication) passes.
