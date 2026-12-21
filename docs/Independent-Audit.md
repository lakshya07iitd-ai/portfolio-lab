# Independent Final Audit — portfolio-lab (v1.0 → v1.1 → v2.0)

Audit date: 21 Dec 2026. Auditor: Claude (Opus), the same model that wrote v1.0. I wrote Final-Pipeline.md and Repo-Plan v1.0, so I am not independent of the design I audit. I counter this by holding my own rounds to the same tests as ChatGPT's and Astra's.

---

## 0 · What I inspected, and how

**Evidence tags.** Every factual claim in this audit carries one of four tags.

| Tag | Meaning |
|---|---|
| **[Read]** | I opened the document or file in this session. |
| **[Fetched]** | I retrieved it over the network in this session, and the URL or package is named. |
| **[Search]** | It came from search-result summaries only, not the primary document. |
| **[Prior]** | It was verified in an earlier round of this conversation (by me or Astra) and not re-checked today. |
| **[Estimate]** | It is my judgement, not a measurement. |

**Documents [Read]:**
- Repo-Plan-v1.1.md
- Repo-Review-v1.1.md (C1–C30 and Part D)
- Final-Pipeline.md (v1.0)
- Repo-Plan.md (v1.0)
- All earlier reports in this conversation: both original audits, Astra's reply, and India-Portfolio-Decision

**Measured counts** (from files read with `grep` and `wc`):

| Item | Count |
|---|---|
| v1.1 package directories under `src/pflab/` | 14 (core, sources, ingest, reference, analyser, sentiment, risk, portfolio, controls, execution, ledger, evaluation, gate, ops), plus `app/` |
| `.py` file names in the v1.1 tree | 73 |
| YAML file names | 19 |
| Named PIT tables (§4.4) | 27 |
| Candidate source adapters | 39 (prices 7, filings 7, funds 3, macro 5, flows 8, news 3, chatter 6) |
| Test suites (P0–P2) | 12 |
| Milestones (M0–M10) | 11 |
| ADRs | 5 |
| Change items | 30 (C1–C30) |
| Planning text across v1.1 plan, v1.1 review and v1.0 pipeline | about 20,500 words. Measured: 6,237 + 7,733 + 6,524 = 20,494 |

**GitHub repositories.** The GitHub API (`api.github.com/repos/...`) and `codeload.github.com` returned **HTTP 403** in this session, so I could not clone anything. Files on `raw.githubusercontent.com` were reachable.

- **Read through raw files:** READMEs, plus a few source files named in §2.
- **Not available:** stars, commit counts, contributor numbers and last-commit dates. I report none of them.
- **Recency:** the only signal I have is the **PyPI latest-release date** [Fetched from pypi.org JSON].

**Literature** [Search]: abstracts and summaries, not full papers.

**Not done:**
- No code was run against any real Indian dataset.
- I did not reproduce Astra's French-library numbers (the host is blocked).
- I did not re-verify the tax facts today. They are tagged [Prior].

---

## Phase 1 · System reconstruction

### 1.1 Requirement → stage → module → data → output → consumer → milestone (as designed in v1.1)

The requirements are the user's original goal plus the non-negotiables that came out of the debate.

| # | Requirement | v1.1 stage | v1.1 module | Data | Output | Consumer | Milestone | Finding |
|---|---|---|---|---|---|---|---|---|
| R1 | Decide fund vs DIY with own INR money | L12 | gate/ | evaluation records | eligibility verdict | user | M10 | **Reached only at the last milestone.** The user's actual question is answered last. |
| R2 | Low-vol core portfolio | L6–L7 | risk/, portfolio/ | prices_raw, actions, universe, returns_tr | targets | execution | M3 | OK, but behind M0–M2 governance. |
| R3 | Finance analyser | L4 | analyser/ | facts, filings, redflags | Q/G overlays, company card | portfolio, app | M5 | Builds a 20-metric XBRL scope before any evidence that the overlays help. |
| R4 | Market sentiment | L5 | sentiment/ | news_events, attention, confirmations, labels | S overlay, panels | portfolio, app | M6–M7 | Four channels plus a confirmation workflow. **The S overlay needs a human "confirmer" who does not exist** (Part D Q3 is still open). |
| R5 | No look-ahead | L2 + core | ingest/, core/ | 27 tables × revision envelope | bound PIT views | every stage | M0–M3 | The essential kernel is buried under envelope semantics. |
| R6 | Indian costs and tax | L9–L10 | execution/, ledger/ | targets…book_state, tax YAML, law_map | after-tax wealth | evaluation | M1 | Essential. Over-specified (household incremental tax, law_map). |
| R7 | Fair controls and placebos | L8, L11 | controls/, evaluation/ | fund_nav, cash_rates | comparison | gate | M1, M3 | Essential. |
| R8 | Forward paper evidence | L9–L11, L14 | execution/, ops/ | schedule, orders, fills | fidelity log | gate | M3–M10 | Needed only if DIY survives the historical test. |
| R9 | Licensing and privacy | L0, L14 | config/sources.yaml, ops/ | rights register | allow/deny, purge | all loaders | M0 | Rights epochs and revocation propagation for a single private user. **Disproportionate.** |
| R10 | Reproducibility / pre-registration | L0 | protocol/ | seals, RFC 3161 receipts | sealed protocol | gate | M0 | An RFC 3161 timestamp authority for a student project. **Disproportionate.** |
| R11 | Viewing results | L13 | app/ | released views | dashboard | user | M9 | Has a revocation contract. A static report would do. |
| R12 | Survive outages and format changes | L14 | ops/ | heartbeats, cursors | missed-job records | user | M0, M10 | Kernel essential (fail loudly). Daemon-grade scheduling premature. |

**Orphans and near-orphans in v1.1** (produced but not consumed by any decision or by the research question):
- `attention`
- `labels` and `outcomes` (research-only, with no milestone that uses them for a decision)
- `stock_positioning`
- the F overlay (flow regime). Its thresholds are arbitrary (§5.1) and it has no evaluation plan beyond "shadow trace".
- `law_map.yaml`
- the revocation epochs
- 30 of the 39 adapters have no milestone acceptance test that needs them for R1–R3.

### 1.2 Six traced workflows: v1.1 behaviour vs v2.0 behaviour

| Workflow | v1.1 path (as designed) | Weak point | v2.0 path (Final-Pipeline-v2.0) |
|---|---|---|---|
| **A · Quarterly results arrive** | sources/filings → ingest (quarantine, envelope) → facts revision → redflags transition → features recipe → bound PIT view → Q/G overlay at the next freeze → targets | Nine hops and three lineage tables before a number reaches a decision | Raw XBRL saved under its download date. `filings` row gets `available_at = exchange timestamp`. At the next quarterly rebalance, `asof(t)` recomputes the metrics from raw. A flag excludes a name only in the counterfactual book. Version B only. |
| **B · Negative news after the close** | news adapter → news_events revision → grade probabilities → confirmations (human) → S overlay cuts 25% → order lifecycle | The confirmer role is undefined. The S thresholds (25%, 5% NAV) are arbitrary. | Version A: not handled (no sentiment). Version B: the announcement is stored with its timestamp, classified 3-class + materiality, listed in a "holdings watch" section of the next report and added to the event-study set. **No automatic trade until an event study shows an effect.** |
| **C · Quarterly rebalance** | ops freeze 20:30 IST → FreezeContext → Book.decide → targets → orders → fills → postings → lots → book_state → evaluation record | Correct, but needs about 10 tables and a daemon | `pflab rebalance --date D`: `asof(D)` prices and membership → 252-day vol → pick 30 → weights → 1% band → fills at the next session's close plus the cost model → FIFO lots → realised tax → ledger row → report. One function chain, one ledger file. |
| **D · Complex corporate action (demerger)** | actions economic-action legs + basis split + notice IDs; P0 Actions suite | Well specified, heavy | `actions.csv` row with the ratio, the cost-apportionment % (from the company's or CBDT-cited notice, entered by hand) and the ex-date. The sim splits each lot into parent and child. A non-universe child is sold at the next rebalance. **A missing basis split stops the run with a named error**, the fail-early pattern Beancount uses (§2). A TRI tracking-error spike in the replication report catches missed actions. |
| **E · Laptop off 3 days, provider format change** | ops marks missed jobs, catch-up rules, quarantine, generation pointer unchanged | Correct; designed for a daemon the user does not need in Version A | Batch tool, no daemon. The next run fetches missing dates (idempotent by date). The schema check compares the column set and dtypes. On mismatch the file moves to `raw/_quarantine/`, the run exits non-zero and derived tables are untouched. Forward-only feeds (Version B RSS) record a coverage gap and are **never silently backfilled from another source.** |
| **F · Restatement months later** | revision envelope, predecessor link, reconstruction clock, derived lineage invalidation | Correct; the machinery is the bitemporal store | New `filings`/`facts` rows with a later `available_at`. The old rows are never overwritten. `asof(old_t)` returns the original, `asof(now)` returns the restated value. **Derived data is never cached; it is recomputed from raw**, so there is nothing to invalidate. The report lists restatements found. |

The comparison shows that every v1.1 safety property that matters (R5, R6 and the fail-loudly half of R12) survives in v2.0 with roughly one tenth of the mechanism. The properties that do not survive (revocation epochs, timestamp authority, runtime sandbox, generation publisher) protect against threats that do not apply to a single student working on public data on their own laptop.

---

## Phase 2 · Comparison against existing open-source systems

### 2.1 What I could check

PyPI metadata [Fetched, pypi.org JSON, 21 Dec 2026]:

| Package | Latest | Uploaded | Licence (PyPI field) |
|---|---|---|---|
| zipline-reloaded | 3.2.1 | 2026-10-25 | (blank) |
| pyalgotrade | 0.20 | 2018-08-21 | (blank) **stale** |
| backtrader | 1.9.78.123 | 2023-04-19 | GPLv3+ **no release in 3½ yrs** |
| vectorbt | 1.2.2 | 2026-11-28 | (blank) |
| bt | 1.4.1 | 2026-10-10 | MIT |
| cvxportfolio | 1.5.1 | 2025-07-06 | GPLv3 |
| nautilus_trader | 1.231.0 | 2026-08-02 | LGPL-3.0+ |
| beancount | 3.2.3 | 2026-05-05 | GPL-2.0 |
| nsepython | 2.101 | 2026-10-07 | "GNU" |
| jugaad-data | 0.37.4 | 2026-11-21 | "YOLO" (**ambiguous**) |
| nselib | 2.5.1 | 2026-05-01 | (blank) |
| skfolio | 1.17.11 | 2026-12-18 | BSD-3 |
| riskfolio-lib | 7.4.1 | 2026-11-04 | BSD-3 |
| pyportfolioopt | 1.6.0 | 2026-02-26 | MIT |
| empyrical-reloaded | 0.7.3 | 2026-11-16 | (blank) |
| pyfolio-reloaded | 0.10.3 | 2026-12-02 | (blank) |
| alphalens-reloaded | 0.5.1 | 2026-10-26 | Apache |
| QuantLib | 1.44.1 | 2026-12-17 | BSD-3 |
| pyqlib | 0.9.7 | 2025-08-15 | (blank) |
| openbb | 5.0.0 | 2026-09-29 | Apache-2.0 |
| exchange-calendars | 4.13.4 | 2026-11-29 | (blank) |
| pandas-market-calendars | 5.7.2 | 2026-12-14 | MIT |
| freqtrade | 2026.11 | 2026-11-30 | (blank) |

A blank PyPI licence field does **not** mean the project is unlicensed. It means I did not verify the licence. I did not query LEAN, FinRL, FinGPT, FinRobot, Hummingbot, NSEPython's repo licence, Portfolio Performance's release cadence or OpenAlgo's licence.

### 2.2 Deep reviews (README plus named source files, via raw.githubusercontent.com)

| # | Repo (file read) | What it actually does (from the file) | Lesson for portfolio-lab | Adopt / Don't |
|---|---|---|---|---|
| 1 | **microsoft/qlib**: README, `qlib/data/dataset/handler.py` (785 lines), `scripts/data_collector/pit/README.md` | README lists a "Point-in-Time database" released Mar 2022. The PIT collector pulls quarterly Chinese data from baostock. The normalizer uses report publication dates, **or calendar offsets of 45 days (quarterly) / 90 days (annual) when a publication date is missing**. `DataHandlerLP` has learn/infer processor pipelines with fit sequences. | A mature project solved missing publication dates with **one conservative lag constant**, not a bitemporal envelope. Copy that. The handler/processor framework is general ML plumbing we don't need. | **Adopt the pattern** (publication date, else conservative lag). **Don't adopt** the framework. |
| 2 | **stefan-jansen/zipline-reloaded**: README, `src/zipline/data/adjustments.py` (717 lines) | Split, merger and dividend adjustments live in SQLite tables keyed by `effective_date, ratio`. Dividend back-adjustment ratio = `1.0 - amount / previous_close`. Rows with NaN or ratio ≤ 0 are **dropped with a logged warning**. | Use the same ratio formula and the same validation (reject non-positive ratios). Our version should **stop**, not drop, because a dropped dividend biases returns silently. | **Adopt formula + validation.** **Don't adopt** bundles. exchange_calendars has XBOM, not XNSE [Prior], so an NSE calendar would need custom work anyway. Our sessions come from bhavcopy dates. |
| 3 | **beancount/beancount**: `beancount/parser/booking_full.py` (1,049 lines) | The module comments say: booking happens **only on inventory reductions**. Under FIFO "the 10 oldest shares would be selected". The system should "**fail early if reduction is undefined**". | That is exactly the lot rule we need (demat FIFO) and exactly the failure philosophy. The full Beancount DSL is too much as a dependency for one account. | **Adopt the principles** in our own ~150-line FIFO. Optional later: export ledger rows to Beancount for the user's real books. |
| 4 | **cvxgrp/cvxportfolio**: README | Policy objects (`MultiPeriodOptimization`) with return/risk forecasts, transaction and holding cost models. "At each point in the back-test, the policy object only operates on" past data. GPLv3. | Confirms the right shape: **policy = function of past data; simulator owns costs.** The optimizer is unnecessary because our rule is rank-and-weight, not optimisation. That rule was chosen after the beta-band optimizer flaw found in Round 1. | **Don't adopt.** Keep the policy/simulator split. |
| 5 | **skfolio/skfolio**: README | sklearn-style portfolio estimators. Cross-validation includes **WalkForward and CombinatorialPurgedCV**. Also HRP, risk budgeting, nested clusters. BSD-3. | If Version C ever compares optimizers, use skfolio's CPCV rather than building PBO/CPCV ourselves. | **Defer (Version C).** |
| 6 | **polakowo/vectorbt**: README | Vectorised backtesting and parameter sweeps over many combinations at once. | Our core is about 40 quarterly rebalances × 30 names (2017–2026). A pandas loop is fast enough. Vectorised sweeps make overfitting cheap. | **Don't adopt.** |
| 7 | **OpenBB-finance/OpenBB**: README | Now "Open Data Platform": "connect once, consume everywhere" integration of proprietary, licensed and public sources into Python, Excel, MCP and REST. | Infrastructure for teams. Our provider count should be about 4, not 39. | **Don't adopt.** |
| 8 | **marketcalls/openalgo**: README | A self-hosted Flask + React **trading platform** with 39 broker plugins (incl. AngelOne, Fyers, Upstox, Zerodha). "Market-data entitlement… vary by adapter and broker account." Has a semi-auto mode with manual approval. | Strong evidence that broker normalisation is a product in itself. We should **not** write 3 broker adapters (v1.1 planned angel, fyers, upstox). Pick one broker API for cross-checks in Scenario B. Licence not checked. | **Don't adopt** (execution platform). Reference only. |
| 9 | **jugaad-py/jugaad-data**: README | Downloads bhavcopy, F&O bhavcopy, index OHLC, **index P/E and Total Return Index** from niftyindices, and RBI data. Built-in caching "to play nice with NSE… and avoid getting blocked". PyPI licence string is "YOLO". | Confirms that index TRI history and bhavcopy are *reachable*. The caching note shows NSE blocks heavy clients. **The licence is ambiguous and it fetches from the NSE website**, whose terms I have not verified. | **Use as a reference or for one-off manual pulls only.** Keep our own small fetchers, rate-limited. Record terms in SOURCES.md. |
| 10 | **RuchiTanmay/nselib**: README | NSE data wrappers (capital market, derivatives, indices). | Same rights caveat as jugaad. | Reference only. |
| 11 | **stefan-jansen/alphalens-reloaded**: README | Information-coefficient tear sheets, turnover analysis for factor signals. Apache. | Good fit for evaluating analyser and sentiment **signals** (IC by horizon) in Version B before any overlay trades. | **Adopt in Version B** (optional dependency). |
| 12 | **TauricResearch/TradingAgents**, **virattt/ai-hedge-fund**: READMEs | Multi-agent LLM trading research. ai-hedge-fund: "educational and research purposes only… Not intended for real trading". TradingAgents: "does not place trades". | Together with the debate literature (§3.1), this argues against LLM agents in the decision path. | **Don't adopt.** |
| 13 | **ProsusAI/finBERT**: README | FinBERT weights on Hugging Face. Training data is Financial PhraseBank. Licensing is on the model card. | Supports **3-class** as the standard label set. PhraseBank is English news sentences, not Indian disclosures or Hinglish. | Baseline classifier in Version B; check the model card licence before use. |
| 14 | **QuantConnect/Lean**: readme | Modular C# engine with pluggable models. | Wrong language and scale. | Don't adopt. |
| 15 | **portfolio-performance/portfolio**: README | Desktop app (Java/Eclipse, EPL) to track and evaluate a real portfolio. | **The user's real holdings dashboard already exists.** Don't build one. | **Use instead of building `app/`** for real-money tracking. |

**Not reviewed (named in the prompt):**
- Backtrader and PyAlgoTrade: excluded by their staleness signals above.
- Zipline (original), bt, PyPortfolioOpt, Riskfolio, QuantLib, pandas-datareader, Empyrical, Pyfolio, FinRL, FinGPT, FinRobot, NautilusTrader, Freqtrade, Hummingbot, NSEPython: only PyPI metadata or nothing.

I make no claims about their internals.

### 2.3 Architecture comparison matrix

The v1.1 and v2.0 columns are from documents. Columns for other repos are from the README or source read above. A blank cell (—) means not checked.

| Dimension | v1.1 plan | v2.0 plan | qlib | zipline-r | cvxportfolio | beancount | OpenAlgo |
|---|---|---|---|---|---|---|---|
| Primary purpose | Research + paper + governance | Research → personal decision | ML quant research | Event-driven backtest | Policy backtest/optim. | Double-entry ledger | Live trading platform |
| PIT mechanism | Bitemporal envelopes on 27 tables | `available_at` + `asof()` + no derived cache | Publication date or 45/90-day lag | Bundle ingestion dates | Policy sees past only | n/a | n/a |
| Corporate actions | Versioned action legs | Ratio + basis-split rows, fail-early | — | Ratio tables, warn-and-drop | — | Manual entries | Broker-side |
| Lot accounting | lots + postings + book_state | FIFO lots in one ledger | — | Positions only | Holdings | Booking methods incl. FIFO, fail-early | Broker-side |
| Costs/tax | Dated rules + law_map + household | Dated cost/tax YAML, per-lot | — | Commission/slippage models | Cost models | n/a | Broker |
| Providers | 39 candidate adapters | 4 (A), +3 (B) | baostock/Yahoo collectors | Bundles | Yahoo by default | n/a | 39 brokers |
| Enforcement | import-linter forbidden contracts + runtime denial | Tests only | — | — | — | — | — |
| Would we reuse it? | — | — | Pattern only | Formula only | Split only | Principle (optional export) | No |

---

## Phase 3 · The AI diminishing-returns paradox

### 3.1 What the literature supports [Search: abstracts and summaries only]

- **Huang et al., "Large Language Models Cannot Self-Correct Reasoning Yet"** ([arXiv 2310.01798](https://arxiv.org/abs/2310.01798), [ICLR 2024 poster](https://iclr.cc/virtual/2024/poster/18956)). Without external feedback, LLMs struggle to self-correct, and performance sometimes degrades after self-correction.
  - Relevance: rounds 5–7 of this project had **no external feedback**: no code, no data, no measured failures.
- **Gema et al., "Inverse Scaling in Test-Time Compute"** ([arXiv 2507.14417](https://arxiv.org/abs/2507.14417)). Longer reasoning lowered accuracy on tasks with distractors and spurious features. A LessWrong comment raises a possible confound (confused models reason longer *and* err).
  - Relevance: longer review prompts pulled in more "distractor" concerns, such as revocation epochs.
- **Wynn, Satija & Hadfield, "Talk Isn't Always Cheap"** ([arXiv 2509.05396](https://arxiv.org/abs/2509.05396), [ICML 2025](https://icml.cc/virtual/2025/49332)). Multi-agent debate can underperform majority voting, and agents amplify each other's errors.
- [arXiv 2610.35930](https://arxiv.org/pdf/2610.35930): debate gave about +1 point accuracy but made agents' errors more correlated.
- [M3MAD-Bench, arXiv 2601.02854](https://arxiv.org/pdf/2601.02854): "Collective Delusion" (mutual reinforcement of a wrong assumption) is 65% of failed debates.

**Limits of this evidence.** These studies measure accuracy on benchmark tasks, not architecture quality. They support a mechanism (feedback-free iteration drifts, and peers reinforce each other's assumptions). They do not *prove* that any particular round here was worse. The verdict below rests on the inventory, not on the papers.

### 3.2 Evolution and marginal value by round [Estimate, with counts where stated]

| Round | Author | Main additions | Genuine fixes | Complexity added | Net marginal value |
|---|---|---|---|---|---|
| R1 | Opus review of two reports | Optimizer flaw (beta-band min-var tilts to high beta, from my CVXPY simulation), Sharpe-test power problem | 2 major, both supported by computation | Low | **High** |
| R2 | User | INR base case | Reframed everything (costs, tax, funds) | None | **High** |
| R3 | Astra + Opus | Fund controls, tax facts, corrections of three Opus errors (13.60% same-beta control, invalid S&P scaling, no XNSE) | ≥7 factual fixes | Medium (Branch A/B, falsification set) | **High** |
| R4–5 | Astra decision doc + Opus Final-Pipeline | Free data catalogue, falsification thresholds, L0–L14 with 15 layers, 5 sentiment channels | Data catalogue genuinely useful | **High**: 15 layers, Q/G/S/F/C overlays, 199 placebos | **Medium**. Overengineering starts here, and **it is partly mine.** |
| R6 | Opus Repo-Plan v1.0 | 15 packages, import-linter layers, M0–M10 | Book interface, PIT table idea | High | **Low–medium** |
| R7 | ChatGPT v1.1 | 30 changes, 27 tables, rights, sealing, runtime denial, generations | 3 essential + some productive (below) | **Very high** | **Negative on completion feasibility**, small positive on correctness |

### 3.3 Classification of every v1.1 change (C1–C30). The counts are measured from my classification.

| Class | IDs | Count | % of 30 |
|---|---|---|---|
| Essential | C1 decision cutoff for portfolio state; C10 issuer/security/listing + action legs; C16 data/personal outside Git | 3 | 10% |
| Productive (keep, usually simplified) | C4, C6, C8, C11, C12, C14, C15, C19, C21, C23, C24, C25, C26, C28, C29 | 15 | 50% |
| Conditional (only if Version B/C) | C13 sentiment versioning/confirmations; C22 scheduling from M0 | 2 | 6.7% |
| Accidental (no harm, no value) | C27 admin CLI verbs; C30 versioning hygiene | 2 | 6.7% |
| Defensive overengineering | C2 revision envelopes everywhere; C3 derived lineage tables; C7 migration + atomic generations; C20 governance-first M0 | 4 | 13.3% |
| AI-induced (concern introduced by review dynamics, not by the user's threat model) | C5 rights default-deny + revocation propagation; C9 forbidden-complement + runtime denial; C17 RFC 3161 sealing; C18 dashboard revocation | 4 | 13.3% |
| Unresolved | — | 0 | 0% |

Counting items under-states the problem. **Weighted by build effort [Estimate]**, the 8 defensive and AI-induced items account for roughly **45–60%** of the v1.1 build hours. They also add no evidence toward R1–R4. Most of the 15 "productive" items are productive as *ideas* but over-specified as *mechanisms*. Each one is simplified in the Change Log.

### 3.4 Deletion experiment: remove each component, and ask what the research question or decision loses

| Removed | What breaks for R1–R4? | Verdict |
|---|---|---|
| RFC 3161 sealing | Nothing. A git tag plus a SHA-256 posted publicly (gist, OSF) before results gives equivalent pre-registration evidence for a student. | Delete |
| Rights epochs / revocation / lineage purge | Nothing, if licensed data never leaves `PFLAB_HOME` and is never committed. SOURCES.md records terms. | Delete; keep the "never commit data" rule |
| Runtime sandbox + forbidden-complement imports | Nothing that a look-ahead poisoning test doesn't catch better. The tests check *behaviour*, not imports. | Delete |
| Revision envelopes on 27 tables | Restatement handling. **Replaced** by append-only raw + `available_at` + recompute. | Replace |
| Generation manifests, writer lock, migrate.py | Crash safety for a daemon. A batch job that writes to a temp file and renames is enough. | Delete |
| law_map.yaml | Nothing in Version A. Old-Act/new-Act section numbers don't change rates. | Delete |
| Household incremental tax | Personal accuracy at the margin, not the comparison. A flat-rate per-lot tax plus an exemption is fair to both sides. | Defer |
| S overlay (automatic de-risk) | Nothing proven. No evidence exists that it helps. | Replace with event study |
| F overlay (flow regime) | Nothing proven; thresholds arbitrary | Defer to Version C |
| C overlay (beta-target cash) | Separate mandate. The 70/30 control already represents "lower risk". | Delete |
| 199 placebos → 100 | p-value resolution 1/101 instead of 1/200. Enough for a descriptive rank. | Simplify |
| Streamlit app | Nothing. Use Markdown/HTML reports and Portfolio Performance for real holdings. | Defer |
| 36 synthetic events, 100-issuer synthetic market | Some coverage. A 10-name synthetic market plus hand-computed golden cases covers the same invariants. | Simplify |
| **Point-in-time `asof()` + poisoning tests** | **Everything.** Results become meaningless. | **Keep** |
| **Cost + FIFO tax simulation** | **R1.** DIY vs fund is decided by costs and tax. | **Keep** |
| **Fund controls** | **R1.** | **Keep** |
| **Corporate-action handling** | **R2 correctness** | **Keep** |

### 3.5 Verdict

**Diminishing returns did occur.** Marginal value was high through R3, positive but mixed in R4–R6, and negative for completion feasibility in R7.

The mechanism matches the literature. Every round after R3 was review-without-feedback: no code, no data, no failures. In that setting reviewers maximise *what they can argue about*, which is threat models and edge cases, rather than *what they can test*.

Two caveats, both measured from the classification above:
- **ChatGPT's v1.1 was 60% essential or productive.** It is not a bad review. It is a correct review of the wrong question ("what could go wrong in a hedge fund?" rather than "what does a student need to answer R1–R4?").
- **I seeded the scale myself.** v1.0's 15 layers, 15 packages and import-linter layering invited exactly that kind of review.

---

## Phase 4 · Adversarial architecture review

### 4.1 Three candidate architectures

| Criterion | (a) v1.1 layered platform | (b) Modular monolith | (c) Research-first: notebooks + small package + CLI |
|---|---|---|---|
| Packages | 14 + app (measured) | 6–8 | 4–5 + notebooks |
| Time to first chart | Weeks (M0 governance first) [Estimate] | Days | **Hours–days** |
| Look-ahead safety | Strong (by construction) | Strong if `asof()` is the only data accessor | **Weak if notebooks query raw files directly.** Fixed by rule: notebooks import `pflab.data.asof` only. |
| Refactor cost later | High (contracts everywhere) | Low | Low–medium |
| Fit to 7–14 h/week | Poor | Good | **Best** |
| Risk | Never finishing | Some boilerplate | Notebook sprawl, hidden state |

**Recommendation: (c) evolving into (b).**
- Start with a small package (`data`, `signals`, `sim`, `report`, plus four modules: `config`, `cli`, `universe`, `portfolio`) and exploratory notebooks.
- Promotion rule: code used in two notebooks, or used by a report, moves into the package with a test.
- Version B adds `analyser/` and `sentiment/` as packages, which is the (b) shape.

### 4.2 Data architecture and PIT edge cases

**Raw is immutable and append-only.**
- Path: `PFLAB_HOME/raw/<source>/<yyyy-mm-dd download>/<file>`.
- A re-download is a new folder; nothing is overwritten. This replaces bitemporal envelopes: the "transaction time" is the folder date.

**Tables** are Parquet files rebuilt from raw by deterministic parsers. Each row carries:
- the natural key
- `available_at` (IST timestamp)
- `source_file`

**`asof(table, t)`** returns rows with `available_at ≤ t`, taking the latest per key.

**Derived data is never cached.** Features are recomputed inside each run; 40 rebalances × 100 names is small. This removes feature lineage entirely.

**Edge cases and their rules:**

| Edge case | Rule | Test |
|---|---|---|
| Missing publication time | Conservative lag. Prices: session close + 3h. Quarterly filings without a timestamp: quarter end + 60 days. Annual: + 90 days. Same pattern as qlib. | Poison test |
| Restatement | New row, later `available_at` | Golden case: decision at t unchanged |
| Index membership change | `available_at` = NSE announcement date; effective = effective date. Membership asof uses the effective date, **known only if announced before t**. | Golden case |
| Delisting / exit | Last price + exit event row. Sim sells at last price (or zero for a hard delisting, with a flag). | Golden case |
| Splits / bonus / dividends | Ratio rows by ex-date. Total return computed from raw close + actions. Missing ratio → stop. | Invariant: wealth conserved across a split |
| Demerger | Ratio + basis split %. Missing split % → stop. | Golden case |
| Suspension / no trade | No fill that session; carry the order to the next session; record it. | Golden case |
| Calendar | Session list = dates with a bhavcopy file. Special sessions are included automatically. | Count check vs known holidays |
| Revised flows (Version B) | Keep each download; `available_at` = download time for forward data | n/a in A |

### 4.3 Tool stack: one recommendation

| Tool | Verdict | Reason |
|---|---|---|
| Python 3.12 + **uv** + lockfile | Keep | Standard, fast, reproducible |
| **pandas** | Keep, as the single dataframe library | Data is small (about 100 names × 2,500 sessions). Two libraries means two mental models. |
| Polars | Don't | Same reason |
| **Parquet** (pyarrow) | Keep | Typed, compact |
| **DuckDB** | Keep as an *optional query tool*, not a catalog | Ad-hoc SQL over Parquet; no generations, no writer lock |
| Pydantic | Drop | Config is three YAML files; dataclasses + 30 lines of checks are enough |
| Pandera | Drop | Ten explicit validation functions are clearer |
| **pytest** | Keep | — |
| **Hypothesis** | Keep for ledger invariants only | Cheap, high value on FIFO and splits |
| import-linter | Drop | One developer, four packages. A single test asserts `signals` never imports `data.fetch`. |
| **Typer** | Keep (one CLI) | — |
| Streamlit | Defer | Reports are Markdown + PNG |
| Ollama / Transformers | Version B only, behind an optional extra | — |
| **GitHub Actions** | Keep: synthetic tests only | Free for a private repo within limits (not verified for this account) |
| cron/launchd | Version B only (forward recording) | Version A is run by hand |
| **ruff** | Keep | — |
| mypy | Optional, non-strict | — |
| matplotlib | Keep | Charts in reports |
| requests | Keep | Fetchers |

**Runtime dependencies in Version A: 8**
- pandas
- numpy
- pyarrow
- duckdb
- pyyaml
- typer
- matplotlib
- requests

**Dev dependencies: 3**
- pytest
- hypothesis
- ruff

---

## Phase 5 · Financial and statistical validity

### 5.1 Parameters: evidence, engineering default, or arbitrary

| Parameter | Value | Class | Basis | v2.0 action |
|---|---|---|---|---|
| Universe size | 100 | Engineering default | Matches Nifty 100; liquid enough for small orders | Use **Nifty 100 membership** (with a fallback, §11) |
| Liquidity rank | 60-session median traded value | Engineering default | Reasonable; only needed for the fallback universe | Fallback only |
| Names held | 25 | Arbitrary | — | **30**, to match Nifty100 LowVol30 for validation |
| Vol window | 252 sessions | Evidence / convention | The index methodology uses 1-year std dev of daily log returns [Search, NSE methodology doc dated Sep 2019] | Keep |
| Rebalance | Quarterly | Convention | Index reviewed quarterly [Search] | Keep |
| Retention buffer | — | Evidence | The index keeps an existing constituent if it ranks within the top 60 [Search] | **Add** (replication) |
| No-trade band | 1% | Engineering default | Turnover control | Keep; report 0% and 2% sensitivity |
| Weight | 4% equal | Arbitrary (1/25) | — | Two weightings: index-style (vol-based) and equal (3.33%) |
| Issuer cap | 6% | Engineering default | — | Keep (binds only under vol weighting) |
| Unintended cash limit | 10% | Arbitrary | — | Keep as a reported diagnostic, not a gate |
| Placebos | 199 | Engineering | p resolution 0.005 | **100** random 30-name books from the same asof universe |
| Common history | 36 months | Arbitrary | Has no statistical power (below) | Replace with the **full common window from Jan 2019** |
| Wealth tie margin | 1% | Arbitrary | — | Keep, declared as a personal preference, not inference |
| Beta target 0.70, S cut 25%, S cap 5%, F z ≤ −2, VIX top decile, 80% equity, profitability ≥ 30th pct | — | Arbitrary | No evidence presented in any round | Delete or defer |

### 5.2 Statistics: what can and cannot be claimed

**Power (computed).** The t-stat of an information ratio is approximately IR × √years. For t ≥ 2:

| Information ratio | Years needed |
|---|---|
| 0.5 | 16 |
| 0.3 | 44 |

The common fund window (2019–2026) is about 8 years. **No outperformance claim will be statistically significant.**

What the study can legitimately report:
1. Tracking error and tracking difference of the replication vs the official TRI (a data-correctness test).
2. After-tax, after-cost wealth of DIY vs funds over the window, with **stationary block-bootstrap 90% intervals** on the annualised difference.
3. Max drawdown and volatility (robust over 8 years).
4. The rank of the strategy among 100 placebos.
5. **A trial log**: every variant run is counted.

| Method | When to use it |
|---|---|
| **Deflated Sharpe ratio (DSR)** | Only when more than one variant is compared; the number of trials comes from the trial log |
| **PBO / CSCV** | Only in Version C with ≥8 variants. Use skfolio's CombinatorialPurgedCV, don't build it. |
| Bootstrap | Block length about 3 months of sessions (63) for daily active returns. Report sensitivity at 21 and 126. |

### 5.3 Benchmark fairness

| Issue | Rule |
|---|---|
| Price vs total return | Always compare against **TRI**, never the price index |
| Fund expense | Use actual fund **NAV** (net of TER and tracking costs), not index TRI, for the investable control. Index TRI is used only for the replication test. |
| Tax asymmetry | **The main asymmetry.** A fund's internal rebalancing is untaxed for the investor. DIY rebalancing realises STCG/LTCG every quarter. Report wealth **after liquidation** at the end (both taxed) and **pre-liquidation** (DIY taxed along the way). |
| Costs | DIY pays STT 0.1% each side, stamp 0.015% on buys, exchange and SEBI fees, GST, DP charge ₹15.34 per scrip per sell day [Prior]. Funds pay stamp 0.005% on purchase [Prior]. |
| Cash flows | Same initial ₹ amount and same contribution dates for every book |
| Common window | Starts when all controls have NAV (see below) |

**Fund histories:**

| Control | Product and start | Tag |
|---|---|---|
| Nifty100 Low Vol 30 | ICICI Pru ETF since about 3–4 Jul 2017 (aggregator sources differ by a day). FOF launched 23 Mar 2021 (allotment 12 Apr 2021). | [Search] |
| Nifty200 Quality 30 | SBI ETF late 2018 (sources say 26 Nov or 17 Dec 2018). ABSL ETF 10 Aug 2022, ICICI ETF 10 Aug 2023, SBI index fund around May 2025, Kotak ETF NFO June 2025. Index base date 1 Apr 2005. | [Search] |

**Implication.** A common window from **January 2019** exists *today* using ETF NAVs, which gives about 8 years. v1.1's plan to wait for 36 forward months ("2027–28") is unnecessary for the historical comparison.

**Caveat: ETF NAV ≠ investor return.** An ETF investor buys at market price, not NAV, and pays brokerage. Thin ETF liquidity can mean a premium or discount. Treat ETF NAV as a slightly optimistic control. For a Nifty 50 index fund (direct growth), NAV is the investor's return.

### 5.4 India facts register

Every fact here was established in an earlier round (Astra- or Opus-verified, [Prior]) unless tagged otherwise. **None were re-verified today, 21 Dec 2026.** Re-check each one against the official text before it enters `tax.yaml` or `costs.yaml`.

| Fact | Status | Source / tag |
|---|---|---|
| Equity STCG 20%, LTCG 12.5% above ₹1.25 lakh, for transfers on/after 23 Jul 2024 | Confirmed [Prior] | Finance (No.2) Act 2024 |
| Before 23 Jul 2024: STCG 15%, LTCG 10% above ₹1 lakh | Confirmed [Prior] (needed for the 2019–2024 sim) | Finance Act 2018 regime |
| 4% health and education cess | Confirmed [Prior] | — |
| §87A rebate excludes special-rate gains (§111A/§112A) | Confirmed [Prior] (corrected by Astra) | — |
| Grandfathering 31 Jan 2018 | Confirmed [Prior]; **irrelevant if the sim starts in 2019** | — |
| Debt/liquid funds bought on/after 1 Apr 2023 taxed at slab | Confirmed [Prior] | §50AA |
| Income-tax Act 2025 in force from 1 Apr 2026; rates carried over | Partial [Prior]: effective date confirmed, rate mapping not individually checked | — |
| STT 0.1% each side on equity delivery | Confirmed [Prior] | — |
| Stamp duty 0.015% buyer (delivery); 0.005% on fund purchases | Confirmed [Prior] | — |
| DP charge ₹15.34 per scrip per sell day | Confirmed [Prior] for Zerodha; **broker-specific** | — |
| GST 18% on brokerage and fees | Confirmed [Prior] | — |
| Equity-fund redemption STT 0.001% | Confirmed [Prior] | — |
| T+1 settlement phased from 25 Feb 2022, complete 27 Jan 2023 | Confirmed [Prior] | — |
| Quarterly results within 45 days, annual within 60 days (LODR Reg 33) | Unverified this session | Used only as the conservative lag basis (60/90 days are looser) |
| Earnings-call transcripts within 5 working days | Confirmed [Prior] | LODR Reg 46 |
| Nifty100 LowVol30: 30 least volatile of Nifty 100, 1-year std dev of daily log returns, F&O-eligible, vol-based weights, quarterly review, top-60 retention | Partial [Search]: methodology doc dated Sep 2019; **current version not checked**; exact weight formula and caps not confirmed | NSE methodology PDF |
| Nifty200 Quality 30 base date 1 Apr 2005 | Confirmed [Search] (factsheet) | — |
| exchange_calendars has XBOM, not XNSE | Confirmed [Prior] (Astra) | — |

---

## Phase 6 · Strengthening the intelligence

### 6.1 Smallest useful finance analyser (Version B)

**Purpose: red flags for exclusion and attribution, not stock picking.**

| Metric | India fit | Financials (banks/NBFC/insurers) | Include in v1? |
|---|---|---|---|
| Cash conversion (CFO / net profit, 3-yr) | Good. Ind AS cash-flow statements exist from 2016–17. | **Not meaningful** | **Yes** |
| Total accruals ((NI − CFO)/avg assets) | Good | Not meaningful | **Yes** |
| Receivable days, inventory days (Δ vs 3-yr median) | Good. Common in Indian forensic practice. | n/a | **Yes** |
| Interest cover, net debt/EBITDA | Good | Not meaningful | **Yes** |
| Promoter pledge % (shareholding pattern) | **India-specific and important** | Applies | **Yes** (governance flag) |
| Auditor resignation / qualified opinion | India-specific; disclosed under LODR | Applies | **Yes**, manual or announcement-based |
| Piotroski F-score | Indian evidence exists, mostly in value or small-cap samples [Search: IIM Calcutta 2009 paper; Singh & Kaur 2015, IJLMA; an ISB dissertation using Prowess 2013–2022] | Not designed for financials | Yes, as a summary score |
| Beneish M-score | One Indian study of 1,123 manufacturing firms (Decision, 2018) [Search]; findings not retrieved | Not for financials | **Flag only**, no threshold claims |
| Altman Z | Built for US manufacturers; Indian variants exist (not verified) | No | No |
| Gross profitability / QMJ | Needs a cross-section and long history | No | Defer |

**Financials are excluded from analyser v1.** They still count in the low-vol book.

That is a known gap: banks and NBFCs are a large share of the Nifty 100, so the flags cover only the non-financial names. The report must state that coverage share.

### 6.2 Sentiment channels

| Channel | Free? | History? | PIT? | Signal type | Version B rank |
|---|---|---|---|---|---|
| NSE/BSE corporate announcements (RSS or filings) | Yes | Archives visible | **Exchange timestamp** | Disclosure events | **1** |
| Earnings-call transcripts | Yes (company sites, exchange filings) | Yes | Filing time | Tone, guidance | 2 (Version C credibility tracker) |
| Institutional positioning (FPI/DII flows, participant OI, PCR, VIX, delivery %) | Yes | Yes | Publication time (revisions possible) | **Market regime, not sentiment** | 3, descriptive panel only |
| GDELT | Yes | Yes (15-min) | Record timestamps | News tone, coverage | 4 |
| Publisher RSS (ET, BS, Mint, …) | Yes | **Current items only** | Fetch time | News | 5, forward only |
| Wikipedia pageviews | Yes | From 2015 (not re-verified) | Daily | Attention | 6 |
| ValuePickr (Discourse JSON) | Visible | Yes | Post time | Retail discussion; terms unverified | 7 |
| YouTube API | Quota 10k units/day [Prior] | Partial | Yes | Retail | Not recommended |
| Reddit, X | Approval / paid [Prior] | — | — | — | Excluded |
| Telegram | Terms prohibit scraping [Prior] | — | — | — | Excluded |

**Label scheme: 5-point vs 3-class vs binary.**
- The standard public benchmark, Financial PhraseBank behind FinBERT, is **3-class**.
- Finer scales usually have lower inter-rater agreement. That is a general annotation observation; I found no India-specific measurement.
- With about 300 hand labels from one rater, 5 classes leave about 60 per class or fewer.

**Recommendation: 3-class (neg/neutral/pos) + binary materiality + abstain.** Test 5-point only if the 3-class labels show a measurable event-study effect.

**Ranked uses:**
1. A holdings-watch list in the report (human attention)
2. An event-study dataset (research)
3. An overlay, only after (2) shows an effect out of sample

### 6.3 Innovations: ten considered, three recommended

| # | Idea | Feasible in budget? | Recommended |
|---|---|---|---|
| 1 | **Counterfactual exclusion attribution on LowVol30**: "the index minus names with red flag X, PIT", explained name by name | Yes (Version B) | **Yes, as the core research contribution** |
| 2 | **After-tax DIY-vs-ETF replication study for an Indian retail investor** (STT, DP, STCG churn) | Yes (Version A) | **Yes, the Version A deliverable**. Novelty not verified. |
| 3 | **Management guidance credibility**: transcript guidance vs later XBRL actuals | Hard (parsing guidance) | **Yes, Version C** |
| 4 | XBRL restatement tracker for Indian filings | Medium | Not now (falls out of #1's data for free) |
| 5 | Hinglish financial sentiment dataset | Labelling cost; no public dataset found [Prior] | No |
| 6 | Pledge-change early-warning | Medium | Folded into #1 as a flag |
| 7 | LLM summary cards per company | Easy, low research value | No |
| 8 | Flow-regime timing (F) | Arbitrary thresholds | No |
| 9 | Retail attention vs low-vol anomaly | Data thin | No |
| 10 | Optimizer comparison with CPCV | Needs ≥8 variants; overfitting risk | No (Version C) |

---

## Phase 7 · Data feasibility

The columns are kept separate because they answer different questions:
- **Visible:** you can see the data on a website.
- **Downloadable:** a file or API exists.
- **Legally usable:** the terms permit personal research use.
- **History:** it goes back far enough.
- **PIT:** it carries a time the information became known.

| Dataset | Visible | Downloadable | Legally usable | History | PIT-suitable | Scenario |
|---|---|---|---|---|---|---|
| AMFI scheme NAV history | Yes | Yes | Likely (public); terms not read | Since inception | Yes (NAV date; evening publication) | A |
| niftyindices index & TRI history | Yes | Yes (site; jugaad wraps it) | **Unverified** | From base date | Yes for index values | A |
| NSE equity bhavcopy (EOD) | Yes | Yes (archives) | **Unverified**; NSE blocks heavy clients | Long (exact start not verified) | Yes (raw prices) | A |
| NSE corporate actions list | Yes | CSV export (not verified) | Unverified | Partial | Ex-date yes; announcement date partial | A |
| Nifty 100 historical membership | Index-change press releases | Manual compilation | Unverified | **Completeness unverified** | Yes (announcement date) | A, **the critical risk** |
| Index factsheets (current constituents/weights) | Yes | PDF | Unverified | Monthly back-issues partial | Yes | A (validation) |
| RBI / FBIL T-bill, repo | Yes | Yes | Public | Long | Yes | A (cash) |
| Broker API daily OHLC (Angel, Upstox, Fyers) | With account | API | Broker API terms (personal) | Fyers free plan about 5 yrs daily [Prior] | Yes, but **no delisted names likely** | B |
| XBRL financial filings (NSE/BSE) | Yes | Per filing | Public filings | Start of XBRL mandate not verified | **Yes** (filing timestamp) | A/B |
| Screener.in exports | Yes | Export (account; tier not verified) | Terms unverified | ~10 yrs | **No** (latest restated values) | A, for exploration only |
| Shareholding patterns (pledge) | Yes | Per filing | Public | Yes | Yes | B |
| FPI (NSDL) / DII flows | Yes | Yes | Public | Yes | Publication-time; revisions | B |
| Participant OI, VIX, delivery % | Yes | Daily reports | Unverified | Yes | Yes | B |
| Earnings-call transcripts | Yes | PDFs | Public disclosures | Since about 2019–2021 for many firms (not verified) | Yes | C |
| GDELT | Yes | Yes | Open | Yes | Yes | B |
| CMIE Prowess (IITD) | Via library | Export | Institutional licence: research use, no redistribution (terms not seen) | Long, standardised | **Vintages not verified** | C |
| NSE research data-sharing (SEBI circular 20 Dec 2024) | Application | On approval | By agreement | — | — | C |
| Kite Connect | — | ₹500/month [Prior] | API terms | Historical-data inclusion not verified | Yes | D |

**Scenarios:**

| Scenario | What you can do | What you cannot |
|---|---|---|
| **A · Free only** | Fund comparison (AMFI + TRI) fully. LowVol30 replication from bhavcopy + actions + compiled membership. Analyser on hand-pulled XBRL for about 70 non-financial names. | Clean rights certainty for NSE-site data; long sentiment history |
| **B · + broker account** | Cross-check prices and adjustments on surviving names. Forward paper recording via API. Smoother daily updates. | Delisted history |
| **C · + IITD institutional** | Prowess fundamentals (if export allowed), standardised history, possibly PIT vintages; NSE research data by application | Taking data off institutional terms; publishing it |
| **D · ₹1,000–2,000/month** | One paid data API or screener tier (prices not verified) | Nothing essential that A+B+C can't give; **not recommended** before Version A is done |

---

## Phase 8 · Effort

These are **estimates, not measurements**. Nothing has been built. "Difficult" means a plausible bad case (messy corporate actions, missing membership history), not a worst case.

| Subsystem | Best | Realistic | Difficult | Maintenance / month |
|---|---|---|---|---|
| Repo, uv, CI, test skeleton | 2h | 4h | 6h | 0 |
| Fund & TRI loaders + fund comparison report | 6h | 10h | 16h | 0.5h |
| Bhavcopy fetch/parse/store (2017–2026) | 4h | 8h | 14h | 0.5h |
| Corporate actions (about 150 names, 9 yrs) | 6h | 12h | 25h | 1h |
| Nifty 100 membership history | 3h | 8h | 20h (or switch to fallback universe) | 0.5h/quarter |
| `asof()` + poisoning tests | 2h | 4h | 6h | 0 |
| Replication + tracking error | 4h | 8h | 15h | 0 |
| Sim: rebalance, costs, FIFO, tax | 6h | 10h | 16h | 0.5h |
| Placebos, bootstrap, report | 3h | 6h | 10h | 0 |
| **Version A total** | **36h** | **70h** | **128h** | **about 2–3h/month** |

The milestone breakdown in Build-Roadmap.md sums to 37 / 70 / 125h. The difference is rounding in how subsystems are grouped.
| XBRL fetch/parse for about 70 names | 10h | 25h | 50h | 2h |
| Analyser metrics + flags + counterfactual | 8h | 15h | 25h | 0.5h |
| Announcements capture + labelling 300 items + classifier baselines | 12h | 25h | 45h | 2h |
| Event study + alphalens IC | 6h | 12h | 20h | 0 |
| Forward paper recording (scheduler, broker read API) | 8h | 15h | 30h | 2h |
| Positioning panel | 4h | 8h | 15h | 1h |
| **Version B additional** | **48h** | **100h** | **185h** | **about 7–8h/month** |
| **v1.1 as designed** (73 files, 27 tables, 39 adapters) | 600h | **900–1,600h** | 2,000h+ | 15–30h/month |

**Scope note.** The realistic figure for Version A (70h) is above the prompt's 40–60h band. Version A as frozen fits 40–60h only if two things go reasonably well:
- membership history compiles cleanly, or the fallback universe is accepted;
- corporate actions are mostly splits, bonuses and dividends.

The roadmap's **stopping point S1 (fund comparison, about 15h)** guarantees a useful result well inside the band.

**Calendar time for Version A (36 / 70 / 128 h):**

| h/week | Best | Realistic | Difficult |
|---|---|---|---|
| 7 | 5 wks | 10 wks | 18 wks |
| 10 | 4 wks | 7 wks | 13 wks |
| 14 | 3 wks | 5 wks | 9 wks |

**Calendar time for Version B (another 100h realistic):** 14 weeks at 7 h/week, 10 at 10, 7 at 14.

**Critical path:** bhavcopy store → corporate actions → membership history → **replication tracking error passes** → DIY sim → report. Everything in Version B depends on the replication passing, because the analyser counterfactuals are deltas against the replicated index.

---

## Phase 9 · Rebuilt architecture: summary (full detail in Final-Pipeline-v2.0.md and Repo-Plan-v2.0.md)

| Version | Scope | Hours (realistic) | Delivers |
|---|---|---|---|
| **A** (frozen) | Funds comparison; LowVol30 replication; after-tax DIY-vs-ETF study; placebos | 40–70h | The personal decision (R1) and a validated data core (R2, R5, R6, R7) |
| **B** | + PIT analyser red flags + counterfactual exclusions; + announcement sentiment event study; + forward paper (only if DIY survives A) | +100h (150–250h total band) | The original vision (R3, R4, R8) on top of validated data |
| **C** | Management credibility, Prowess, optimizers with CPCV, F overlay research, dashboard | Open-ended (400h+) | Only if B produces a signal worth pursuing |

**Chosen: Version A now, Version B gated on A's acceptance tests.**

---

## Phase 10 · Change control (summary; the full rules are in Architecture-Freeze.md)

**The 10 questions.** Any proposed change must answer all ten in writing in `DECISIONS.md`:
1. Which observed failure, measurement or dataset motivates it? ("A reviewer thought of it" is not an answer.)
2. Which research question (RQ1–RQ4) or decision does it serve?
3. What breaks if we don't do it? Name the test or report line.
4. What is the smallest version?
5. Hours to build, and hours per month to maintain?
6. Does it add a dependency, provider, package, abstraction or table?
7. Can an existing mature library do it?
8. How will we know it worked? Name the acceptance test.
9. What gets deleted or deferred to pay for it?
10. Does it change a frozen parameter after results were seen? If yes, it is logged as a new trial.

---

## Phase 11 · Red-team passes (what each changed)

**Pass 1 · Senior engineer**

| Attack | Change made |
|---|---|
| "Recompute-from-raw breaks if a re-download overwrites raw." | Raw is append-only by download date. Parsers read the newest download per date but keep older ones. A golden test checks that changing the newest download for a date leaves earlier `asof` results intact. |
| "Notebooks will bypass `asof`." | Rule plus test: the package exposes only `asof()`/`load()` readers. The notebook template imports only from `pflab`. CI greps notebooks for `read_parquet(`. |
| "One CLI touching the network in tests" | Fetchers live only in `pflab.data.fetch`. Tests run with no network and fixtures in `tests/fixtures/`. |
| "Format drift" | A schema check per source (expected columns + dtypes). On mismatch: quarantine and stop. |

**Pass 2 · Quant researcher**

| Attack | Change made |
|---|---|
| "If Nifty 100 membership history is incomplete, replication tracking error will be large and you won't know why." | Two universes. U1 = compiled index membership. U2 = top 100 by 252-session median traded value from bhavcopy (survivorship-free by construction, since bhavcopy includes later-delisted names). Report both. Replication acceptance uses U1. If U1 can't be built, fall back to U2 and drop the tracking-error target to "correlation and drawdown match" with a written note. |
| "Fund NAV vs index TRI conflates TER." | Replication is tested against **TRI**. The investable comparison uses **NAV**. |
| "Tax asymmetry hidden" | Both pre- and post-liquidation wealth are reported. |
| "Garden of forking paths" | `trials.csv` appended automatically by every `pflab run`. The variant count is shown in every report. |
| "Inverse-vol weighting formula unconfirmed" | Weighting is a declared assumption: w ∝ 1/σ, capped and redistributed. Equal weight is always run alongside. The replication report shows tracking error for both. |

**Pass 3 · Student developer**

| Attack | Change made |
|---|---|
| "Corporate actions for 150 names × 9 years will eat a month." | Sim window starts **Jan 2019** (avoids grandfathering, aligns with fund history). The action table starts from NSE's list, and **only names that ever entered U1/U2 top 120** are cleaned. TRI tracking-error spikes point to missing actions, so fixes are driven by error, not by completeness. |
| "Nothing to show for two weeks kills motivation." | S1 (fund comparison chart) lands in **week 1–2** without bhavcopy. |
| "Exam weeks" | Milestones have stopping points that leave the repo working. No daemon in Version A, so missed weeks cost nothing. |

---

## Phase 12 · Deliverables

| File | Purpose |
|---|---|
| Independent-Audit.md | This file |
| Final-Pipeline-v2.0.md | Standalone pipeline |
| Repo-Plan-v2.0.md | Standalone repo plan |
| Change-Log-v2.0.md | Every change from v1.0/v1.1 with its action |
| Build-Roadmap.md | 7/14/30 days, milestones, stopping points |
| Architecture-Freeze.md | Under 2 pages; the rules from today on |

**Sources used in this audit** (beyond the uploaded documents):
- Huang et al. — [arXiv 2310.01798](https://arxiv.org/abs/2310.01798)
- Gema et al. — [arXiv 2507.14417](https://arxiv.org/abs/2507.14417), with the [Anthropic alignment blog post](https://alignment.anthropic.com/2025/inverse-scaling) and [LessWrong discussion](https://www.lesswrong.com/posts/gbJJpm92jtxiD9zag)
- Wynn et al. — [arXiv 2509.05396](https://arxiv.org/abs/2509.05396)
- [arXiv 2610.35930](https://arxiv.org/pdf/2610.35930)
- [arXiv 2601.02854](https://arxiv.org/pdf/2601.02854)
- [NSE Nifty100 Low Volatility 30 methodology](https://archives.nseindia.com/content/indices/Method_Nifty100_Low_Volatility_30.pdf) and [factsheet](https://www.niftyindices.com/Factsheet/Nifty100_LowVolatility30.pdf)
- [Nifty200 Quality 30 factsheet](https://www.niftyindices.com/Factsheet/Factsheet_NIFTY200_QUALITY30.pdf)
- Fund dates:
  - [Upstox: ICICI LowVol30 ETF](https://upstox.com/etfs/icici-pr-nif-lw-vl-30-etf-share-price/INF109KC19U5)
  - [Groww: FOF](https://groww.in/nfo/icici-prudential-nifty-low-vol-30-etf-fof-direct-growth)
  - [IIFL: SBI Quality 30 ETF](https://www.indiainfoline.com/mutual-funds/sbi-nifty-200-quality-30-etf)
  - [Business Today: SBI Quality 30 index fund](https://www.businesstoday.in/mutual-funds/story/sbi-mf-launches-nifty200-quality-30-index-fund-all-you-need-to-know-476527-2025-05-16)
- Indian F-score / M-score studies:
  - [ISB eprint](https://eprints.exchange.isb.edu/id/eprint/2415/)
  - [Singh & Kaur, IJLMA](https://www.emerald.com/insight/content/doi/10.1108/IJLMA-09-2014-0055/full/html)
  - [Decision 2018](https://ideas.repec.org/a/spr/decisn/v45y2018i3d10.1007_s40622-018-0191-y.html)
- GitHub raw files and PyPI JSON as listed in §2
