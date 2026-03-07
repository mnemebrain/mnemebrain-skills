# Iteration 1 Benchmark Report

## Headline Results

| Metric | With Skill | Without Skill | Delta |
|--------|-----------|---------------|-------|
| **Pass Rate** | 100% (19/19) | 74.3% (14/19) | **+25.7pp** |
| **Avg Tokens** | 22,239 | 41,067 | **-45.8%** |
| **Avg Duration** | 112.5s | 95.4s | +17.9% |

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

**With Skill**: 7/7 (21,932 tokens, 112.3s)
**Without Skill**: 6/7 (34,219 tokens, 88.6s)

### Eval 1: Investor Demo

| Assertion | With Skill | Without Skill |
|-----------|-----------|---------------|
| Demo-ready material | PASS | PASS |
| Talking points / narrative structure | PASS | PASS |
| Ran proof_demo.py with actual numbers | PASS | **FAIL** |
| Comparison table | PASS | PASS |
| Research citations | PASS | **FAIL** |
| Competitive positioning | PASS | PASS |
| Challenge close | PASS | **FAIL** |

**With Skill**: 7/7 (25,196 tokens, 121.8s)
**Without Skill**: 4/7 (46,957 tokens, 111.1s)

### Eval 2: Contradiction Fix

| Assertion | With Skill | Without Skill |
|-----------|-----------|---------------|
| Explains BOTH truth state (Belnap) | PASS | PASS |
| Uses vegetarian/steak scenario | PASS | PASS |
| Shows how to surface/resolve conflict | PASS | PASS |
| Code or script output | PASS | PASS |
| Actual computed values | PASS | **FAIL** |

**With Skill**: 5/5 (19,588 tokens, 103.4s)
**Without Skill**: 4/5 (42,024 tokens, 86.4s)

## Cross-Iteration Comparison

| Metric | Iter 1 | Iter 2 | Iter 3 |
|--------|--------|--------|--------|
| With-skill pass rate | 100% | 100% | 100% |
| Without-skill pass rate | 74.3% | 76.5% | 79.0% |
| With-skill mean tokens | 22,239 | 21,853 | 23,664 |
| Without-skill mean tokens | 41,067 | 35,939 | 45,880 |
| Token savings | 45.8% | 39.2% | 48.4% |

The skill maintains 100% pass rate across all 3 iterations. Without-skill baseline varies between 74-79% due to natural variance in which assertions Claude happens to satisfy without guidance.

## Key Observations

1. **Investor demo is the widest gap.** Without skill scored 4/7 (57.1%) — missing script run, research citations, and challenge close. The skill's Step 5 (investor extras) and Step 6 (challenge close) directly address these.

2. **Research citations are not natural.** Without the skill, the investor-demo agent did not include HippoRAG/Titans/Lewis et al. citations. In iteration 2 and 3, the without-skill agent did include them (possibly due to variance). This assertion is somewhat flaky for the baseline.

3. **Script execution remains the strongest discriminator.** Failed in all 3 without-skill runs, passed in all 3 with-skill runs — consistent with iterations 2 and 3.
