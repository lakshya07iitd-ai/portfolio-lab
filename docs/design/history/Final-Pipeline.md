# Lakshya's India Portfolio Research Lab: Final Pipeline

**Baseline version 1.0 · 20 December 2026 · India / INR · private research and paper trading**

This document is the **anchor**. It brings the project back to its original vision and keeps every correction that survived four review rounds (original design → Opus → Astra → Opus → Astra):

- **Original vision:** a portfolio lab with a **finance analyser**, **live sentiment** and **risk-based portfolio construction**. For every allocation it answers four questions: *What was knowable? What changed? How much risk and cost did the change buy? Would a simpler portfolio have done as well?*
- **Change control:** future AI reviews should propose **diffs against a named stage of this document, with evidence**, not fresh redesigns. That stops the drift that happens when each review re-derives the project from scratch.

---

## 0 · Non-negotiables carried forward from the reviews

| # | Rule | Origin |
|---|---|---|
| 1 | India and INR are the base case; the objective is **post-tax, net-liquidation INR wealth** | Opus round 2, after you confirmed INR |
| 2 | **Stock selection is separated from cash scaling.** No beta-band minimum-variance optimizer in the base case; it tilts toward high-beta stocks | Opus sim, confirmed by Astra |
| 3 | Every candidate must beat **investable fund controls** (Nifty 50, Nifty100 Low Vol 30, Nifty200 Quality 30 index funds, 70/30 Nifty/liquid) after costs and tax | Opus/Astra |
| 4 | **Point-in-time everything:** a datum is usable only after max(publication, receipt, validation). There are two clocks: forward audit and historical reconstruction | Original design |
| 5 | **Analyser and sentiment are overlays tested in shadow ledgers.** They never alter the core book until promoted through the gate in Stage 12 | All rounds |
| 6 | **LLMs never produce a decision number.** Numbers come from XBRL or structured data; LLM text output must cite verifiable spans | Original design |
| 7 | **Demat FIFO** for tax lots; incremental tax against your real income; costs per trade | Astra round 3 |
| 8 | Forward paper trading judges **implementation fidelity**, not return superiority | Opus/Astra |
| 9 | "Buy the index fund" is a valid, successful outcome | All rounds |
| 10 | Use only sources whose terms permit the use. **No scraping of sites that prohibit it** (NSE website, Moneycontrol boards, Telegram) | Original + this round's checks |

---

## 1 · System architecture

```
                         ┌─────────────────────────────────────────────┐
                         │ L0 GOVERNANCE: protocol · trial log ·       │
                         │ rights register · change control            │
                         └─────────────────────────────────────────────┘
 ┌──────────────── L1 SOURCES (free-first; full catalogue in Section 3) ───────────────┐
 │ Prices & actions │ Filings/XBRL/transcripts │ Funds & cash │ Macro │ Flows &        │
 │                  │                          │              │       │ positioning    │
 │ News & disclosures │ Public chatter & attention │ Factor library                    │
 └──────────────────────────────────────────────────────────────────────────────────────┘
                                   │
                    L2 INGEST → RAW (immutable) → VALIDATE → POINT-IN-TIME STORE
                                   │            (Parquet + DuckDB, manifests)
                                   ▼
                    L3 REFERENCE: security master · PIT universe · corporate actions · NSE calendar
                                   │
        ┌──────────────────────────┼──────────────────────────────┐
        ▼                          ▼                              ▼
  L4 ANALYSER                L5 SENTIMENT ENGINE             L6 RISK ENGINE
  XBRL ratios, company       (a) institutional positioning   betas, vol, covariance,
  card, quality score,       (b) news & disclosure tone      stress, liquidity,
  governance red flags,      (c) public chatter & attention  concentration
  transcript/filing diffs    → stock & market panels, alerts
        │                          │                              │
        └──────────────┬───────────┴──────────────────────────────┘
                       ▼
        L7 PORTFOLIO CONSTRUCTION
        Core sleeve Y (low-vol, sector seats) ─► overlays as separate shadow books:
        +quality │ +governance block │ +sentiment de-risk │ +flow regime cash
                       │
        L8 CONTROLS: index funds · 70/30 · persistent-rank placebos
                       │
        L9 EXECUTION SIMULATOR (stocks: frozen orders, limits, bands; funds: real NAV cut-offs)
                       │
        L10 LEDGER & TAX (demat FIFO, incremental tax, liquidation wealth)
                       │
        L11 EVALUATION: report card · falsification set · sentiment event study
                       │
        L12 PROMOTION GATE & DECISION RULE ─► L13 DASHBOARD & "trace one decision"
                       │
        L14 OPERATIONS: schedule · monitoring · degrade rules · purge
```

---

## 2 · L0 Governance

1. **Protocol file, frozen and timestamped** (pushed git commit or OSF). It fixes:
   - universe rule, signals, sector seats, rebalance dates and thresholds;
   - cost and tax models, controls and placebo seeds;
   - falsification tests and the decision rule;
   - the evaluation start and end dates.
2. **Trial log.** Every configuration run, including failures. Results from already-inspected periods are labelled *development*.
3. **Rights register.** One row per source, recording: allowed to download, store, process with a local model, send to a hosted model, display privately, publish, and the deletion duties. A source with no row doesn't run.
4. **Personal inputs (Astra M1).** Amount of new money, horizon, existing holdings and their lots, other income, tax regime, carried-forward losses, broker. **Existing holdings are never sold to fund the experiment.** If an overlapping name is already held in the same demat, either reconcile FIFO first or use a separate demat for the experiment.
5. **Change control.** A change names the stage, the evidence and the version bump. Changing a rule after seeing evaluation data restarts the clock for that rule.

---

## 3 · L1 Free data catalogue (checked 20 Dec 2026)

Legend: **Free** = no fee · **Acct** = free with a brokerage or institutional account · **Apply** = free after approval · **Paid** · ⚠ = terms or stability risk · (verify) = I could not confirm the detail.

### 3.1 Prices, corporate actions, universe

| Source | What you get | Access | Notes |
|---|---|---|---|
| **CMIE Prowess (IIT Delhi library)** | Daily prices incl. delisted, corporate actions, financials, industry, ownership | Acct (campus) | Best historical source. **Rights for personal investment analysis are unverified**; get it in writing (Astra Q1). |
| **NSE Data Sharing Policy for Research** | Exchange datasets for non-commercial academic research under a SEBI circular of 20 Dec 2024; request form to nseri@nse.co.in; also an NSE Data Room | Apply | **The legitimate route to bhavcopy-grade history.** Read the data-list PDF; your project must stay non-commercial. |
| NSE daily bhavcopy (UDiFF), security-wise delivery, bulk/block deals | Daily OHLCV, delivery %, deals | Free ⚠ | Files are public, but NSE terms prohibit *systematic automated website collection*. Use only through the research route or manual downloads. Wrappers such as `nselib`, `jugaad-data` and `pybhav` exist but carry that risk and break often. |
| BSE bhavcopy, announcements, SAST, encumbrance (pledge) pages | Same for BSE | Free ⚠ | Same caution. Useful as a second source for reconciliation. |
| **Angel One SmartAPI** | Historical candles (equity, index; F&O limited, no expired contracts) | Acct, free | Free for account holders; rate limits apply. Coverage claims conflict across Angel's own pages; test it. |
| **Fyers API v3** | Free plan: about 5 years rolling daily, 1 year intraday | Acct, free | Prime plan extends history. |
| **Upstox API v3** | Historical candle data "available on all plans" | Acct | Confirm depth and plan price. |
| Zerodha Kite Connect | Historical + live | Paid (₹500/mo) | The free "Personal" API has **no** market data. |
| yfinance (`.NS`, `.BO`) | Adjusted prices | Free ⚠ | Unofficial; not point-in-time; spot checks only. |
| **niftyindices.com** | Index levels, **TRI**, factsheets, methodology, constituents | Free | Backfilled before launch dates (Low Vol 30: Jul 2016; Quality 30: Apr 2018; Alpha Low-Vol 30: Jul 2017). |
| NSE index reconstitution circulars | Historical constituents | Free | Point-in-time universe option (Nifty 100/200). |

### 3.2 Fundamentals, filings, transcripts

| Source | What you get | Access | Notes |
|---|---|---|---|
| **NSE/BSE XBRL financial results** | Machine-readable quarterly and annual results; NSE "Integrated Filing" iXBRL pages | Free | BSE has mandated XBRL results since 2017. This is your authoritative numbers layer, the EDGAR equivalent. |
| **Exchange announcements (Regulation 30, SEBI LODR)** | Results, board meetings, auditor changes, rating actions, M&A, litigation, investor presentations | Free | **NSE publishes official RSS feeds**: Announcements, Financial Results, Insider Trading, Board Meetings, Corporate Actions. BSE has an XML announcements feed (URL unverified). |
| **Earnings-call transcripts** | Full transcripts, mandatory under LODR Regulation 46: on the company site and with the exchanges within 5 working days; audio within 24h | Free | **The largest free text asset in India.** Filed as Regulation 30 announcements. A transcript is time-stamped by its filing, not by the call. |
| Annual reports, shareholding patterns (quarterly: promoter, FPI, DII, public, **pledge**) | Ownership and governance | Free | From exchange filings. |
| Insider trading (SEBI PIT) and SAST disclosures | Promoter and insider buys and sells | Free | NSE RSS (insider trading). |
| Credit rating agency press releases (CRISIL, ICRA, CARE, India Ratings) | Upgrades, downgrades, watches | Free | Public on agency sites. |
| SEBI orders, RBI and PIB press releases | Regulatory events | Free | RSS available on several. |
| Screener.in / Trendlyne / Tickertape | Convenient 10-year financials | Free tier ⚠ | Check terms; use for manual cross-checks, not the pipeline. |
| Prowess | Standardised financials with dates | Acct | Check whether the "announcement date" fields are original. |

### 3.3 Funds, cash, factors, macro

| Source | What you get | Access |
|---|---|---|
| **AMFI** | Daily NAV history of every scheme; **monthly scheme-wise portfolio disclosures**; monthly industry flows | Free |
| AMC sites | Monthly portfolios (Excel), factsheets, TER, exit loads | Free |
| mfapi.in (community API over AMFI NAVs) | JSON NAV history | Free (verify) |
| **RBI**: Handbook / DBIE T-bill yields, policy rates, FX reference; **FBIL** T-bill benchmarks | Cash leg, rates | Free |
| **IIM Ahmedabad Indian Fama-French-Momentum library** | Market, SMB, HML, WML factors, built from Prowess; legacy series Oct 1993–Dec 2019, current series ongoing | Free |
| **MoSPI eSankhyiki** | 2,300+ macro datasets via portal, API and an official **MCP server** (mcp.mospi.gov.in) | Free |
| data.gov.in | Government open data API | Free (key) |
| FRED | Crude, US yields, dollar index, global context | Free |

### 3.4 Institutional sentiment: positioning and flows (all free, official)

| Signal | Source | Frequency |
|---|---|---|
| FII/FPI & DII **cash-market net flows** | NSE FII/DII report; **NSDL FPI daily trends**; NSDL daily DII reporting (introduced 2026) | Daily, T+0/T+1 |
| **Participant-wise open interest** (Client / DII / FII / Pro; long vs short in index futures and options) | NSE F&O reports, published after close (~7 pm IST) | Daily |
| FII derivatives statistics | NSE | Daily |
| **India VIX** | NSE / niftyindices | Daily / intraday |
| Put-call ratio, OI build-up by strike | F&O bhavcopy / option chain | Daily |
| **Delivery %** per stock | Security-wise delivery file | Daily |
| Bulk and block deals | NSE/BSE | Daily |
| Short-selling and SLB data | NSE disclosures (verify the cadence) | Daily/weekly |
| **Mutual fund holdings change per stock** | AMFI/AMC monthly portfolios | Monthly |
| Promoter / FPI / DII ownership changes; **pledges** | Shareholding patterns | Quarterly |
| Insider buys and sells | PIT disclosures | Event |
| IPO subscription by category (QIB / NII / retail) | NSE/BSE issue pages | Event |
| SIP flows, new demat accounts | AMFI monthly; CDSL/NSDL statistics | Monthly |

### 3.5 Public sentiment: news, chatter, attention

| Source | Access / cost | Verdict |
|---|---|---|
| **Publisher RSS**: Mint (`livemint.com/rss/markets` etc.), ET Markets, Business Standard, Hindu BusinessLine, Moneycontrol | Free | **Primary news channel.** Store headline, summary, link and timestamps; don't fetch paywalled bodies. |
| **Google News RSS search per company** | Free ⚠ (terms) | Good discovery of multi-publisher coverage; dedupe heavily. |
| **GDELT 2.0 (DOC API, GKG)** | Free, **15-minute updates**, 65 languages machine-translated, tone −100…+100 | **Second news channel**, especially for Hindi and regional coverage and market-wide tone. Filter by organisation and theme. |
| **Wikipedia pageviews API** | Free, daily per article, from Jul 2015 | Clean **attention** proxy for large caps. |
| Google Trends | Official API in alpha (apply); manual CSV otherwise | Attention; apply for alpha access. |
| **ValuePickr** (Discourse forum, Indian investors) | Public `.json` endpoints | **Best Indian retail long-form channel.** Low volume, high signal. Rate-limit politely and check terms. |
| TradingQnA (Zerodha community, Discourse) | Public JSON (verify) | Retail trader chatter. |
| **YouTube Data API v3** | Free, 10,000 units/day; comments cost 1 unit per call, search 100 | Indian finance YouTube comments (Hindi/Hinglish). Track a fixed list of channels; avoid `search.list`. |
| **Reddit** (r/IndianStockMarket, r/IndiaInvestments, r/IndianStreetBets) | Free non-commercial tier, 100 QPM, **approval required since Nov 2025**; reports say new public requests close around **31 Oct 2026** (unconfirmed) | Apply **now**; if denied, drop. History from academic dumps only where their licence allows. |
| **Bluesky** | Free: `searchPosts` without auth; Jetstream live stream | Low Indian finance volume today; cheap to monitor and future-proof. |
| X (Twitter) | $0.005 per post read, pay-per-use; promo credits up to $70 (verify) | Optional tiny pilot on 5 symbols only. Never the main channel. |
| Telegram tip channels | Terms prohibit scraping | **Excluded.** Manual reading only. |
| Moneycontrol message boards | Terms ⚠ | Excluded. |

**Key insight:** for Indian markets the most reliable *free, timestamped, high-volume* sentiment is **institutional and market-implied**: FII/DII flows, participant OI, delivery %, VIX, MF holdings changes. Social chatter is the noisiest and most legally constrained channel. The sentiment engine is weighted accordingly.

### 3.6 Models (free / local)

| Task | Model |
|---|---|
| English financial polarity | FinBERT (check the weight licence), Loughran–McDonald lexicon |
| Hindi / Hinglish | Zero-shot via a **local open-weight Indic LLM** (Sarvam-M 24B, Sarvam-30B, Apache-2.0 per reports) or Qwen-class models via Ollama. MuRIL/IndicBERT need fine-tuning, and IndicBERT saw no romanized Hindi. |
| Rubric grading and transcript diffs | Local LLM first; a capped hosted model only where the rights register allows sending the text |
| Embeddings, clustering, deduplication | Multilingual sentence embeddings (local) |

---

## 4 · L2 Ingestion and storage

- **Zones:** `raw/` (immutable, as received, with a hash) → `staging/` (parsed) → `validated/` (passed tests) → `pit/` (point-in-time tables with `valid_from` / `known_at`).
- **Store:** date-partitioned Parquet plus DuckDB. A run manifest records the source versions, hashes, code version and config version. Publishing is atomic: one writer, one snapshot.
- **Per-record time fields:** `event_time`, `published_time`, `received_time`, `validated_time`, `eligible_time` = max of the last three. Historical backfills carry `reconstructed=true` and a lag rule.
- **Schedule, IST, trading days:**

| Time | Job |
|---|---|
| Every 15 min, 09:00–23:00 | News RSS, GDELT, exchange RSS (announcements, results, insider), Bluesky / ValuePickr / Reddit if approved |
| 16:30–19:30 | Bhavcopy / broker EOD prices, delivery, bulk and block deals, FII/DII cash, participant OI, VIX |
| 20:00 | Validation suite |
| **20:30** | **Daily freeze** (features and alerts) |
| Next morning | NSDL FPI confirmation (T+1); reconcile |
| Monthly | AMFI portfolios and flows, demat statistics |
| Quarterly | Shareholding patterns, results season, quarterly rebalance |

- Missed jobs are shown as gaps and never back-filled as if they had happened on time. A sleeping laptop shows up as stale data, never as zeros.

---

## 5 · L3 Reference data

1. **Security master:** issuer ID ↔ ISIN ↔ NSE/BSE symbols (with history) ↔ series (EQ / BE / T2T) ↔ dated sector classification.
2. **Point-in-time universe:** at each quarter-end, NSE main-board EQ series; not suspended; not in a restrictive ASM/GSM stage; 252 valid sessions. Take the top **100** by 60-session median traded value, ties broken by ISIN. Keep the full ranking.
3. **Corporate actions:** splits, bonuses, rights (ex-rights adjustment plus a subscribe/renounce policy), dividends (receivable on ex-date, cash on pay date), demergers (basis split), mergers (swap), delistings (final proceeds, else quarantine). Each is applied exactly once.
4. **Calendar:** NSE trading days from NSE holiday circulars, including special sessions (Muhurat). `exchange_calendars` has XBOM but no XNSE; verify whichever library you use. Settlement is T+1 for all securities from 27 Jan 2023, phased in from 25 Feb 2022.
5. **Tradability flags per day:** price band (2/5/10/20% static, or dynamic for F&O stocks), surveillance stage, trade-for-trade, suspension.

**Audit gate (Astra Branch A):**
- written rights;
- the full roster reconciled, including exits;
- 36 months plus 253 prior sessions with 100 eligible names at every formation;
- ten pre-chosen event issuers at 10/10.

**Failing the gate means Branch B** (forward-only; no DIY promotion).

---

## 6 · L4 Finance analyser

**Purpose:** a verified, point-in-time picture of each company. Its outputs are a **company card** and **quality and governance inputs** for overlays.

1. **Numbers layer.** Parse NSE/BSE XBRL results. Store fact, period, standalone/consolidated, units, scale (₹ crore/lakh), filing ID and filing time. Keep **original-as-filed and latest-known** views. A restated figure is a new version, never an overwrite.
2. **Ratio engine (deterministic).** Revenue, EBITDA, operating profit, PAT, margins, CFO, capex, FCF, net debt, interest cover, ROE/ROCE, working-capital days, and growth (CAGR only with positive endpoints). Use TTM from four compatible quarters. Consolidated is preferred; standalone is marked.
3. **Comparability guards.** Ind AS transition (phases from April 2016 and April 2017); quarterly consolidated results only from April 2019 (LODR 33(3)(b)); fiscal-year changes; mergers and demergers. Flag them; never compute growth across a break unadjusted.
4. **Quality score (overlay input).** Start with **one** published measure, profitability (operating profit / assets, or ROE as Nifty Quality uses). Optionally build a composite of five percentiles from the original design *later*, frozen before testing. Rank within sector when there are ≥ 8 peers.
5. **Governance red flags (deterministic events):**
   - auditor resignation or qualified opinion;
   - delayed results;
   - **promoter pledge increase**;
   - rating downgrade or watch-negative;
   - SEBI order;
   - entry into GSM/ASM;
   - large promoter selling (PIT/SAST);
   - a related-party-heavy business.

   Each has `eligible_time` and a resolution rule written in advance (for example, a pledge flag clears when the pledge % falls below its prior level for one quarter).
6. **Text layer.** Earnings-call transcripts and investor presentations: diff against the same quarter last year and the previous quarter. Extract guidance changes, capex plans, demand commentary, margin outlook and evasive answers. Separate management remarks from analyst questions. **Verification contract:** every claim carries a quoted span plus filing ID. Numbers are checked against XBRL or rejected. Text never moves money in the core book.
7. **Company card (dashboard):** five-year financials, ratios, quality percentile, active flags, latest transcript diff, ownership trend (promoter/FPI/DII/MF), sentiment panel, risk metrics.

---

## 7 · L5 Sentiment engine

Three channels, scored separately and **never merged into a single number without a reason**.

### 7a · Institutional positioning (market and stock level)

| Feature | Construction |
|---|---|
| FPI flow pressure | 5- and 20-day sums of FPI cash net flow, scaled by market cap; z-score against trailing 250 days |
| DII absorption | DII net flow / FPI net flow on sell-off days |
| Index-futures FII long ratio | FII long / (long + short) index-futures contracts from participant OI; level and 5-day change |
| Client (retail) options skew | Client long calls vs long puts, from participant OI |
| VIX regime | India VIX level and 20-day change |
| PCR | Put-call OI ratio for Nifty; extremes flagged |
| Stock: delivery surge | Delivery % and delivery value vs 60-day median |
| Stock: smart-money ownership change | Monthly MF holding change; quarterly FPI/DII change |
| Stock: deals | Bulk and block deal net buying by institutions |
| Stock: insider / promoter | Net PIT buying; pledge changes |

Output: a **market regime panel** (risk-on / neutral / risk-off, from preregistered thresholds) and a **stock positioning panel**.

### 7b · News and disclosure tone

1. **Collect:** exchange RSS plus publisher RSS plus Google News per company, and GDELT.
2. **Resolve the entity:**
   - time-valid symbol map, company names, brand aliases and Hindi names;
   - reject ambiguous tokens (ITC, IDEA, TATA group vs a specific Tata company, BEL, ...) unless the context confirms them;
   - map group-level news to each listed entity explicitly.
3. **Deduplicate:** cluster syndicated or wire copies by URL, normalised text and embedding similarity. One event = one vote.
4. **Classify the event type:** results, guidance, order win, regulatory action, management change, M&A, rating, litigation, macro/policy, rumour/opinion. **Exchange filings outrank media reports of the same event.**
5. **Grade** on the original five-point rubric (1 severe adverse … 5 material favourable), with abstention allowed. Language ID routes the text: English goes to FinBERT plus the rubric LLM; Hindi/Hinglish goes to the local Indic LLM with the rubric. Store probabilities and the reason.
6. **Aggregate** (original formula): z = (grade − 3)/2, 24-hour half-life, per-event cap, 3 neutral pseudo-events; keep effective count and the worst credible item.

### 7c · Public chatter and attention

- **Attention** (no text scoring needed): Wikipedia pageviews, Google Trends (if approved), YouTube comment counts per tracked channel, ValuePickr thread activity, and the count of Reddit/Bluesky mentions.
- **Chatter tone:** score only where the volume per issuer-day supports it. Otherwise report *attention only*. Retail hype is measured as **attention spike × price run-up × delivery % drop**, a speculative-froth flag.
- Manipulation defence: cap influence per account and event, detect bursts of new accounts, never act on a single source, and keep microcaps out of the universe.

### 7d · Alerts (review, not trades)

Opens a review if:
- the news score is ≤ −2 robust SDs (median/MAD, 60-session baseline, ≥ 30 baseline days, effective count ≥ 3);
- a governance red flag fires;
- an attention spike coincides with negative positioning (falling delivery, institutional selling).

Alerts are **clustered for 5 sessions** and logged with `eligible_time`.

### 7e · Labelling (to make sentiment credible)

- Start with 100 items to refine the rubric, then **300+ hand-labelled items** (English and Hinglish), split by time, with the latest 100 held out.
- Blind relabelling of 20% after a delay measures your own consistency.
- Report weighted kappa, macro-F1, 1-vs-5 inversions and abstention rate.
- No automated five-point decisions where extremes are too rare.

---

## 8 · L6 Risk engine

- **Returns:** daily total returns (adjusted) for ranking and risk; raw prices for execution.
- **Market factor:** **Nifty 50 TRI**, passed in explicitly (not a cross-sectional mean).
- **Beta:** 252-day OLS, shrunk toward 1 (Vasicek), with 63-day as a sensitivity. **Volatility:** 252-day daily.
- **Covariance:** Ledoit–Wolf with a **single-index target built on Nifty** as the main estimate, and the identity target as a diagnostic.
- **Stress book:**
  - historical replays: 2008, 2013 taper tantrum, Nov 2016 demonetisation, Mar 2020, 2022 rate shock;
  - hypotheticals: Nifty gap −8%, sector −15%, largest name −40%, correlations → 0.8, INR −5%, a +100 bp repo shock on rate-sensitive sectors;
  - a liquidity stress: participation > 1% of 20-day median value.
- **Diagnostics:**
  - marginal risk contributions summing to 1;
  - sector and cluster concentration (correlation-distance clustering, the original idea ranked 6th);
  - rolling realised beta with a bootstrap interval.

---

## 9 · L7 Portfolio construction

### 9.1 Core candidate **Y**: fully invested low-volatility sleeve (Astra A1–A2)

1. At each quarter-end freeze: take the universe of 100, rank by 252-day volatility, and select **25 names**.
2. **Sector seats** are allocated in proportion to universe sector counts, by largest remainder, so there is no hidden sector bet. Within each sector, take the lowest-vol names.
3. **Equal weight, 4% each.** Rebalance quarterly with a **no-trade band**: skip a trade below 1% of NAV.
4. Sells follow **demat FIFO**. No discretionary lot picking.

### 9.2 Overlays: each is a separate shadow book `Y + overlay`, added one at a time

| Overlay | Rule (frozen before testing) | What it tests |
|---|---|---|
| **Q · Quality tilt** | Within each sector's seats, require a profitability percentile ≥ 30, otherwise take the next lowest-vol name | Does the analyser add value beyond low vol? |
| **G · Governance block** | No *new* purchase or *increase* in a name with an active red flag until it resolves; the seat goes to the next eligible name | Do India-specific governance signals avoid blow-ups? |
| **S · Sentiment de-risk** | On a confirmed review alert, cut that holding by 25% at the next open, hold the proceeds in liquid cash, and restore at the 6th session or the next rebalance. Total cuts ≤ 5% of NAV. | The original Section 7 event experiment, India version |
| **F · Flow-regime cash** | When the market regime panel is risk-off (preregistered: FPI 20-day z ≤ −2 **and** VIX in its top decile), scale the equity of Y to 80% and park the rest in a liquid fund; restore when either clears | Do institutional positioning signals help with cash timing? |
| **C · Beta-target cash (separate mandate)** | Equity fraction = min(1, 0.70 / predicted β of Y) | Low-risk mandate; compare with 70/30 |

**Stacking report:** each overlay alone vs Y, then the full stack, then the full stack minus each overlay, to expose order effects.

### 9.3 Optional optimizer (challenger only, last)

Allowed only after Y is understood. The objective must express the bet, for example minimum variance with equity fixed at 100% plus sector seats. Compute feasibility before solving, and log infeasibility instead of producing output.

---

## 10 · L8 Controls and placebos

1. **Nifty 50 index fund**, direct growth (the default, "X").
2. **Nifty100 Low Volatility 30 index fund** (the decisive control for Y).
3. **Nifty200 Quality 30 index fund** (the decisive control for overlay Q). The UTI fund only started in Sept 2024, so the common history is short (Astra).
4. **70/30 Nifty 50 fund / liquid fund**, rebalanced quarterly.
5. **Placebos:** 199 frozen seeds, each giving stable random priorities per issuer ID. At each formation, fill the **same sector seats** with the highest-priority eligible names. They use identical trade, cost and FIFO rules, which avoids the churn from fresh redraws.
6. **Index context (not investable):** Nifty 50 TRI and the factor indices' TRI, with their backfilled history split at launch dates.

---

## 11 · L9 Execution simulator

**Stocks (Astra conventions):**
- Sell quantities are frozen at the decision and executed at the next session.
- Buys are frozen once proceeds settle (T+1), using then-known closes and unchanged rankings.
- Limits are ±2% of the last known close. Whole shares only, sized at the limit including fees. Each trade ≤ 1% of 20-day median traded value.
- Fill only strictly inside the limit, with valid trading and no adverse band lock. Otherwise keep cash or shares until the next review. **No replacement after seeing the open.**

**Costs, versioned by date:**
- brokerage;
- STT 0.1% on buy and sell for delivery trades;
- stamp duty 0.015% on buys;
- exchange transaction and SEBI fees;
- GST 18% on brokerage, exchange and SEBI fees;
- DP charge (~₹15.34 per scrip per sell day at Zerodha);
- a modelled spread/impact of 10 bp per side, stressed at 2×.

**Funds:** buy directly with the AMC (non-demat, direct growth). Use the applicable NAV per the SEBI cut-off rules once the funds arrive (liquid funds have different cut-offs). Apply stamp duty of 0.005% on purchases, STT of 0.001% on equity-fund redemptions, exit loads and the real redemption lag. Use actual liquid-fund NAVs, never a fixed yield.

---

## 12 · L10 Ledger and tax

- One ledger per book, with lot-level records: date, quantity, cost, action-adjusted basis, **demat FIFO** consumption (including your existing inventory in the same demat).
- **Tax engine, every rate dated:**
  - listed equity and equity funds: STCG 20% (≤ 12 months) and LTCG 12.5% above ₹1.25 lakh aggregate, for transfers from 23 Jul 2024;
  - surcharge and 4% cess;
  - basic-exemption shortfall where allowed;
  - the **§87A / new-Act §156(3) rebate does not cover special-rate gains**, so "a student pays zero" is wrong (Astra);
  - grandfathering for pre-Feb-2018 assets;
  - dividends at slab rate (direct holdings only; not inside growth funds);
  - specified debt-fund units bought on or after 1 Apr 2023 taxed at slab (§50AA / new-Act successor).
- **Incremental tax:** compute each year's liability *with vs without* the book, against your real other income, regime and loss carry-forwards. Reserve the tax from portfolio cash.
- **Headline metric:** net liquidation wealth at the common endpoint, after exit costs and all tax. Drawdown is computed on month-end hypothetical net liquidation wealth.
- Daily wealth identity: Δwealth = price P&L + dividends + interest − costs − tax. Tolerance ₹1.

---

## 13 · L11 Evaluation

### 13.1 Report card (every book, every quarter)

- **Return and risk:** net-liquidation wealth, CAGR; volatility, max drawdown from initial NAV, time underwater, worst month; realised beta to Nifty (with interval).
- **Trading:** turnover, costs, tax paid, cash drag.
- **Composition:** sector weights, overlap with the Low Vol 30 index.
- **Data quality:** coverage gaps, missed decisions.
- **Attribution:** IIMA factors, descriptive only.

### 13.2 Falsification set for Y (Astra round 3)

1. **Fund hurdle:** net wealth ≤ 101% of the richest control, or a drawdown worse than the selected control's → kill.
2. **Selection:** not above the median placebo → kill.
3. **Cost:** at 2× spread/impact, no longer above the richest control → kill.
4. **Delay:** with orders one more session late, no longer above → kill.
5. **Size:** > 10% unintended cash or any issuer > 6% after execution → kill.

### 13.3 Overlay tests

- **Q, G:** paired difference vs Y on wealth and drawdown; G also counts blow-ups avoided (drop > 30% within 6 months) against good names blocked.
- **S:** the preregistered event study (original Section 7).
  - Unit: issuer-day at the freeze.
  - Outcome: did the stock trail Nifty by ≥ 5 pp from the **next open** over 5 sessions?
  - Baselines: price/volume only, and attention only.
  - Delays of +1 and +2 sessions; precision/recall at ≤ 2 alerts/week; the open-gap vs post-open split.
  - **Economic ledger:** the 25% cut vs an exposure-matched cash cut with the same timing.
- **F:** compare with the same cash fraction at random dates at the same frequency (a timing placebo), and with C.
- **Power honesty:** these are descriptive over any student horizon. Never claim significance from short windows; ties go to the simpler book.

---

## 14 · L12 Promotion gate and decision rule

**Ladder:** Research → Shadow (signals logged, no simulated trades) → Paper (simulated trades) → *optional* small real allocation → Promoted.

**Moving up a rung requires:**
- two consecutive quarters of clean fidelity: no missed freezes, ledger within ₹1, half the absolute weight error (cash included) ≤ 5%;
- the falsification set passed on preregistered dates;
- **only Branch A history can approve DIY Y;** Branch B never promotes Y.

**Decision rule (personal money; Astra round 3, adopted):**
1. **Default:** new equity money goes to a **Nifty 50 index fund (direct growth)**. Existing holdings stay put. Missing personal inputs mean defer.
2. **Fund choice:** after 36 common months, among controls with drawdown no worse than X's, rank by after-tax wealth. Results within 1% are tie-broken in the order Nifty 50 → Low Vol 30 → Quality 30 → 70/30.
3. **DIY Y** replaces the chosen fund only if Branch A passes, all five kill tests pass and fidelity is clean. Overlays are promoted onto Y only through their own tests.
4. **Insufficient evidence keeps the fund.** Today, the 36-month common history can't exist until about 2027–28 because the Quality fund launched in Sept 2024. **Until then: hold the default fund, and run the lab on paper.**

---

## 15 · L13 Dashboard (private)

- **Portfolio:** books vs controls, post-tax wealth curves, drawdowns, the risk-contribution waterfall, the stress table.
- **Company card** (L4) and **sentiment panel** (L5: three channels, alerts, attention).
- **Market regime panel:** FPI/DII flows, participant OI, VIX, PCR, breadth.
- **"Trace one decision"** (the project's signature): source record → feature → selection/overlay → frozen order → fill → tax lot → outcome, compared with the fund.
- **Data health:** freshness per source, gaps, quota use, rights status.
- **Public boundary:** keep it private. Publishing stock-specific views or model portfolios can fall under **SEBI Research Analyst regulations**, and redistributing exchange data under exchange licensing.

---

## 16 · L14 Operations

- **Scheduler:** an always-on machine or a scheduled cloud job for ingestion and the freeze. Use a laptop only for analysis.
- **Monitoring:** last-success time per source, schema-drift alarms (NSE and broker formats change), quota counters, model and prompt version drift, solver/feasibility status, ledger residuals.
- **Degrade rules:**
  - a channel outage removes that channel and raises a coverage flag;
  - a missing benchmark, calendar mismatch or ledger break blocks the snapshot;
  - stale data freezes discretionary trades;
  - an old report never shows a fresh timestamp.
- **Purge:** propagate deletions for social data (Reddit, Bluesky, YouTube) through text, embeddings and aggregates, as their terms require.
- **Fault drills:** duplicate run, interrupted write, a 3-day outage, a broker API format change, a missed corporate action.

---

## 17 · Build order (sequence only)

1. **Governance and personal inputs** (L0); apply for **NSE research data, Prowess rights, Reddit API, Google Trends alpha** in parallel, since approvals take time.
2. **Fund controls and the cash leg** (AMFI NAVs, liquid fund, real execution rules), plus the tax ledger. *This alone delivers the personal default.*
3. **Reference data and prices** (L3), audit gate → Branch A or B.
4. **Core Y plus placebos plus execution plus report card** (L7 core, L8–L11).
5. **Institutional positioning panel** (L5a), the cheapest and most reliable sentiment.
6. **Analyser numbers layer, governance flags, company card** (L4 1–5).
7. **News tone channel with labelling** (L5b), then attention and chatter (L5c).
8. **Transcript diffs** (L4.6).
9. **Overlays Q, G, S, F in shadow**, then paper.
10. **Dashboard and "trace one decision"** (L13), and hardened operations.

---

## 18 · Problems, challenges, and directions for Astra

| Area | Problem | Why it's hard | Direction for Astra |
|---|---|---|---|
| **Data rights** | Prowess personal-use rights, NSE terms on automated collection, publisher RSS reuse, YouTube/Reddit terms | Free ≠ permitted; the project could be built on data it can't legally keep | Draft the rights-register questions per source; review the NSE Data Sharing Policy list (Jul 2025 PDF) for exactly which datasets a student can obtain; propose a fallback when rights fail |
| **Survivorship and history** | Free sources are current-only; delisted names and final proceeds are missing | Without them Branch A fails | Identify a no-cost route to reconcile inactive NSE listings (NSE research request, Prowess, exchange delisting circulars); define the minimum evidence for "roster complete" |
| **Broker API data quality** | Angel/Fyers/Upstox histories differ in adjustments, depth and gaps | Silent differences corrupt returns | Design a three-way reconciliation (broker vs bhavcopy vs Prowess) with tolerances; decide which source is authoritative per field |
| **Corporate actions in India** | Bonus, rights, demergers, schemes of arrangement and frequent symbol changes | The most common source of fake returns | Build a test set of 30 real events from 2015–2026 with expected ledger states |
| **XBRL in India** | Taxonomy changes, Ind AS transition, standalone vs consolidated, ₹ lakh/crore scaling, revised filings | No EDGAR-grade versioning; restatement history is thin | Map NSE/BSE XBRL tags for 20 core metrics; define the "first-filed" reconstruction rule; quantify how often results are revised |
| **Transcript timing** | Transcripts arrive up to 5 working days after the call; the audio comes earlier | Using the transcript at call time is look-ahead | Measure the distribution of call-to-filing lags; decide whether audio plus speech-to-text is worth it, or accept the lag |
| **Entity resolution** | Group names (Tata, Adani, Reliance), short tickers (ITC, BEL, IDEA), Hindi transliterations | Misattributed news creates fake signals | Build a 500-headline gold set; measure precision/recall of the resolver; define group → entity rules |
| **Hindi / Hinglish sentiment** | No public labelled Indian financial Hinglish dataset found; IndicBERT lacks romanized Hindi | Model quality unknown | Compare a local Indic LLM (Sarvam), FinBERT on translated text, and the rubric on 300 labelled items; report kappa against human labels |
| **Sentiment timing** | Prices often move before news; gaps happen at the open | Classic reverse causality | Run the open-gap vs post-open split and delay tests on 2024–26 data before building overlay S |
| **Institutional flow signals** | FPI flows are aggregate, reported T+1, revised; participant OI is market-level | They are easy to over-fit for market timing | Pre-specify the regime thresholds once; test F against random-date cash placebos; check NSDL revisions between T+1 and final |
| **MF holdings as smart money** | Monthly with a lag of up to ~10 days; window-dressing at month-end | Stale and gameable | Measure the disclosure lag per AMC; test whether holding *changes* lead returns after that lag |
| **Low-vol vs quality confound** | Low vol in India tilts to FMCG/IT/pharma and profitable firms | Y may just be a quality fund | Compare Y's holdings overlap and returns with Low Vol 30 and Quality 30; run the 2×2 lookback test only after Branch A |
| **Short common history of fund controls** | The Quality fund started Sept 2024 | The 36-month gate can't pass before ~2027–28 | Find longer-lived funds or ETFs on the same indices (Astra Q3); otherwise accept the deferred decision |
| **Tax modelling** | New Income-tax Act 2025 renumbering, rebate exclusion, surcharge, FIFO across demats | Easy to get wrong; dominates small books | Build 10 worked tax cases (zero-income student, ₹8L salary, a loss year) and verify them against official calculators |
| **Execution realism** | Daily bars hide the opening auction and queue position; band locks | Overstates fills | Compare the modelled fills with a few real small trades if done, or with tick data under the research route |
| **Power and multiple testing** | Four overlays, many thresholds, a short live window | False discoveries | Cap the overlay family at the five listed; ties go to simpler; report every trial |
| **AI review drift** | Each review re-derives the design and goes off course | This happened in rounds 2–4 | Review **only as diffs against stages of this document**, with evidence |
| **Operations** | NSE and broker format changes, rate limits, laptop downtime | Silent breakage | Schema-validation tests per source; a weekly canary run; alert on stale data |

---

## 19 · Sources used for this version

- Free personal APIs from Kite Connect: [Zerodha update](https://zerodha.com/z-connect/updates/free-personal-apis-from-kite-connect), [Kite API charges](https://support.zerodha.com/category/trading-and-markets/kite-api/articles/what-are-the-charges-for-kite-apis)
- [Upstox Historical Candle V3](https://upstox.com/developer/api-documentation/v3/get-historical-candle-data), [Upstox backtesting / plans](https://upstox.com/developer/api-documentation/backtesting)
- [Angel One SmartAPI introduction](https://angelone.in/knowledge-center/smartapi/detailed-introduction-to-smartapi)
- [Fyers API plans and limits](https://fyers.in/api-docs/v3/getting-started/plans-and-limits/), [Fyers fees FAQ](https://support.fyers.in/portal/en/kb/articles/does-fyers-charge-any-subscription-fees-for-trading-api)
- [NSE research data initiatives](https://www.nseindia.com/static/research/initiatives-data-for-research), [NSE data list for research (Jul 2025)](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/Data%20list%20under%20NSE%20Data%20Sharing%20Policy%20for%20Research%20and%20Analysis_20250728.pdf)
- [NSE RSS feeds](https://www.nseindia.com/static/rss-feed), [NSE Financial Results RSS](https://nsearchives.nseindia.com/content/RSS/Financial_Results.xml)
- [BSE XBRL information](https://bseindia.com/static/about/xbrl_info.aspx)
- Earnings-call transcript rule: [Taxguru summary](https://taxguru.in/?p=1067323), [Vinod Kothari guide](https://vinodkothari.com/2021/07/step-by-step-guide-for-disclosure-for-analysts-investors-meet/)
- [NSDL FPI daily data](https://www.fpi.nsdl.co.in/web/Reports/Latest.aspx), [NSDL daily DII reporting](https://www.kotakneo.com/news/stocks/nsdl-daily-dii-investment-reporting/), [SEBI FPI statistics](https://www.sebi.gov.in/statistics/fpi-investment.html)
- Participant-wise OI: [explainer (Algotest)](https://algotest.in/blog/participant-wise-open-interest/), [NSE FII/DII report](https://www.nseindia.com/reports/fii-dii)
- [AMFI scheme-wise disclosure](https://www.amfiindia.com/otherdata/scheme-wise-disclosure), [AMFI portfolio disclosure](https://www.amfiindia.com/online-center/portfolio-disclosure)
- [IIMA Indian Fama-French-Momentum library](https://faculty.iima.ac.in/~iffm/Indian-Fama-French-Momentum/)
- [MoSPI eSankhyiki launch (PIB)](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2029708), [MoSPI MCP server](https://mcp.mospi.gov.in/)
- [RBI T-bill yields table](https://website.rbi.org.in/web/rbi/-/publications/table-189-yield-of-sgl-transactions-in-treasury-bills-for-residual-maturities-11774)
- [GDELT project](https://gdeltproject.org/), [GDELT 15-minute updates](https://blog.gdeltproject.org/?p=1461)
- [Wikimedia pageviews API examples](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/examples/page-metrics.html)
- [Google Trends API alpha](https://developers.google.com/search/apis/trends)
- [Bluesky Jetstream](https://docs.bsky.app/blog/jetstream), [Bluesky searchPosts](https://docs.bsky.app/docs/api/app-bsky-feed-search-posts)
- Reddit API 2026: [CPO Magazine](https://www.cpomagazine.com/digital/reddits-2026-api-changes-what-enterprise-data-and-privacy-teams-need-to-know/), [Data365 overview](https://data365.co/blog/reddit-api-pricing)
- [X API pricing](https://docs.x.com/x-api/getting-started/pricing)
- [YouTube Data API quota costs](https://developers.google.com/youtube/v3/determine_quota_cost)
- [Discourse `.json` endpoints (ValuePickr example)](https://meta.discourse.org/t/obtaining-a-list-of-topics-from-a-category/159337?tl=en)
- [Telegram API terms](https://core.telegram.org/api/terms), [Telegram ToS](https://telegram.org/tos)
- [Mint RSS list](https://rss.feedspot.com/mint_rss_feeds/), [ET RSS list](https://rss.feedspot.com/the_economic_times_rss_feeds/)
- [nselib (PyPI)](https://pypi.org/project/nselib/)
- Sarvam open models: [TechCrunch, Feb 2026](https://techcrunch.com/2026/02/18/indian-ai-lab-sarvams-new-models-are-a-major-bet-on-the-viability-of-open-source-ai/), [Sarvam-M](https://www.sarvam.ai/blogs/sarvam-m)
- Hinglish NLP references: [Code-mix sentiment on Hinglish tweets](https://arxiv.org/abs/2601.05091v1), [IndicBERT romanization caveat](https://arxiv.org/pdf/2402.03137)
- India tax, fee, settlement, band and index facts: as cited in Astra's *India-Portfolio-Decision* fact-check table (incometaxindia.gov.in, AMFI, SEBI, NSE, niftyindices.com)
