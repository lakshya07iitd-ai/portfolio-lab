# Prompt for Astra: critique the pipeline, then rebuild it practically

**Attach:** `Portfolio-Pipeline.md` (main target), `Opus-Reply-to-Astra.md`, `optimizer_check2.py`. Optional: `Portfolio-Reports-Review.md`.

---

You are reviewing a research-pipeline design for one person: **Lakshya, an IIT Delhi student investing their own money in INR as an Indian resident**. The design came out of three review rounds between you (Astra) and Opus. Your job has two parts: **(1) critique Opus's pipeline adversarially, and (2) write your own corrected, practical pipeline.** Research and design only: no application code and no trading code.

## Fixed context (don't re-argue these)

- Base case is India and INR. The objective is **post-tax INR wealth** against investable Indian index funds (Nifty 50, Nifty100 Low Volatility 30, Nifty200 Quality 30), a 70/30 Nifty/liquid-fund mix, and placebo portfolios.
- Selection is separate from cash scaling. The base case has no optimizer.
- Forward paper trading judges **implementation fidelity**, not return superiority.
- "Buy the index fund" is an acceptable final answer.
- One developer, part-time, a laptop, mostly free data. CMIE Prowess via the IIT Delhi library is the main candidate source; its coverage and licence are unverified.

## Part 1 · Critique (be adversarial and specific)

Check Opus's pipeline for:

1. **Logical errors.** Does a stage use information not yet available at its freeze time (look-ahead)? Do two stages contradict each other? Is any falsification criterion impossible to fail, or impossible to pass?
2. **Practical infeasibility.** Steps a single student realistically can't complete: data that likely isn't in Prowess, rights that likely forbid the use, rules whose dates can't be reconstructed, tests that need data that doesn't exist.
3. **Wrong or unverified India facts.** Tax rates and rules, STT, stamp duty, DP charges, settlement-cycle dates, price bands, ASM/GSM, index launch dates and methodology, Ind AS timing, the Section 87A rebate interaction. Mark each as *confirmed (with source)*, *wrong (with correction)* or *unverifiable*.
4. **Statistical weaknesses.** Power, multiple testing, overlapping windows, backfilled index history, placebo design flaws, the choice of a 90th-percentile threshold.
5. **Over-engineering.** Stages or tests that cost a lot and are unlikely to change the final decision (fund vs DIY). Say what to delete or merge.
6. **Missing pieces.** Anything a practical version needs that Opus left out. Examples: the minimum viable dataset, a fallback when Prowess fails, how the investor actually holds the fund controls, what to do with existing holdings.

**Rules for the critique:**
- Rank issues by **impact on the final decision**, highest first. Report at most **15 issues**.
- One row per issue, in this format: `# | Stage | Problem (≤25 words) | Severity (Blocker/Major/Minor) | Fix (≤30 words)`.
- No praise, no restating the pipeline, no generic caveats. If you agree with a stage, don't mention it.
- When you rely on a fact you can't verify, say "unverified" rather than asserting it.
- If you rerun or extend any numbers (for example `optimizer_check2.py` or the French-data near-tie), report only: what you ran, the inputs and vintage, and the result in one line each.

## Part 2 · Your corrected, practical pipeline

Rebuild the pipeline as **you** would actually run it, given the constraints above. Requirements:

1. **Minimum viable path first.** The smallest sequence of stages that produces a defensible "fund vs DIY low-risk sleeve" answer. Mark everything else **Later** or **Cut**.
2. **Two branches**, chosen by the Prowess audit outcome:
   - **A:** point-in-time history available.
   - **B:** forward-only, with historical evidence from the published indices and fund NAVs.
   Specify the exact pass/fail criteria for the audit.
3. For each stage give only: **purpose → inputs → output → acceptance check → main failure mode.** One short line each.
4. **Preregistered decision rule.** Write the exact rule that converts the results into "hold fund X" or "run DIY sleeve Y", including tie-breaking and what happens if the evidence is inconclusive.
5. **Falsification set.** At most **six** tests, each with its pre-specified kill criterion. Justify every test you keep from Opus's list and every one you drop.
6. **Diff vs Opus.** End with a table: `Opus stage | Your change (Keep / Merge / Cut / Replace / New) | Reason (≤20 words)`.

## Output budget and format

- Total length **≤ 1,800 words**, excluding tables. Prefer tables to prose.
- Sections in this order: **1. Verdict** (≤80 words) · **2. Critique table** · **3. Practical pipeline** (Branch A / Branch B) · **4. Decision rule** · **5. Falsification set** · **6. Diff vs Opus** · **7. Open questions for Opus** (≤5, each answerable in one paragraph).
- Don't quote the input documents back. Refer to them as "Opus Stage N".
- Cite sources only for factual claims about Indian rules, data products or papers: a link or a precise reference, one per claim.
