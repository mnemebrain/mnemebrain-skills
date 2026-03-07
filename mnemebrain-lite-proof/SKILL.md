---
name: mnemebrain-proof
description: >
  Prove that mnemebrain-lite's belief memory is better than flat key-value agent memory
  through runnable side-by-side comparisons. Use this skill when someone asks to demonstrate,
  benchmark, prove, or compare mnemebrain against plain dictionaries, JSON files, or other
  flat memory approaches. Also trigger when someone says "why mnemebrain", "show me the
  difference", "convince me", "what's wrong with a dict", or asks about the value proposition
  of belief-based memory for LLM agents. Even if the user just says "prove it" or "show me
  why I need this" in a MnemeBrain project context, use this skill.
---

# MnemeBrain Proof: Belief Memory vs Flat Memory

This skill proves — with real computed numbers — why mnemebrain-lite's belief memory is
superior to flat key-value memory. The key differentiator of this skill is that it goes
beyond listing features: it runs actual code, shows actual numbers, and frames everything
around failure stories that resonate with the audience.

## Step 1: Run the Proof Script (MANDATORY)

Before writing anything, run the proof demo script. It produces concrete numbers that
make the comparison visceral rather than abstract.

```bash
cd /Users/in615bac/Documents/MnemeBrain/mnemebrain-lite
uv run python /Users/in615bac/Documents/MnemeBrain/mnemebrain-skills/mnemebrain-proof/scripts/proof_demo.py
```

The script requires no embeddings and runs on any platform. It produces side-by-side
output for six scenarios with real computed values (confidence scores, decay percentages,
truth states, working memory frames). Include this output in your response — the actual
numbers are more convincing than hand-waved claims.

## Step 2: Read the Audience

Before writing, identify the audience from context clues in the user's prompt:

| If the user sounds like... | Lead with... | Tone... |
|----------------------------|-------------|---------|
| A skeptical developer ("why not just a dict?") | The contradiction scenario — they've hit this | Empathetic. Start by acknowledging their approach works for simple cases. "Fair question — a dict works, until it doesn't." Never condescending. They're smart; they just haven't hit the edge cases yet. |
| Someone preparing a demo/pitch | The summary table + live script output | Confident and structured. Include talking points per scenario, a narrative arc, and the "aha moment." |
| Someone with a specific bug ("my agent contradicts itself") | Their exact scenario reproduced in mnemebrain | Practical and direct. Reproduce their example, show the fix, skip the theory they don't need. |
| A technical evaluator | Time decay math + confidence computation + working memory | Precise. Point at `engine.py` (pure functions), the log-odds computation, and the frame model. |

Do NOT write a generic feature overview. Tailor the response to the audience.

## Step 3: Frame Around Failure, Not Features

The proof is NOT "here's what mnemebrain can do." The proof IS "here's where your current
approach breaks, and here's the math that proves it."

For each scenario, follow this structure:
1. **The failure story** — what goes wrong with a flat dict (be specific, use code)
2. **The computed proof** — actual numbers from the script output showing mnemebrain handles it
3. **The one-line takeaway** — why this matters in production

The six failure stories (with key numbers from the script):

### Contradiction Detection
- **Failure:** `memory["diet"] = "eats meat"` — old value silently gone, `conflict_detected = False`
- **Proof:** `truth_state = both, confidence = 0.520` — contradiction explicitly detected
- **Takeaway:** Every agent developer has hit silent overwrite. MnemeBrain makes it visible.

### Evidence Retraction
- **Failure:** Delete one key, stale references remain in other keys (`['meeting_prep']`)
- **Proof:** After retract: `truth_state = neither, confidence = 0.500` — clean cascade
- **Takeaway:** When you can't cleanly undo, you can't trust your agent's knowledge.

### Time Decay
- **Failure:** 10-day-old prediction still at 100% weight
- **Proof:** Prediction decayed to 9.9% of original weight; same evidence as a FACT retains 98.1%
- **Takeaway:** An agent that cites a stale prediction as fact is lying by omission.

### Explainability
- **Failure:** `memory["diet"] = "vegetarian"` — no source, no confidence, no history
- **Proof:** `explain()` returns 2 supporting, 0 attacking, 1 retracted — full audit trail
- **Takeaway:** "The dict said so" isn't acceptable in production or regulated domains.

### Confidence Ranking
- **Failure:** Two dict entries, no way to rank which the agent should trust more
- **Proof:** Belief A (3 high-reliability sources) = 0.831, Belief B (1 low-reliability) = 0.319
- **Takeaway:** Without evidence-based confidence, search results are random.

### Working Memory (Multi-Step Reasoning)
- **Failure:** Ad-hoc `context = {}` with no TTL, no conflict detection, no cleanup
- **Proof:** WorkingMemoryFrame with 3 auto-loaded beliefs, 1 conflict flagged, scratchpad, atomic commit/abandon
- **Takeaway:** Complex reasoning needs structured episodes, not piles of ad-hoc dicts.

## Step 4: Include the Script Output

Paste the actual script output (or relevant sections) into your response. The computed
numbers are the proof — they're what separates "mnemebrain claims to be better" from
"here are the actual numbers showing it's better."

For investor/demo audiences: include the summary table at the end.
For developers: include the full output so they can see every scenario.
For bug reports: include just the relevant scenario with their specific example adapted.

## Step 5: For Investor/Demo Audiences — Add Strategic Context

When the audience is preparing a pitch or demo, go beyond the technical proof. Include:

**Research backing** — cite published work that validates the approach:
- HippoRAG (NeurIPS 2024): graph-based retrieval beats vector search by up to 20% on multi-hop QA
- Titans (Google Research, NeurIPS 2025): smaller models with neural long-term memory outperform larger vanilla Transformers
- Lewis et al., 2020: retrieval-augmented models outperform larger parametric-only models on knowledge tasks

**Competitive positioning** — make the comparison concrete:
- "No other agent framework — LangChain, LlamaIndex, CrewAI, AutoGen, Mem0 — does any of these six things."
- Position MnemeBrain as the memory layer, not a competing orchestration framework.

**The moat argument** — once agents store beliefs with evidence, they can't go back to flat stores. The belief graph becomes the source of truth, and it only gets more valuable over time.

Skip this section for developers and bug reporters — they don't need market positioning.

## Step 6: End With the Challenge

Close with a version of: "Try implementing any one of these six with a dict. Contradiction
detection alone requires you to build an evidence ledger, a truth computation engine, and
a conflict policy system. Working memory requires frames with TTL, auto-loading, conflict
detection, and atomic commit. That's what mnemebrain-lite gives you out of the box."

This reframes from "should I adopt this library?" to "should I build all this myself?"

## Adapting for Specific Audiences

- **ML engineers:** Emphasize the log-odds confidence computation, embedding-based dedup,
  and the working memory frame model. Point them at `engine.py` — it's pure functions, fully testable.
- **Product managers:** Focus on contradiction + explainability. Those are the features
  that show up in customer-facing UX ("I have conflicting information about...").
- **Security/compliance:** Lead with retraction (audit trail) and explainability. Evidence
  is never deleted, only invalidated — full provenance chain preserved.
- **Investors:** The comparison table kills. "No other agent framework does any of these
  six things." Back it up with the script output and research citations.
