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

This skill demonstrates — through concrete, runnable scenarios — why mnemebrain-lite's
belief memory is superior to the plain key-value dictionaries that most LLM agents use today.

## The Core Problem

Most agent memory today is a `dict[str, str]` or a JSON file. This works until it doesn't:

| Scenario | Flat dict | MnemeBrain |
|----------|-----------|------------|
| User says "I'm vegetarian" then later "I had steak last night" | Silently overwrites. Old value gone. | Detects contradiction (BOTH state). Surfaces conflict with full evidence chain. |
| Source that said "meeting at 3pm" turns out to be wrong | Manual find-and-delete. Hope you catch everything. | `retract(evidence_id)` — all affected beliefs auto-recompute. |
| "The CEO is leaving" — rumor from 2 weeks ago | Still sitting in memory at full weight. | Prediction-type belief decays to near-zero in days. |
| "Why does the agent think X?" | No way to answer. It's a string in a dict. | `explain()` returns supporting evidence, attacking evidence, and expired evidence. |
| "User is vegetarian" and "User doesn't eat meat" | Stored as two separate entries. | Merged via embedding similarity (>0.92 threshold). |

## Running the Proof

There is a self-contained demo script at `scripts/proof_demo.py` in this skill's directory.
It runs five scenarios side-by-side and prints a clear comparison report.

```bash
# From the mnemebrain-lite project root
cd /Users/in615bac/Documents/MnemeBrain/mnemebrain-lite
uv run python /Users/in615bac/Documents/MnemeBrain/mnemebrain-skills/mnemebrain-proof/scripts/proof_demo.py
```

The script does NOT require embeddings — it uses mnemebrain-lite's engine and models
directly to demonstrate the computational advantages. This means it runs on any platform
including Intel Macs.

## The Five Proof Scenarios

Walk through each one with the audience. For each scenario, explain what happens in both
systems, then show the script output to confirm.

### 1. Contradiction Detection

**Setup:** An agent learns "user is vegetarian" from message 12, then later encounters
"user had steak last night" from message 45.

**Flat memory:** The second write silently replaces the first. The agent now believes the
user eats meat, with no record that a conflict exists. If another part of the system cached
the old value, you have an invisible inconsistency.

**MnemeBrain:** Both pieces of evidence are stored. The truth engine computes `BOTH` —
an explicit signal that contradictory evidence exists. The agent can surface this to the
user: "I have conflicting information about your diet. You mentioned being vegetarian, but
also had steak recently. Which is current?"

### 2. Evidence Retraction

**Setup:** Evidence "meeting is at 3pm" came from a calendar invite that was later cancelled.

**Flat memory:** You have to find every key that was derived from that invite and manually
delete or update each one. If you miss one, the agent gives stale advice.

**MnemeBrain:** Call `retract(evidence_id)`. Every belief that relied on that evidence
is found automatically. Their truth states and confidence scores recompute. If that was
the only supporting evidence, the belief drops to `NEITHER` (insufficient evidence).

### 3. Time Decay

**Setup:** A prediction "stock will rise tomorrow" was stored 10 days ago.

**Flat memory:** Still there. Still at full weight. The agent might reference a 10-day-old
prediction as if it's current.

**MnemeBrain:** Predictions have a 3-day half-life. After 10 days, the evidence weight
has decayed to ~10% of its original value. The confidence score reflects this — the belief
is effectively faded out without anyone having to manually expire it.

### 4. Explainability

**Setup:** Someone asks "Why does the agent think the user is vegetarian?"

**Flat memory:** `memory["diet"] = "vegetarian"`. That's all you have. No source, no
timestamp, no competing evidence, no confidence level.

**MnemeBrain:** `explain("user is vegetarian")` returns:
- Supporting evidence: content, source, weight, reliability, timestamp
- Attacking evidence: same detail
- Expired/retracted evidence: still visible for audit
- Computed truth state and confidence

### 5. Confidence Ranking

**Setup:** Two beliefs exist — one backed by 3 pieces of high-reliability evidence, another
backed by 1 low-reliability piece.

**Flat memory:** Both are strings in a dict. No way to rank them. If you search, you get
both with equal weight.

**MnemeBrain:** Confidence is computed from the evidence ledger using log-odds with sigmoid.
More evidence, higher reliability, and fresher timestamps all contribute to higher confidence.
Search results are ranked by a blend of semantic similarity and confidence.

## Presenting the Results

After running the script, walk through the output section by section. Key talking points:

1. **"Flat memory is fine for simple cases."** Acknowledge this. The proof isn't that dicts
   are useless — it's that they fail silently at the edges, and those edges are exactly where
   agent reliability matters most.

2. **"The contradiction scenario is the killer."** This is the one that resonates most with
   people who've built agents. Every agent developer has hit the silent-overwrite problem.

3. **"Retraction is about trust."** When you can't cleanly undo, you can't trust. MnemeBrain's
   retraction cascade means you can always recover from bad input.

4. **"Decay is about not lying."** An agent that cites a week-old prediction as fact is lying
   by omission. Time decay prevents this without manual bookkeeping.

5. **"Explainability is table stakes for production."** In any regulated or high-stakes domain,
   "the dict said so" isn't an acceptable answer.

## Adapting the Proof

The script is self-contained and can be modified for specific audiences:

- **For ML engineers:** Emphasize the log-odds confidence computation and embedding-based dedup
- **For product managers:** Focus on the contradiction and explainability scenarios
- **For security/compliance:** Lead with retraction (audit trail) and explainability
- **For skeptics:** Run the script live, let them see the output, then ask "how would you
  do this with a dict?"
