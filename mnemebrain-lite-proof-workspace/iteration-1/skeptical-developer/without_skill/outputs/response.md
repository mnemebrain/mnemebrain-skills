# Why mnemebrain-lite Instead of a Python Dict for Agent Memory

Fair question. A dict works. It is simple, fast, and everyone knows it. But it silently breaks in ways you will not notice until your agent starts giving bad answers. Let me walk through the concrete problems and what mnemebrain-lite does differently.

---

## The Problems with a Plain Dict

Here is what a typical LangChain dict-memory setup looks like:

```python
memory = {}

# User says "no meat please" in message 12
memory["diet"] = "vegetarian"

# 200 messages later, user orders a steak
memory["diet"] = "omnivore"  # The old value is gone forever
```

This has five structural problems that mnemebrain-lite solves:

### 1. Last-Write-Wins Destroys Information

With a dict, every update is a destructive overwrite. You had evidence the user is vegetarian. Then you got evidence they eat meat. The dict says "omnivore" and the vegetarian evidence vanishes.

mnemebrain-lite uses an **append-only evidence ledger**. Both pieces of evidence are preserved. The system computes a truth state from all evidence using four-valued logic (Belnap):

- **TRUE** -- enough supporting evidence, not enough attacking
- **FALSE** -- enough attacking evidence, not enough supporting
- **BOTH** -- significant evidence on both sides (explicit contradiction)
- **NEITHER** -- not enough evidence either way

In the steak example, the system would return `BOTH` -- telling your agent "this is contradictory, you should ask the user." A dict would just say "omnivore" and never flag the conflict.

```python
from mnemebrain_core.memory import BeliefMemory
from mnemebrain_core.providers.base import EvidenceInput

memory = BeliefMemory(db_path="./agent_data")

# First evidence: vegetarian
memory.believe(
    claim="user is vegetarian",
    evidence_items=[EvidenceInput(
        source_ref="msg_12",
        content="They said no meat please",
        polarity="supports",
        weight=0.8,
        reliability=0.9,
    )],
)

# Later evidence: ordered a steak (attacks the belief)
memory.revise(
    belief_id=belief_result.id,
    new_evidence=EvidenceInput(
        source_ref="msg_215",
        content="User ordered a ribeye steak",
        polarity="attacks",
        weight=0.9,
        reliability=0.95,
    ),
)
# truth_state is now BOTH -- the system flags the contradiction
# confidence reflects the balance of evidence
```

### 2. No Provenance or Justification

Ask your dict "why do you think the user is vegetarian?" It cannot answer. It is a bag of strings.

mnemebrain-lite can explain any belief with a full justification chain:

```python
explanation = memory.explain("user is vegetarian")
# Returns:
#   claim: "user is vegetarian"
#   truth_state: BOTH
#   confidence: 0.62
#   supporting: [Evidence(content="They said no meat please", source_ref="msg_12", ...)]
#   attacking:  [Evidence(content="User ordered a ribeye steak", source_ref="msg_215", ...)]
#   expired:    []
```

This is not a nice-to-have. When your agent needs to make a decision, it can look at the evidence chain and weigh it. When you are debugging why your agent gave a bad answer, you can trace exactly which evidence led to which beliefs.

### 3. Old Information Never Fades

In a dict, a preference the user stated six months ago has the same weight as something they said five minutes ago. That is obviously wrong -- people change.

mnemebrain-lite applies **time-decay with configurable half-lives** based on belief type:

| Belief Type   | Half-Life  | Why                                  |
|---------------|------------|--------------------------------------|
| `FACT`        | 365 days   | Facts are durable                    |
| `PREFERENCE`  | 90 days    | Preferences shift over months        |
| `INFERENCE`   | 30 days    | Inferences should be re-evaluated    |
| `PREDICTION`  | 3 days     | Predictions expire fast              |

The decay is applied at compute time via exponential decay on evidence weight:

```
effective_weight = weight * reliability * 0.5^(age_days / halflife_days)
```

This means a user preference from six months ago naturally carries less weight than a fresh statement, without you writing any cleanup code.

### 4. No Retraction or Correction

With a dict, you cannot cleanly retract a piece of information. If evidence turns out to be wrong, what do you do? Delete the key? Set it to None? What if other things depended on it?

mnemebrain-lite has a first-class `retract()` operation:

```python
# That steak order was actually for someone else at the table
results = memory.retract(evidence_id=steak_evidence_id)
# The evidence is marked invalid (not deleted -- audit trail preserved)
# All affected beliefs are automatically recomputed
# truth_state goes back to TRUE
```

Evidence is never deleted, only invalidated. The belief's truth state and confidence are recomputed from the remaining valid evidence. This is the same pattern that real epistemological systems use.

### 5. No Semantic Deduplication

With a dict, "user is vegetarian" and "the user does not eat meat" are two completely different keys. You end up with redundant, contradictory entries scattered across your memory.

mnemebrain-lite uses **embedding similarity** (via sentence-transformers or any custom `EmbeddingProvider`) to merge beliefs that say the same thing differently. When you call `believe()` with a claim that is 92%+ similar to an existing one, the new evidence is added to the existing belief rather than creating a duplicate.

---

## What About Working Memory?

If your agent does multi-step reasoning (tool calls, chain-of-thought across multiple LLM invocations), mnemebrain-lite has a `WorkingMemoryManager` that provides:

- **Frames** with automatic TTL (default 5 minutes) -- no stale context leaking across tasks
- **Belief snapshots** loaded into the frame -- point-in-time views, not mutable references
- **Scratchpad** for intermediate results during multi-step reasoning
- **Commit/abandon** semantics -- decide whether to persist the frame's conclusions back to the belief graph

```python
from mnemebrain_core.working_memory import WorkingMemoryManager

wm = WorkingMemoryManager(memory)
frame = wm.open_frame(query="What should I recommend for dinner?")

# Frame auto-loads relevant beliefs via semantic search
context = wm.get_frame_context(frame.id)
# context.beliefs = [BeliefSnapshot(claim="user is vegetarian", ...)]
# context.conflicts = []  -- or flagged if BOTH-state beliefs exist

# Store intermediate reasoning
wm.write_scratchpad(frame.id, "candidates", ["pasta", "salad", "curry"])

# Commit new beliefs discovered during reasoning
wm.commit_frame(frame.id, new_beliefs=[{
    "claim": "user prefers Italian food",
    "evidence": [{"source_ref": "msg_300", "content": "They chose pasta", "polarity": "supports"}],
}])
```

A dict gives you none of this structure. You end up re-inventing it badly.

---

## The Practical Bottom Line

| Capability                         | Python dict       | mnemebrain-lite                      |
|------------------------------------|-------------------|--------------------------------------|
| Store a fact                       | Yes               | Yes                                  |
| Contradiction detection            | No                | Yes (BOTH state)                     |
| Evidence tracking                  | No                | Append-only ledger                   |
| Explain why a belief is held       | No                | Full justification chain             |
| Retract bad evidence               | Manual            | First-class operation, auto-recompute|
| Time decay                         | No                | Per-belief-type half-lives           |
| Semantic deduplication             | No                | Embedding similarity merge           |
| Persistence                        | No (in-memory)    | Kuzu graph DB (embedded, no server)  |
| Working memory for multi-step      | No                | Frame-based with TTL, commit/abandon |
| Confidence scoring                 | No                | Log-odds with sigmoid                |

The dict is fine for a demo. But the moment your agent needs to handle contradictory information, explain its reasoning, forget stale preferences, or do multi-step reasoning with clean context boundaries, you will be re-implementing pieces of what mnemebrain-lite already provides -- except without the formal epistemological model backing it.

The install is one line:

```bash
pip install mnemebrain-lite
```

And the core API is four operations: `believe()`, `retract()`, `explain()`, `revise()`. That is it. You do not need to learn a framework. You replace your dict with `BeliefMemory` and you get contradiction detection, evidence tracking, time decay, and explainability for free.
