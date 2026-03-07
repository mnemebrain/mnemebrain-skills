# Why mnemebrain-lite Over a Plain Dict for Agent Memory

Fair question. A Python dict works. It is fast, it is simple, and for a weekend prototype it is perfectly fine. But the moment your agent needs to handle contradictory information, explain its reasoning, or operate over more than a single conversation turn, a flat dict starts failing in ways that are subtle and hard to debug. Here is a concrete walkthrough of what you are missing.

---

## The dict approach and where it breaks

A typical LangChain dict-memory setup looks something like this:

```python
memory = {}

def remember(key, value):
    memory[key] = value

def recall(key):
    return memory.get(key)
```

Or maybe you are more sophisticated and append to lists:

```python
memory = {"preferences": [], "facts": []}

def remember(category, item):
    memory[category].append(item)
```

This works until it does not. Here are five real scenarios where it falls apart.

---

### 1. Contradictory information silently overwrites or coexists

Your agent learns "the user is vegetarian" on turn 3. On turn 47, the user says "I had a great steak last night." With a dict:

```python
memory["diet"] = "vegetarian"   # turn 3
memory["diet"] = "eats steak"   # turn 47 -- silently overwrites
```

Or if you append to a list, you now have both entries sitting there with no indication that they conflict. Your agent hallucinates a recommendation for a steakhouse to a vegetarian, or vice versa, depending on which entry it reads first.

**mnemebrain-lite** uses Belnap four-valued logic. When evidence both supports and attacks a belief, the truth state becomes `BOTH` -- an explicit contradiction. Your agent can detect this and ask the user to clarify instead of silently guessing:

```python
from mnemebrain_core.memory import BeliefMemory
from mnemebrain_core.providers.base import EvidenceInput

memory = BeliefMemory(db_path="./agent_brain")

# Turn 3
memory.believe(
    claim="user is vegetarian",
    evidence_items=[EvidenceInput(
        source_ref="msg_3",
        content="They said no meat please",
        polarity="supports",
        weight=0.8,
        reliability=0.9,
    )],
)

# Turn 47
memory.revise(
    belief_id=belief_id,
    new_evidence=EvidenceInput(
        source_ref="msg_47",
        content="User said they had steak last night",
        polarity="attacks",
        weight=0.85,
        reliability=0.9,
    ),
)
# truth_state is now BOTH -- the system flags the contradiction explicitly
```

A dict cannot represent "I have evidence for and against this claim." mnemebrain-lite can.

---

### 2. No provenance -- you cannot explain why the agent believes something

With a dict, if someone asks "why does the agent think I like Thai food?", you have no answer. The value is just sitting there with no record of where it came from, when it was recorded, or how strong the evidence was.

mnemebrain-lite's `explain()` operation returns the full justification chain:

```python
explanation = memory.explain("user likes Thai food")
# Returns:
#   claim: "user likes Thai food"
#   truth_state: TRUE
#   confidence: 0.82
#   supporting: [Evidence(source_ref="msg_12", content="User ordered pad thai twice")]
#   attacking: []
#   expired: [Evidence(source_ref="msg_2", content="Old preference from 6 months ago")]
```

Every belief carries its evidence ledger. Supporting evidence, attacking evidence, and expired evidence are all tracked. This is not just nice-to-have -- it is essential for debugging agent behavior in production.

---

### 3. No time decay -- stale information persists forever

A dict has no concept of time. Something you stored six months ago has the same weight as something stored five minutes ago. This is wrong for most real-world use cases.

mnemebrain-lite applies exponential time decay based on belief type:

| Belief Type  | Half-life  | Why                                          |
|-------------|------------|----------------------------------------------|
| FACT        | 365 days   | "Paris is the capital of France" decays slowly |
| PREFERENCE  | 90 days    | Tastes change                                |
| INFERENCE   | 30 days    | Conclusions from partial data age fast       |
| PREDICTION  | 3 days     | "It will rain tomorrow" is stale by next week |

Evidence weight is decayed at query time using the formula `weight * reliability * 0.5^(age_days / halflife_days)`. Old predictions automatically lose influence without you writing any cleanup code.

---

### 4. No semantic deduplication -- your dict accumulates garbage

With a dict or list, there is nothing stopping you from storing:

```python
memory["facts"].append("user is vegetarian")
memory["facts"].append("the user doesn't eat meat")
memory["facts"].append("user prefers vegetarian options")
```

Three entries, same belief, wasted tokens when you inject this into your LLM prompt.

mnemebrain-lite uses embedding similarity (cosine similarity with a 0.92 threshold) to detect duplicates. When you call `believe()` with a claim that is semantically similar to an existing one, it merges the evidence into the existing belief rather than creating a duplicate. One belief, multiple pieces of evidence, clean context window.

---

### 5. No structured retraction -- you cannot cleanly undo

With a dict, retracting information means manually finding and deleting keys. If one piece of evidence supported multiple conclusions, you have to track those dependencies yourself. You will get it wrong.

mnemebrain-lite's `retract()` operation marks evidence as invalid (never deletes -- the ledger is append-only) and automatically recomputes the truth state and confidence of every affected belief:

```python
# One line: invalidate the evidence and cascade the recomputation
results = memory.retract(evidence_id=some_uuid)
# Returns the updated beliefs with recalculated truth states
```

---

## The deeper architectural gap: working memory

Beyond basic storage, mnemebrain-lite includes a `WorkingMemoryManager` for multi-step reasoning. This gives your agent:

- **Frames** with TTLs that auto-expire, so stale reasoning contexts do not pollute future decisions
- **Belief snapshots** loaded into the active frame, giving the agent a consistent view during a reasoning episode
- **A scratchpad** for intermediate results during multi-step chains
- **Commit/abandon semantics** -- the agent can reason speculatively, then either commit new beliefs back to the graph or discard the frame

```python
from mnemebrain_core.working_memory import WorkingMemoryManager

wm = WorkingMemoryManager(memory)
frame = wm.open_frame(query="plan dinner for user", ttl_seconds=300)

# Frame auto-loads relevant beliefs from the graph
context = wm.get_frame_context(frame.id)
# context.beliefs = [BeliefSnapshot(claim="user is vegetarian", confidence=0.82, ...)]
# context.conflicts = []  -- or flagged contradictions if any

# Agent reasons, stores intermediate results
wm.write_scratchpad(frame.id, "candidate_restaurants", ["Green Leaf", "Veggie Grill"])

# Commit new beliefs back to the graph, or abandon
wm.commit_frame(frame.id, new_beliefs=[...])
```

A dict gives you none of this. You would have to build it yourself, and you would be building a worse version of what mnemebrain-lite already provides.

---

## Side-by-side summary

| Capability                        | Python dict          | mnemebrain-lite                          |
|----------------------------------|---------------------|------------------------------------------|
| Store key-value pairs            | Yes                 | Yes (beliefs with structured evidence)   |
| Handle contradictions            | No (silent overwrite or coexistence) | Yes (Belnap BOTH state, explicit flag) |
| Explain why agent believes X     | No                  | Yes (full evidence chain via `explain()`) |
| Time decay of stale info         | No                  | Yes (per-type exponential decay)         |
| Semantic deduplication           | No                  | Yes (embedding similarity merge)         |
| Retract with cascade             | No (manual deletion)| Yes (invalidate + recompute)             |
| Confidence scoring               | No                  | Yes (log-odds sigmoid from evidence)     |
| Persistence across restarts      | No (unless you serialize) | Yes (Kuzu graph DB)               |
| Working memory for reasoning     | No                  | Yes (frames, snapshots, scratchpad)      |
| Multi-agent provenance           | No                  | Yes (`source_agent` on beliefs)          |

---

## The bottom line

A dict is a data structure. mnemebrain-lite is an epistemology for your agent. It answers questions a dict cannot: "How confident am I in this?" "Where did I learn this?" "Does this contradict something else I know?" "Is this information still relevant?"

If your agent never contradicts itself, never needs to explain its reasoning, never deals with stale information, and never runs more than one conversation turn -- keep the dict. Otherwise, your coworker is right.

```bash
pip install mnemebrain-lite
```
