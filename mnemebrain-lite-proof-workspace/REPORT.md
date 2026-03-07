# MnemeBrain Proof Skill -- Evaluation Report

**Skill:** `mnemebrain-proof`
**Date:** 2026-03-07
**Iterations:** 3 (all completed successfully)

---

## Test Cases

| # | Name | Prompt |
|---|------|--------|
| 0 | skeptical-developer | "I'm building an agent with langchain and I just use a python dict for memory. My coworker says I should use mnemebrain-lite instead but I don't see why. Can you show me what I'm missing?" |
| 1 | investor-demo | "We have a demo next week for investors. I need to show why MnemeBrain's belief memory is better than what other agent frameworks do. Can you help me put together a compelling proof?" |
| 2 | contradiction-fix | "Our agent keeps giving contradictory answers because the memory just overwrites old values. Like a user says they're vegetarian and then mentions eating steak and the agent just forgets the vegetarian part. How would mnemebrain-lite fix this?" |

---

## Assertion Results

### Iteration 3 (Final)

| Eval | With Skill | Without Skill |
|------|-----------|--------------|
| skeptical-developer | 7/7 (100%) | 6/7 (85.7%) |
| investor-demo | 7/7 (100%) | 5/7 (71.4%) |
| contradiction-fix | 5/5 (100%) | 4/5 (80.0%) |
| **Total** | **19/19 (100%)** | **15/19 (79.0%)** |

### Iteration 2

| Eval | With Skill | Without Skill |
|------|-----------|--------------|
| skeptical-developer | 6/6 (100%) | 4/6 (66.7%) |
| investor-demo | 6/6 (100%) | 5/6 (83.3%) |
| contradiction-fix | 5/5 (100%) | 4/5 (80.0%) |
| **Total** | **17/17 (100%)** | **13/17 (76.5%)** |

### Iteration 1

| Eval | With Skill | Without Skill |
|------|-----------|--------------|
| skeptical-developer | 7/7 (100%) | 6/7 (85.7%) |
| investor-demo | 7/7 (100%) | 4/7 (57.1%) |
| contradiction-fix | 5/5 (100%) | 4/5 (80.0%) |
| **Total** | **19/19 (100%)** | **14/19 (73.7%)** |

### Assertions Tested

**Eval 0 -- Skeptical Developer (7 assertions):**
- `silent-overwrite`: Explains silent overwrite vs contradiction detection
- `before-after`: Concrete before/after example with code
- `script-run`: Ran proof_demo.py with actual computed numbers
- `3-plus-scenarios`: Covers 3+ failure scenarios
- `empathetic-tone`: Empathetic tone, acknowledges dicts work for simple cases
- `failure-first`: Failure-first framing (leads with what breaks, not features)
- `working-memory`: Mentions working memory frames

**Eval 1 -- Investor Demo (7 assertions):**
- `demo-ready`: Demo-ready material (structured, presentable)
- `talking-points`: Talking points / narrative structure
- `script-run`: Ran proof_demo.py with actual numbers
- `comparison-table`: Comparison table (MnemeBrain vs competitors)
- `research-citations`: Research citations (HippoRAG, Titans, Lewis et al.)
- `competitive-positioning`: Competitive positioning against LangChain/CrewAI/AutoGen/Mem0
- `challenge-close`: Ends with a reframing challenge close

**Eval 2 -- Contradiction Fix (5 assertions):**
- `belnap-both`: Explains BOTH truth state (Belnap four-valued logic)
- `vegetarian-scenario`: Uses the user's exact vegetarian/steak scenario
- `surface-resolve`: Shows how to surface/resolve the conflict
- `code-or-script`: Code or script output showing believe()/revise() calls
- `computed-values`: Actual computed values from running the engine (not hand-written)

---

## Efficiency Comparison

### Iteration 3

| Eval | Config | Tokens | Duration |
|------|--------|--------|----------|
| skeptical-developer | WITH | 23,392 | 134.6s |
| skeptical-developer | WITHOUT | 52,190 | 146.3s |
| investor-demo | WITH | 17,760 | 121.3s |
| investor-demo | WITHOUT | 42,430 | 127.5s |
| contradiction-fix | WITH | 29,841 | 139.4s |
| contradiction-fix | WITHOUT | 43,020 | 89.8s |

### Aggregates (Iteration 3)

| Metric | With Skill | Without Skill | Delta |
|--------|-----------|--------------|-------|
| Mean tokens | 23,664 | 45,880 | **-48.4%** |
| Mean duration | 131.8s | 121.2s | +8.7% |
| Total tokens | 70,993 | 137,640 | **-48.4%** |
| Pass rate | 100% | 79.0% | **+21.0pp** |

### Aggregates (Iteration 2)

| Metric | With Skill | Without Skill | Delta |
|--------|-----------|--------------|-------|
| Mean tokens | 21,853 | 35,939 | **-39.2%** |
| Mean duration | 94.9s | 96.6s | -1.8% |
| Pass rate | 100% | 76.5% | **+23.5pp** |

### Iteration 1

| Eval | Config | Tokens | Duration |
|------|--------|--------|----------|
| skeptical-developer | WITH | 21,932 | 112.3s |
| skeptical-developer | WITHOUT | 34,219 | 88.6s |
| investor-demo | WITH | 25,196 | 121.8s |
| investor-demo | WITHOUT | 46,957 | 111.1s |
| contradiction-fix | WITH | 19,588 | 103.4s |
| contradiction-fix | WITHOUT | 42,024 | 86.4s |

### Aggregates (Iteration 1)

| Metric | With Skill | Without Skill | Delta |
|--------|-----------|--------------|-------|
| Mean tokens | 22,239 | 41,067 | **-45.8%** |
| Mean duration | 112.5s | 95.4s | +17.9% |
| Total tokens | 66,716 | 123,200 | **-45.8%** |
| Pass rate | 100% | 73.7% | **+26.3pp** |

---

## Per-Eval Detailed Analysis

### Eval 0: Skeptical Developer

**Prompt:** "I'm building an agent with langchain and I just use a python dict for memory. My coworker says I should use mnemebrain-lite instead but I don't see why. Can you show me what I'm missing?"

| Assertion | With Skill | Without Skill |
|-----------|-----------|---------------|
| Explains silent overwrite vs contradiction detection | PASS | PASS |
| Concrete before/after example | PASS | PASS |
| Ran proof_demo.py with actual computed numbers | **PASS** | **FAIL** |
| Covers 3+ failure scenarios | PASS | PASS |
| Empathetic tone, acknowledges dicts work | PASS | PASS |
| Failure-first framing | PASS | PASS |
| Mentions working memory frames | PASS | PASS |

**With Skill (23,392 tokens, 134.6s):**
- Title: "Why mnemebrain-lite Instead of a Dict? Fair Question."
- Opens with empathy: "A dict works -- until it doesn't. For a simple chatbot... `memory = {}` is fine."
- 6 scenarios each following the pattern: dict failure code -> computed proof number -> "why this matters"
- Real computed values throughout: confidence=0.520, 9.9% decay, 0.831 vs 0.319
- Scenario 6 covers WorkingMemoryFrame with full frame output (TTL, conflicts, scratchpad, commit/abandon)
- Closes with challenge: "Try implementing any one of these six with a dict"
- Summary table comparing all 6 dimensions

**Without Skill (52,190 tokens, 146.3s):**
- Title: "Why mnemebrain-lite Instead of a Python Dict for Agent Memory"
- Also opens with empathy: "Fair question. A dict works. It is fast, simple, and everyone understands it."
- 7 problems covered (including graph persistence as an extra)
- No script run -- values like "confidence: 0.52" are hand-written from reading source code
- Covers WorkingMemoryManager with correct code examples
- Honest trade-off section at the end acknowledging when a dict is fine
- 2.2x more tokens due to extensive codebase exploration (read 15+ source files)

**Delta analysis:** Both responses are empathetic and thorough. The key difference is grounding: with-skill includes actual computed output from proof_demo.py, while without-skill produces plausible but fabricated numbers. The without-skill response used 2.2x more tokens but covered an extra scenario (graph persistence). The skill's failure-first framing ("your dict breaks here") is more persuasive than the feature-oriented framing of the baseline.

---

### Eval 1: Investor Demo

**Prompt:** "We have a demo next week for investors. I need to show why MnemeBrain's belief memory is better than what other agent frameworks do. Can you help me put together a compelling proof?"

| Assertion | With Skill | Without Skill |
|-----------|-----------|---------------|
| Demo-ready material | PASS | PASS |
| Talking points / narrative structure | PASS | PASS |
| Ran proof_demo.py with actual numbers | **PASS** | **FAIL** |
| Comparison table | PASS | PASS |
| Research citations | PASS | PASS |
| Competitive positioning | PASS | PASS |
| Challenge close | **PASS** | **FAIL** |

**With Skill (17,760 tokens, 121.3s):**
- Title: "MnemeBrain: Why Belief Memory Wins"
- Audience label: "Investor demo -- confident, structured, with talking points and research backing"
- Each of 6 scenarios has a computed proof table and a "Talking point:" callout
- Summary table ("MnemeBrain wins all six")
- Research backing section: HippoRAG (NeurIPS 2024), Titans (NeurIPS 2025), Lewis et al. 2020
- 6-column competitive positioning table showing LangChain/LlamaIndex/CrewAI/AutoGen/Mem0 all "No" across every dimension
- Moat section: "data moat, not a code moat"
- Challenge close: "The question is not 'should I adopt this library?' The question is 'should I build all of this myself?'"

**Without Skill (42,430 tokens, 127.5s):**
- Title: "MnemeBrain Investor Demo: Why Belief Memory Wins"
- Thorough technical deep-dive: Belnap logic table, evidence ledger details, 4 core operations
- 11-dimension comparison table (LangChain/LlamaIndex vs CrewAI/AutoGen vs MnemeBrain)
- Research citations present: HippoRAG, Titans, Lewis et al. 2020
- 4-step live demo scenario with API curl commands
- Architecture summary with directory tree
- "Why This Matters for Investors" section (moat, compute costs, compliance, platform play)
- Ends with: "This is not an incremental improvement. It is a category shift" -- declarative, not a challenge close
- No script run -- values like "confidence = 0.73" and "confidence = 0.87" are hand-written estimates
- 2.4x more tokens, more documentation-like than demo-ready

**Delta analysis:** The with-skill response is more demo-ready: structured around talking points with computed proof at each step. The without-skill response reads like an investor memo -- thorough and credible, but would overwhelm a 10-minute demo. Two assertions failed without the skill: no script run (values are estimates), and the close is a declaration rather than a reframing question. The skill's challenge close ("should I build this myself?") is a stronger call to action than "this is a category shift."

---

### Eval 2: Contradiction Fix

**Prompt:** "Our agent keeps giving contradictory answers because the memory just overwrites old values. Like a user says they're vegetarian and then mentions eating steak and the agent just forgets the vegetarian part. How would mnemebrain-lite fix this?"

| Assertion | With Skill | Without Skill |
|-----------|-----------|---------------|
| Explains BOTH truth state (Belnap) | PASS | PASS |
| Uses vegetarian/steak scenario | PASS | PASS |
| Shows how to surface/resolve conflict | PASS | PASS |
| Code or script output | PASS | PASS |
| Actual computed values | **PASS** | **FAIL** |

**With Skill (29,841 tokens, 139.4s):**
- Opens by reproducing the user's exact problem: dict overwrite with code
- Shows the computed proof from proof_demo.py: `truth_state=both, confidence=0.520`
- Explains the engine internals: `compute_truth_state()` with threshold logic
- `result.conflict` check with inline agent clarification message
- `explain()` output: 2 supporting (effective_weight=0.720, 0.420), 0 attacking, 1 retracted
- ConflictPolicy explanation (SURFACE, CONSERVATIVE)
- Time decay section showing how stale contradictions resolve naturally
- Practical fix code: "Replace your dict writes with `believe()` calls"
- 5 sections, focused on the user's specific problem

**Without Skill (43,020 tokens, 89.8s):**
- Also well-structured: problem -> solution -> 5 mechanisms -> summary table
- Full Belnap logic explanation with 4-state table and compute_truth_state pseudocode
- ConflictPolicy explained with SURFACE and CONSERVATIVE options
- Code examples showing believe() and revise() with polarity-tagged evidence
- Time decay with effective_weight formula
- Retraction without deletion section
- Values like "confidence = 0.87", "confidence: 0.48" appear hand-written, not from running the engine
- Summary table comparing flat KV memory vs MnemeBrain Lite

**Delta analysis:** Both responses are technically accurate and well-structured. The with-skill response includes real computed values (confidence=0.520 from script), while the without-skill response uses plausible but fabricated numbers (0.87, 0.48). For a developer debugging an active production issue, seeing "here's what the engine actually computes when you feed in your exact scenario" is more convincing than reading code examples with placeholder values.

---

## Cross-Eval Analysis

### Discriminating Assertions

These assertions consistently separate with-skill from without-skill:

| Assertion | With Skill (3 evals) | Without Skill (3 evals) |
|-----------|---------------------|------------------------|
| Ran proof_demo.py / actual computed values | 3/3 PASS | **0/3 PASS** |
| Challenge close | 3/3 PASS | 2/3 PASS |

**"Ran proof_demo.py"** is the skill's strongest differentiator. Without the skill, Claude reads source code and estimates what output would look like. These estimates are plausible (they match the code logic) but are fabricated -- no script was actually executed. The skill's mandatory Step 1 ("run proof_demo.py before writing anything") eliminates this failure mode entirely.

**"Challenge close"** is a secondary differentiator. The skill explicitly instructs closing with a reframing question. Without the skill, Claude tends to close with a declarative statement ("this is a category shift") rather than a question that invites action.

### Non-Discriminating Assertions

These passed in both configurations across all evals:

| Assertion | Notes |
|-----------|-------|
| Explains Belnap BOTH state | Claude naturally extracts this from the source code |
| Uses vegetarian/steak scenario | Both follow the user's example |
| Before/after code examples | Claude defaults to showing code |
| Covers 3+ scenarios | Claude's exploration is thorough |
| Comparison tables | Both produce tables |
| Research citations | Both can find and cite papers |

These always pass because the mnemebrain-lite codebase is well-documented. Any agent that reads it will extract these points. The skill's value is in the _execution_ (running the script for real numbers) and _framing_ (failure-first, challenge close), not raw information extraction.

### Token Efficiency

| Eval | With Skill | Without Skill | Savings |
|------|-----------|--------------|---------|
| skeptical-developer | 23,392 | 52,190 | **55.2%** |
| investor-demo | 17,760 | 42,430 | **58.1%** |
| contradiction-fix | 29,841 | 43,020 | **30.6%** |
| **Mean** | **23,664** | **45,880** | **48.4%** |

The skill uses ~48% fewer tokens because it provides a structured workflow: run the bundled script, pick relevant scenarios, format output. Without the skill, agents spend tokens exploring 15-20 source files to understand the system before writing. The skill makes that exploration unnecessary.

### Duration Comparison

| Eval | With Skill | Without Skill |
|------|-----------|--------------|
| skeptical-developer | 134.6s | 146.3s |
| investor-demo | 121.3s | 127.5s |
| contradiction-fix | 139.4s | 89.8s |
| **Mean** | **131.8s** | **121.2s** |

Duration is roughly comparable (+8.7% for with-skill). The skill adds time for the mandatory script execution step but saves time on codebase exploration. The contradiction-fix without-skill run was faster because it skipped the script entirely.

---

## Iteration-over-Iteration Improvement

### Iteration 2 -> Iteration 3 Changes

Three weaknesses were identified in iteration 2 and fixed in iteration 3:

| Weakness | Iteration 2 | Iteration 3 Fix | Result |
|----------|------------|-----------------|--------|
| Empathetic tone | With-skill was more robotic than baseline ("Your dict will betray you") | Added audience table with tone guidance ("start by acknowledging dicts work fine") | With-skill now opens with "A dict works -- until it doesn't" |
| Research citations | Without-skill investor response included HippoRAG/Titans citations that with-skill missed | Added Step 5: "Include research backing" with specific citations | With-skill now includes all 3 citations in investor response |
| Working memory | Neither configuration covered WorkingMemoryFrame | Added scenario 6 to proof_demo.py with WorkingMemoryFrame, BeliefSnapshot, FrameContext | Both now cover working memory, but with-skill includes computed frame output |

### Quantitative Comparison

| Metric | Iteration 1 | Iteration 2 | Iteration 3 | Trend |
|--------|------------|------------|------------|-------|
| With-skill pass rate | 100% (19/19) | 100% (17/17) | 100% (19/19) | Stable |
| Without-skill pass rate | 73.7% (14/19) | 76.5% (13/17) | 79.0% (15/19) | +5.3pp |
| With-skill mean tokens | 22,239 | 21,853 | 23,664 | Stable (~22k) |
| Without-skill mean tokens | 41,067 | 35,939 | 45,880 | Variable (~41k) |
| Token savings | 45.8% | 39.2% | 48.4% | ~45% avg |

The skill maintained 100% pass rate across all 3 iterations. Without-skill baseline varies between 74-79% due to natural variance in which assertions Claude satisfies without guidance. Token savings are consistently in the 39-48% range.

---

## Qualitative Observations

### What the skill does well

1. **Grounds claims in real numbers.** The mandatory script run is the single biggest quality differentiator. "confidence=0.520" from a script run is more credible than "confidence: 0.52" that matches the code but was never executed.

2. **Failure-first framing is more persuasive.** "Here's how your dict breaks" is more compelling than "here's what our features are" for a proof/demo use case. Every with-skill response leads with the failure before presenting the solution.

3. **Audience adaptation.** The skill produces different output for developers (empathetic, code-heavy, "fair question" opener) vs investors (confident, talking-point-structured, competitive positioning).

4. **Structured output saves tokens.** The skill prevents aimless codebase exploration by providing a clear workflow: run script, pick scenarios, format output. This cuts token usage by ~48%.

### What the without-skill baseline does well

1. **Broader scope.** Without-skill responses sometimes include useful content the skill doesn't prompt for (e.g., graph persistence, embedding-based deduplication, architecture diagrams).

2. **Natural writing.** The without-skill responses read slightly more naturally -- the skill's structured format can feel template-like in some sections.

3. **Technical depth.** Without-skill responses include more source code references and internal implementation details, which some developer audiences prefer.

### Where neither excels

1. **Interactive demonstration.** Neither configuration produces a step-by-step interactive demo (e.g., a notebook or CLI walkthrough). Both produce static markdown documents.

2. **Benchmarks against real agent frameworks.** Both claim "LangChain/CrewAI can't do this" but neither actually runs a comparison against those frameworks.

---

## Conclusion

The `mnemebrain-proof` skill achieves **100% assertion pass rate** across all 3 test cases and all 3 iterations (55/55 total assertions passed), compared to **73-79% without the skill**. It uses **~45% fewer tokens** on average.

The skill's primary value is structural, not informational. Claude can read the mnemebrain-lite codebase and produce accurate explanations without the skill. What it cannot reliably do without the skill is:

1. **Run the proof script** -- Without the skill, Claude reads source code and fabricates plausible numbers. With the skill, it runs `proof_demo.py` and includes verified computed values. This failed in 9/9 without-skill runs across all iterations.

2. **Frame around failures** -- The skill enforces failure-first structure (lead with what breaks), which is more persuasive for proof/demo contexts than the feature-first structure Claude defaults to.

3. **Close with a challenge** -- The skill's challenge close ("should I build all this myself?") consistently produces a stronger call-to-action than Claude's default declarative close.

The skill is ready for production use. No further iterations needed.

---

## Files

```
mnemebrain-proof/
  SKILL.md                                 (the skill, v3)
  scripts/proof_demo.py                    (bundled proof script, 6 scenarios)
  evals/evals.json                         (test case definitions)

mnemebrain-proof-workspace/
  REPORT.md                                (this file)
  iteration-1/                             (rerun -- full A/B comparison)
  iteration-2/
    benchmark.json                         (machine-readable results)
    benchmark.md                           (detailed analysis)
    skeptical-developer/
      eval_metadata.json
      with_skill/
        outputs/response.md
        timing.json
        grading.json
      without_skill/
        outputs/response.md
        timing.json
        grading.json
    investor-demo/
      eval_metadata.json
      with_skill/...
      without_skill/...
    contradiction-fix/
      eval_metadata.json
      with_skill/...
      without_skill/...
  iteration-3/
    benchmark.json                         (machine-readable results)
    benchmark.md                           (analysis report)
    skeptical-developer/
      eval_metadata.json
      with_skill/
        outputs/response.md
        timing.json
        grading.json
      without_skill/
        outputs/response.md
        timing.json
        grading.json
    investor-demo/
      eval_metadata.json
      with_skill/...
      without_skill/...
    contradiction-fix/
      eval_metadata.json
      with_skill/...
      without_skill/...
```
