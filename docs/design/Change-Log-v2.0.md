# Change Log v2.0

This log covers every material decision in Final-Pipeline v1.0, Repo-Plan v1.0 and Repo-Plan v1.1 (C1–C30), and what v2.0 does with it.

**Effort figures are estimates** of build hours saved (−) or added (+) relative to v1.1 as designed. They are not measurements.

**Evidence codes:**
- **A** = Independent-Audit.md section
- **OSS** = pattern seen in a reviewed repo (Audit §2.2)
- **Lit** = literature (Audit §3.1)
- **Calc** = computed in this project

## Part 1 · v1.1 change items (C1–C30)

| ID | Original location | Original decision | New decision | Action | Evidence | Reason | Effort |
|---|---|---|---|---|---|---|---|
| X01 | v1.1 C1, §4.3 | Bind an immutable FreezeContext; query portfolio state and rules under the same cutoff | `targets(t, cfg)` pure function; sim passes holdings at t; `asof(t)` for data | Simplify | A §1.2 C | Same guarantee without a context object | −15h |
| X02 | C2, §4.4–4.5 | Revision envelopes on every PIT table; two clocks; reconstruction evidence | Immutable raw by download date + `available_at` + latest-per-key `asof` | Replace | OSS qlib (publication date or 45/90-day lag); A §4.2 | Restatements handled by appending, not envelopes | −60h |
| X03 | C3, §4.6 | feature/artifact/label/outcome lineage tables; cache isolation | No derived cache; recompute per run. Labels in one CSV (Version B). | Delete | A §3.4 | Nothing to invalidate when nothing is cached | −40h |
| X04 | C4, §4.7 | Append-only rule registry with scope, knowledge date, supersession | Dated `costs.yaml` / `tax.yaml` with `effective_from`; `rule_at(date)` | Simplify | A §5.4 | The only need is "which rate applied on trade date" | −12h |
| X05 | C5, §4.1 | Rights register (13 fields), default deny, revocation propagation, derivative deletion | `SOURCES.md` (URL, terms, date read, use, rate limit); data never in Git | Replace | A §3.4 | Single private user; the risk is commits, not revocation | −35h |
| X06 | C6, §4.2 | L2 sole writer; batch metadata; parser contracts; quarantine; restart semantics | Keep quarantine + schema check + idempotent fetch; drop batch/cursor protocol | Simplify | A §1.2 E | Batch tool, not daemon | −15h |
| X07 | C7, §4.8 | `migrate.py`, `publish.py`, atomic generations, release pointer | Write-temp-then-rename for tables; tables rebuildable from raw | Delete | A §3.4 | A rebuild replaces migration | −30h |
| X08 | C8, §4.3 | Move Book to `core/book.py` | Strategy-as-function; no Book class | Replace | OSS cvxportfolio (policy/simulator split) | Removes the class whose import problem C8 fixed | −5h |
| X09 | C9, §5 | import-linter forbidden-complement contracts; runtime denial of clock/env/network/files | One boundary test + look-ahead poisoning tests | Replace | A §3.4, §4.3 | Behavioural tests catch look-ahead; import graphs don't | −30h |
| X10 | C10, §4.4/4.9 | Separate issuer/security/listing; venue mappings; surveillance; action legs | ISIN as key; NSE EQ series only; actions with ratio + basis split; surveillance deferred | Simplify | A §4.2 | NSE-only, cash-equity only | −20h |
| X11 | C11, §4.10 | targets/orders/fills/postings/lots/book_state tables; four clocks | One ledger (trades, lots, cash, tax rows) per run | Simplify | OSS beancount booking (reduce lots, fail early) | Quarterly paper sim needs lots and cash, not order lifecycles | −35h |
| X12 | C12, §4.11 | Decimal; `law_map.yaml`; account FIFO; household incremental tax | Integer paise for cash; per-lot FIFO; dated rates; FY exemption; cess. No law_map; household tax deferred. | Simplify | A §5.4 | Section renumbering doesn't change rates | −25h |
| X13 | C13, §4.12 | Versioned issuer events, positioning, confirmations; grade probabilities | Version B: `events.parquet` + 3-class labels; no confirmations; positioning descriptive | Defer + Simplify | A §6.2 | No confirmer exists; no evidence the overlay works | −40h (A) |
| X14 | C14, §4.13 | Y + cash scaling + Q/G/S/F/C, placebos, stacking order | Y (V and E variants) + controls + placebos. Analyser counterfactuals in B. S/F/C removed. | Simplify | A §5.1 | Arbitrary overlay thresholds | −30h |
| X15 | C15, §4.14 | Diagnostics → shadow → paper → approval with five vetoes | Decision rule §7 + falsification §8 (Pipeline v2.0); paper only if DIY survives | Keep (simplified) | — | Separating research from allocation is right | −5h |
| X16 | C16, §2.1 | Data, personal inputs and logs outside Git root | `PFLAB_HOME` | Keep | — | Essential | 0 |
| X17 | C17, §7 | Seal all inputs; RFC 3161 timestamp; private manifest | Git tag + SHA posted to a public gist/OSF + `trials.csv` | Replace | A §3.4 | Equivalent credibility for a student; far cheaper | −15h |
| X18 | C18, §7 | Dashboard reads one authorised release; revocation checks | No dashboard; Markdown reports; Portfolio Performance for real holdings | Defer | OSS portfolio-performance | An existing tool covers it | −30h |
| X19 | C19, §6 | 12 suites P0–P2; 100-issuer synthetic market; 30 private events; 500 labels | 9 test files (A); 10-name synthetic market; 5 tax goldens; 300 labels in B | Simplify | A §3.4 | Same invariants, smaller fixtures | −30h |
| X20 | C20, §8 M0 | M0 = governance (seal, illegal import, unknown source) | A0 = fund comparison skeleton producing a chart | Replace | A Phase 11 pass 3 | First result in days, not weeks | −10h |
| X21 | C21, §8 | M2 evidence-based reference; M3 replay Y + controls + 199 seeds | A2–A5 (Roadmap) with tracking-error acceptance | Keep (reshaped) | — | — | 0 |
| X22 | C22, §3.1 | Scheduler and recovery from M0; launchd/cron; heartbeats | Manual runs in A; cron only for B8 forward paper | Defer | A §1.2 E | No daemon needed for historical research | −20h |
| X23 | C23, §3 | Defer optional adapters and models; locked install | Same, and stronger: 8 runtime deps in A | Keep | A §4.3 | — | 0 |
| X24 | C24, §8 | Observable acceptance tests for M4–M9 | Acceptance per milestone (Roadmap) | Keep | — | — | 0 |
| X25 | C25, §8 | Engineering PASS/FAIL separate from evidence READY/BLOCKED | Report shows "data acceptance" (S10) separately from results | Keep (simplified) | — | — | 0 |
| X26 | C26, §9 | ADR-0001…0005 (PIT store, authority, host, model, inventory) | DECISIONS.md 0001–0005 (storage, PIT, universe, window, scope) | Simplify | — | Decisions that are actually made today | −2h |
| X27 | C27, §2 | CLI verbs for migrate, publish, verify, purge, restore | fetch, build, run, report | Delete | — | Nothing to migrate or purge | −5h |
| X28 | C28, §4.4 | Separate fund_nav (plan/option/load) from cash_rates | `nav` table for funds incl. liquid; T-bill as diagnostic | Keep | A §5.3 | Prevents using a yield as an investable | 0 |
| X29 | C29, §4.15 | Sealed quarterly evaluation record | `comparison.md` with fixed metric list + trial count | Simplify | — | — | −3h |
| X30 | C30, title | Version/date hygiene | Version + freeze date in each doc header | Keep | — | — | 0 |

## Part 2 · v1.0 pipeline and plan decisions (not covered by C-items)

| ID | Original location | Original decision | New decision | Action | Evidence | Reason | Effort |
|---|---|---|---|---|---|---|---|
| X31 | Final-Pipeline v1.0 L0–L14 | 15 layers | 16 A-stages + 8 B-stages in one table, each with a consumer | Merge | A §1.1 | Layers mapped to packages caused package bloat | −20h |
| X32 | Repo-Plan v1.0/v1.1 tree | 14 packages + app | 4 packages + 4 modules (A); 6 packages (B) | Merge | Measured counts | — | −40h |
| X33 | v1.1 sources/ | 39 candidate adapters | 4 providers (A); about 8 (B) | Delete (31 adapters) | OSS OpenAlgo (one product per broker layer) | Unused integrations cost maintenance | −150h |
| X34 | v1.0 universe | Top 100 by 60-session median traded value | U1 Nifty 100 membership; U2 = original rule as fallback (252-session median) | Replace + Keep as fallback | A Phase 11 pass 2 | Enables validation against an official index | +8h |
| X35 | v1.0 Y | 25 names, 4% equal, sector seats (largest remainder) | 30 names; inverse-vol (V) and equal (E); no sector seats; top-60 retention | Replace | NSE methodology [Search] | Match the index so RQ1 is testable | 0 |
| X36 | v1.0 | Beta-band min-variance optimizer (earlier) / C overlay `min(1, 0.70/β)` | No optimizer; no beta-target cash. The 70/30 control covers "lower risk". | Delete | Calc (Round 1 CVXPY: tilt to β 1.06–1.13) | Optimizer flaw; C is a separate mandate | −15h |
| X37 | v1.0 Q overlay | Profitability percentile ≥ 30 | Analyser red-flag counterfactuals (B) | Replace | A §6.1 | Arbitrary threshold vs testable flags | 0 |
| X38 | v1.0 G overlay | Governance block | Pledge / auditor-event flags inside the analyser (B) | Merge | A §6.1 | — | 0 |
| X39 | v1.0 S overlay | 25% cut, 5% NAV cap | Event study only (B); no trading use | Replace | A §6.2 | No evidence for the thresholds | −10h |
| X40 | v1.0 F overlay | 80% equity when FPI z ≤ −2 and VIX top decile | Positioning panel, descriptive (B) | Defer (Version C) | A §5.1 | Arbitrary; market timing | −10h |
| X41 | v1.0 controls | Nifty 50 fund, LowVol30 fund, Quality 30 fund, 70/30 | Same; specific ETFs from 2017/2018; window from Jan 2019 | Keep | [Search] fund dates | — | 0 |
| X42 | v1.0 placebos | 199 persistent-rank placebos | 100 random equal-weight books from the same universe | Simplify | A §5.1 | Enough resolution for a descriptive percentile | −2h |
| X43 | v1.0 gate | 36 common months + 253 sessions; Branch A/B; 10/10 events | Full common window from 2019 (about 8 yrs); S10 replication acceptance; paper only if DIY survives | Replace | A §5.3 | History exists already; 36 months has no power | −10h |
| X44 | Astra falsification set | ≤101% richest control; ≤ median placebo; 2× drag; +1 session; >10% cash / >6% issuer | Kept verbatim as Pipeline §8 | Keep | — | Good, cheap, explicit | 0 |
| X45 | v1.0 decision rule | Default Nifty 50; rank by after-tax wealth among drawdown ≤ X; 1% tie order | Kept, plus DIY's extra conditions (replication, placebo ≥ 90th, ≥ 4 paper quarters) | Keep + Add | — | — | 0 |
| X46 | v1.0 lots | Demat FIFO (Astra correction) | Per-lot FIFO in `sim/ledger.py`, fail-early | Keep | OSS beancount | — | 0 |
| X47 | v1.0 tax | Incremental tax concept; rebate exclusion | Flat per-lot rates + exemption + cess; rebate note in report; household incremental deferred | Simplify | A §5.4 | Same for every book; doesn't change ranking | −8h |
| X48 | v1.0 sentiment 7a–7e | Five channels incl. chatter (ValuePickr, YouTube, Wikipedia, Trends, Bluesky) | Announcements first; GDELT second; positioning descriptive; chatter deferred | Simplify | A §6.2 | Exchange timestamps are PIT; chatter is noisy and terms-unclear | −40h |
| X49 | v1.0 labels | 5-point grade scale | 3-class + materiality + abstain | Replace | OSS FinBERT (PhraseBank 3-class); A §6.2 | Fewer classes for about 300 labels | −5h |
| X50 | v1.0 LLM | Ollama local model in pipeline | Optional baseline in B5 only; never in decisions | Simplify | Lit (debate/self-correction); OSS TradingAgents/ai-hedge-fund disclaimers | — | −10h |
| X51 | v1.0 analyser | Broad ratio set incl. Altman, QMJ | Narrow forensic set; financials excluded | Simplify | A §6.1 | Indian evidence and applicability | −10h |
| X52 | v1.0/v1.1 scheduler | IST freeze at 20:30; 15-minute feeds | None in A; quarterly cron in B8 | Defer | — | — | (in X22) |
| X53 | — | (none) | S10 replication vs official TRI as the data-correctness gate | Add | A Phase 2 lesson (zipline ratios), Phase 11 | Cheapest strong test of prices + actions + membership | +8h |
| X54 | — | (none) | Pre- AND post-liquidation after-tax wealth | Add | A §5.3 | Fund-vs-DIY tax asymmetry | +2h |
| X55 | — | (none) | `trials.csv` automatic trial log | Add | A §5.2 | Needed for honest multiple-testing disclosure / DSR | +1h |
| X56 | — | (none) | U2 fallback universe | Add | A Phase 11 pass 2 | Membership history may be incomplete | +3h |
| X57 | — | (none) | Block-bootstrap CI on annualised wealth difference | Add | A §5.2 | Honest uncertainty statement | +2h |
| X58 | v1.1 §2 app/ | Streamlit 3 pages | — | Defer | (in X18) | — | (in X18) |
| X59 | v1.1 data/ | DuckDB catalog | DuckDB optional query tool | Simplify | A §4.3 | — | −3h |
| X60 | v1.1 tooling | Pydantic + optional Pandera + strict mypy + import-linter + gitleaks | dataclasses; ruff; optional mypy; nbstripout | Simplify | A §4.3 | — | −6h |

## Totals

**Effort [Estimate].** Removed −851h, added +24h, net about **−827h** compared with v1.1 as designed. This is the sum of the Effort column. Overlapping items make it approximate. It is consistent with the audit's v1.1 estimate of 900–1,600h compared with 40–70h for Version A, because the rows here count only explicitly listed items.

**Action counts (measured from the 60 rows):**

| Action | Rows |
|---|---|
| Simplify | 17 |
| Replace | 12 (incl. 1 "Replace + Keep as fallback") |
| Keep | 12 (incl. simplified, reshaped, + Add) |
| Defer | 6 (incl. "Defer + Simplify", "Defer (Version C)") |
| Add | 5 |
| Delete | 5 (incl. the 31-adapter row) |
| Merge | 3 |
