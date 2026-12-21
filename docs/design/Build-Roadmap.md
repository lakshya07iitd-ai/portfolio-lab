# Build Roadmap — portfolio-lab v2.0

The hours are **estimates**. The plan assumes about 2 h/day, which is about 14 h/week in a normal week and about 7 in exam weeks.

Each milestone ends with the repo working and a named report or test passing, so stopping at any milestone boundary loses nothing.

---

## Earliest worthwhile stopping point: **S1, after A0 (about 12–18 h)**

A0 answers the personal question for funds:

> Over Jan 2019 – latest, after stamp duty and liquidation tax, how did a Nifty 50 index fund, the LowVol30 ETF, a Quality 30 ETF and 70/30 Nifty/liquid compare in after-tax wealth and drawdown?

That is enough to invest sensibly. Everything after it is research.

---

## First 7 days (about 10–14 h): milestone A0

| Day | Work | Output |
|---|---|---|
| 1 | `uv init`, pyproject, ruff, pytest, CI with one passing test; `PFLAB_HOME`; `SOURCES.md` stub | Green CI |
| 2 | Pick AMFI scheme codes for the 4 controls + 1 liquid fund (direct growth or ETF); write `funds.yaml`; record each launch date | `funds.yaml` |
| 3 | `fetch.py` for AMFI NAV history; `parse.py` → `nav.parquet`; `validate.py` schema check | NAV table |
| 4 | `costs.yaml`, `tax.yaml` (rates dated 2018-04-01 and 2024-07-23; exemption ₹1L → ₹1.25L; cess 4%), checked against official text; `config.py` | Config loads, with `rule_at` tests |
| 5 | `sim/controls.py`: ₹ lump sum on the first common date; stamp 0.005%; 70/30 annual rebalance; liquidation tax | Wealth series |
| 6 | `report/metrics.py` (CAGR, vol, MDD) + `report/comparison.py` → Markdown + PNG | `runs/<id>/comparison.md` |
| 7 | Tax golden tests (3 control cases); `trials.csv`; tag `prereg-rq2-funds` | **A0 done** |

**Demo output.** One chart with four wealth lines (pre- and post-liquidation) and a table of CAGR, volatility, max drawdown and after-tax ₹.

**Datasets:** AMFI NAV only.

---

## Days 8–14 (about 10–14 h): A1, then start A2

| Work | Output |
|---|---|
| `asof.py` + `test_asof_poison.py` (synthetic fixtures) | The PIT reader exists before any real price data |
| `fetch.py` for niftyindices TRI (Nifty 50, Nifty 100, LowVol30, Quality 30); rate limit; terms in SOURCES.md | `index_tri.parquet` |
| Add TRI lines to the A0 report: fund NAV vs index TRI = **tracking difference of each fund** | Shows the cost of each fund wrapper |
| Bhavcopy fetcher: 2018-01-01 → today, ≤1 request every few seconds, resumable, idempotent; `test_fetch_idempotent.py` | Raw files accumulating |

---

## Days 15–30 (about 20–28 h): finish A2, then A3

| Work | Output |
|---|---|
| Bhavcopy parser + schema check + quarantine; `sessions` table; session-count sanity check | `prices.parquet`, `sessions.parquet` |
| Actions: NSE list → `actions.parquet`; `actions_manual.csv` for demergers (basis split with evidence link); `returns.py`; Hypothesis split/bonus invariant; demerger golden | Total-return series |
| Membership: compile Nifty 100 changes 2018–2026 from NSE press releases into `manual/membership.csv`, cross-checked against a few monthly factsheets. Time-box it to **8h**; if it isn't done, use the U2 fallback and record that. | `universe(t)` |
| `signals/lowvol.py`, `portfolio.py` (V and E), `report/replication.py` | **Replication report draft** |

**By day 30:** about 40–55 h spent. A0 and A1 are done, A2 is done, and A3 is in its first iteration.

---

## Milestones

| ID | Name | Hours (best / realistic / difficult) | Datasets | Acceptance | Demo output | Stopping point? |
|---|---|---|---|---|---|---|
| **A0** | Fund comparison | 10 / 14 / 20 | AMFI NAV | 3 tax goldens pass; report reproduces from ledger | 4-line wealth chart + table | **S1: yes (earliest worthwhile)** |
| **A1** | PIT reader + TRI | 3 / 6 / 9 | niftyindices TRI | `test_asof_poison` passes; fund tracking differences shown | TRI vs NAV chart | Yes |
| **A2** | Prices + actions | 8 / 18 / 35 | bhavcopy, NSE actions, manual actions | Split/bonus invariant; demerger golden; schema-drift test; session counts plausible | Total-return chart for 5 hand-checked stocks vs adjusted prices on any public site (spot check) | Yes (S2: a reusable clean Indian EOD dataset) |
| **A3** | Universe + low-vol + replication (RQ1) | 7 / 16 / 35 | membership.csv | **TE ≤ 3%/yr and \|TD\| ≤ 1.5%/yr vs LowVol30 TRI, 2019–latest** (declared targets) for V or E; worst-10-days list explained | Replicated vs official TRI chart | **S3: yes**. "Free data can (or cannot) rebuild LowVol30" is a result either way. |
| **A4** | DIY simulation | 6 / 10 / 16 | costs.yaml, tax.yaml | Ledger identity (Hypothesis) within ₹1; 5 FIFO tax goldens incl. 23 Jul 2024; no negative lots | Cost and tax drag waterfall | Yes |
| **A5** | Comparison + decision (RQ2) | 3 / 6 / 10 | — | Report shows the falsification checks (§8), placebo percentile, bootstrap CI, trial count | `comparison.md`; dated entry in `decision-log.md` | **S4: Version A complete** |
| **Version A total** | | **37 / 70 / 125** | | | | |
| **B1** | XBRL facts | 10 / 25 / 50 | NSE/BSE XBRL for non-financials ever in U1 | Scale/unit test; restatement golden; 3 companies hand-checked against annual reports | Fact table for 1 company over 6 years | Yes |
| **B2** | Analyser + counterfactual (RQ3) | 8 / 15 / 25 | facts, shareholding | `flags.yaml` committed and tagged **before** the first run; golden flags; excluded names listed with evidence | Counterfactual report: index vs index-minus-flags | **S5: the core research contribution** |
| **B3** | Announcements + labels + classifier | 12 / 25 / 45 | announcements | 300 labels; time-split macro-F1 for keyword, FinBERT, (LLM) | Confusion matrix; holdings-watch section | Yes |
| **B4** | Event study + positioning + forward paper | 18 / 35 / 65 | returns, events, FPI/OI/VIX, broker API | Event-study cells with n ≥ 30 or "insufficient"; placebo dates; first forward quarter recorded before the next session | `events.md`; positioning panel; `paper/` ledger | **S6: Version B complete** (paper keeps running quarterly) |
| **Version B total (additional)** | | **48 / 100 / 185** | | | | |

## Critical path

```
A0 ──► (decision possible)
A1 ──► A2 prices+actions ──► A3 membership+replication ──► A4 sim ──► A5 compare
                                       │
                                       └──► B1 XBRL ──► B2 counterfactual
A2 ──► B3 announcements ──► B4 event study
A5 (DIY survives?) ──► B4 forward paper
```

The largest uncertainty is **A2 actions + A3 membership**. Both are time-boxed:
- **Membership:** 8h, then switch to the U2 fallback.
- **Actions:** fix names in order of their contribution to tracking error, rather than cleaning every name.

## Calendar

| h/week | Version A (realistic 70h) | Version B (additional 100h realistic) |
|---|---|---|
| 7 | about 10 weeks | about 14 weeks |
| 10 | about 7 weeks | about 10 weeks |
| 14 | about 5 weeks | about 7 weeks |

## Rules while building

1. Don't start B until A3 passes, or until the fallback is recorded and accepted in DECISIONS.md.
2. No new provider, dependency or package without a DECISIONS.md entry (Architecture-Freeze.md).
3. If a milestone runs past twice its realistic hours, stop and write down why before continuing. That is the next review's input.
4. The next external review happens **after A3 or A5**, using code, the replication report and the trial log.
