# Prompt for ChatGPT: critique and revise the repo plan

**Attach:** `Repo-Plan.md` (the target to revise) and `Final-Pipeline.md` (the design it implements; context only).

---

You are a senior Python data/quant engineer reviewing a **repository plan** for a one-person research project. The owner is Lakshya, an IIT Delhi student in India. The project is a private **India/INR portfolio research lab** with:
- a finance analyser (NSE/BSE XBRL, filings, transcripts);
- a sentiment engine (institutional positioning, news, public chatter);
- a low-volatility stock sleeve with overlays, tested against index-fund controls;
- paper execution, a tax-lot ledger and evaluation.

`Final-Pipeline.md` is the agreed design (layers L0–L14). `Repo-Plan.md` turns it into a code layout. Your job is to **critique the repo plan, improve it on your own, and return the complete revised plan plus a full change log.** This is a plan only; write no implementation code. Short config or schema snippets are fine where the plan already uses them.

## Fixed constraints (don't change these; if you think one is wrong, raise it only in "Challenges")

1. **Point-in-time reads only.** Decision code reads data solely through `pit.query(as_of=...)`, and import-linter contracts enforce the layer boundaries.
2. **Exact money:** `Decimal` INR in the ledger, tax and costs.
3. **Rules are dated data.** Fees, tax rates, universe and overlays live in dated YAML; old rows are never edited.
4. **Rights register gates every source.** No scraping of sources whose terms forbid it. Licensed data never reaches GitHub or CI.
5. **One `Book` interface** for the core sleeve, overlays, fund controls, 70/30 and placebos. Execution, ledger and evaluation are shared.
6. **Local-first:** one developer, a laptop or a small always-on machine, mostly free data, Parquet + DuckDB, no heavy infrastructure (no Kubernetes, Kafka or cloud data warehouses).
7. **Text and LLM output never directly moves money**, and LLMs never produce a decision number.
8. **Section numbering of `Repo-Plan.md` stays stable.** New material goes in new subsections (e.g. 4.5) or a new final section.

## What to review

1. **Structure.** Are package boundaries right? Is anything over-split for one developer, or missing (e.g. a feature store, a snapshot publisher, a label store, a migrations approach)? Is anything in the wrong layer?
2. **Contracts.** Are `SourceAdapter`, `Book`, `FreezeContext`, the PIT tables and the import-linter rules sufficient and internally consistent? Can look-ahead still leak through derived tables, caches, model artefacts, config changes or the dashboard?
3. **Data model.** Missing keys or columns (e.g. versioning of derived tables, action-set versions, model/prompt versions, corrections and deletions)? How are schema changes migrated?
4. **Testing.** Gaps in the test plan; which tests give the most protection per hour; flaky-test risks (network, broker format changes).
5. **Practicality.** Tool choices (uv, pandera, typer, Streamlit, cron/launchd, Ollama), and what will hurt a single developer: setup cost, maintenance, breakage from NSE and broker format changes, macOS vs Linux scheduling.
6. **Security and privacy.** Secrets, personal financial data, licensed data, and proving the protocol timestamp.
7. **Milestones.** Is the order M0–M10 right? Is each "definition of done" testable? What should move earlier or later?
8. **India specifics** that affect the code layout: NSE/BSE dual listing, corporate-action types, T+1 settlement history, price bands, ASM/GSM, Ind AS breaks, ₹ lakh/crore scaling, demat FIFO, the new Income-tax Act 2025 numbering.

## How to make changes

- **Make the changes yourself** in the revised plan. Don't just recommend them.
- Prefer **removing or simplifying** over adding. Every addition must earn its maintenance cost for one person.
- Don't invent facts about Indian rules, APIs or libraries. If you rely on something you can't verify, mark it `(unverified)` in the plan.
- Keep the owner's voice and format: tables over prose, short lines.

## Output (exactly these four parts, in this order)

### Part A · Verdict
At most 100 words: the three most important problems you found and fixed.

### Part B · Change log
One row per change, numbered, in this table format:

| ID | Section | Type (Add / Remove / Modify / Move / Rename) | Before (≤20 words or "—") | After (≤25 words) | Why (≤30 words) | Impact (High / Med / Low) |

Rules:
- **Every** difference between the original and your revised plan must appear here, including renames and moved files. Changes not listed here are not allowed.
- Group related edits under one ID only if they form one decision.
- Sort by Impact, High first.

### Part C · Revised `Repo-Plan.md` (complete)
- Return the **full** document from title to last line, ready to save as a replacement file. No "unchanged" placeholders, no ellipses, no "same as before".
- Tag each changed or added line or table row with its change ID at the end, e.g. `[C7]`, so the diff can be traced. Removed items appear only in Part B.
- Update the version line to `v1.1 (ChatGPT revision)` with the date.

### Part D · Challenges and open questions
- **Challenges** (≤ 5): any fixed constraint you believe is wrong, with the reason and the change you would make. Don't apply them in Part C.
- **Open questions** (≤ 5): decisions only the owner can make, each answerable in one line.

## Budget

- Part B: at most 40 rows. If you have more, keep the highest-impact ones and merge or drop the rest. **Don't make the dropped changes in Part C**, so the change log stays complete.
- No preamble or closing remarks outside the four parts.
