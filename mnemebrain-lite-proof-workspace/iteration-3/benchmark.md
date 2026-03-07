# Iteration 3 Benchmark Report

## Headline Results

| Metric | With Skill | Without Skill | Delta |
|--------|-----------|---------------|-------|
| **Pass Rate** | 100% (19/19) | 79.0% (15/19) | **+21.0pp** |
| **Avg Tokens** | 23,664 | 45,880 | **-48.4%** |
| **Avg Duration** | 131.8s | 121.2s | +8.7% |

The skill achieves **perfect assertion pass rate** while using **less than half the tokens**. Duration is slightly higher due to the mandatory script execution step, but the token savings more than compensate.

## Per-Eval Breakdown

### Eval 0: Skeptical Developer

| Assertion | With Skill | Without Skill |
|-----------|-----------|---------------|
| Explains silent overwrite vs contradiction detection | PASS | PASS |
| Concrete before/after example | PASS | PASS |
| Ran proof_demo.py with actual computed numbers | PASS | **FAIL** |
| Covers 3+ failure scenarios | PASS | PASS |
| Empathetic tone, acknowledges dicts work | PASS | PASS |
| Failure-first framing | PASS | PASS |
| Mentions working memory frames | PASS | PASS |

**With Skill**: 7/7 (23,392 tokens, 134.6s)
**Without Skill**: 6/7 (52,190 tokens, 146.3s)

Key difference: Without skill produced hand-estimated values ("confidence: 0.52") rather than running the script. The skill's mandatory Step 1 (run proof_demo.py) eliminates this failure mode entirely.

### Eval 1: Investor Demo

| Assertion | With Skill | Without Skill |
|-----------|-----------|---------------|
| Demo-ready material | PASS | PASS |
| Talking points / narrative structure | PASS | PASS |
| Ran proof_demo.py with actual numbers | PASS | **FAIL** |
| Comparison table | PASS | PASS |
| Research citations | PASS | PASS |
| Competitive positioning | PASS | PASS |
| Challenge close | PASS | **FAIL** |

**With Skill**: 7/7 (17,760 tokens, 121.3s)
**Without Skill**: 5/7 (42,430 tokens, 127.5s)

Two failures without skill: no script run (same pattern as eval 0), and ended with a declarative statement rather than a reframing challenge close. The skill's Step 6 ("end with a challenge close that reframes") directly addresses the second failure.

### Eval 2: Contradiction Fix

| Assertion | With Skill | Without Skill |
|-----------|-----------|---------------|
| Explains BOTH truth state (Belnap) | PASS | PASS |
| Uses vegetarian/steak scenario | PASS | PASS |
| Shows how to surface/resolve conflict | PASS | PASS |
| Code or script output | PASS | PASS |
| Actual computed values | PASS | **FAIL** |

**With Skill**: 5/5 (29,841 tokens, 139.4s)
**Without Skill**: 4/5 (43,020 tokens, 89.8s)

Without skill produced plausible-looking but fabricated numbers. With skill included actual script output (confidence=0.520, effective_weight=0.720/0.420).

## Cross-Eval Analysis

### Discriminating Assertions
The strongest discriminators between with-skill and without-skill:
1. **"Ran proof_demo.py with actual computed numbers"** — Failed in ALL 3 without-skill runs, passed in ALL 3 with-skill runs. This is the skill's primary value-add.
2. **"Challenge close"** — Failed in investor-demo without skill. The skill's explicit instruction produces a reframing question.
3. **"Actual computed values"** — Failed in contradiction-fix without skill. Same root cause as #1.

### Non-Discriminating Assertions
These passed in both configurations across all evals:
- "Concrete before/after example" — Claude naturally produces these
- "Covers 3+ failure scenarios" — Claude's default exploration is thorough
- "Research citations" — Claude includes academic references without prompting

### Token Efficiency
The skill uses 48.4% fewer tokens on average. This is because the skill provides a structured workflow (run script, pick scenarios, format output) that prevents the agent from spending tokens on exploratory codebase reading. Without the skill, agents read 15-20 source files; with the skill, they run the bundled script and focus on presentation.

## Iteration 2 vs Iteration 3 Comparison

| Metric | Iter 2 With Skill | Iter 3 With Skill | Change |
|--------|-------------------|-------------------|--------|
| Pass Rate | 89.5% (17/19) | **100% (19/19)** | +10.5pp |
| Empathetic tone | Mixed | Consistent | Fixed |
| Research citations | Missing in investor | Present | Fixed |
| Working memory coverage | None | Full scenario | Added |

### What Improved
1. **Empathetic tone** — Iteration 2's skill-guided responses were more robotic than baseline. The audience table with tone guidance ("start by acknowledging dicts work fine for simple cases") fixed this. All 3 iteration-3 with-skill responses open with empathy.

2. **Research citations for investors** — Iteration 2's without-skill investor response included HippoRAG/Titans citations that the with-skill response missed. Step 5 now explicitly instructs including these. Iteration 3 with-skill includes all three citations.

3. **Working memory frames** — Neither configuration covered WorkingMemoryFrame in iteration 2. The new scenario 6 in proof_demo.py and the skill's scenario list now ensure coverage. Both with-skill and without-skill mention it in iteration 3, but with-skill includes computed frame output.

### What Stayed Strong
- Failure-first framing remains consistent with skill
- Script execution remains the primary differentiator
- Token efficiency advantage maintained

## Analyst Observations

1. **The "actual numbers" gap is structural.** Without the skill, Claude reads source code and estimates what the output would be. These estimates are plausible but fabricated. The skill eliminates this by making script execution mandatory before any writing. This is the skill's strongest and most reliable differentiator.

2. **Empathetic tone is now a wash.** In iteration 2, without-skill had better empathy. In iteration 3, both are comparable. The skill's tone guidance closed the gap without over-constraining.

3. **Token savings are a bonus, not the pitch.** The 48% token reduction is impressive but secondary. The real value is correctness (real numbers vs fabricated ones) and structural completeness (challenge close, working memory coverage).

4. **No flaky assertions.** All assertions produced consistent results across the eval set. No assertion flipped between pass/fail across similar test cases, suggesting the grading criteria are well-calibrated.
