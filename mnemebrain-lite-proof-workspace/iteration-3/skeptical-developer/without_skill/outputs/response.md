# Why mnemebrain-lite Instead of a Python Dict for Agent Memory

Fair question. A dict works. It is fast, simple, and everyone understands it. But it silently breaks in ways that get worse as your agent gets more capable. Here is what you are missing, grounded in what mnemebrain-lite actually does (I read the source).

---

## Problem 1: Your dict stores facts. Agents need beliefs.

With a dict, you write something like:

```python
memory = {}
memory["user_diet"] = "vegetarian"
```

Later your agent hears "I had a steak last night." Now what? You overwrite:

```python
memory["user_diet"] = "not vegetarian"
```

The old fact is gone. There is no record it ever existed. No conflict. No nuance.

mnemebrain-lite stores **beliefs**, not strings. A belief carries a `TruthState` from Belnap's four-valued logic:

| State | Meaning |
|---|---|
| `TRUE` | Sufficient supporting evidence, no significant attack |
| `FALSE` | Sufficient attacking evidence, no significant support |
| `BOTH` | Contradictory -- both support AND attack are significant |
| `NEITHER` | Not enough evidence either way |

When your agent hears "I had a steak last night" after previously recording "user is vegetarian," the belief enters the `BOTH` state. The contradiction is **explicit and queryable**, not silently overwritten.

```python
from mnemebrain_core.memory import BeliefMemory
from mnemebrain_core.providers.base import EvidenceInput

memory = BeliefMemory(db_path="./agent_data")

# First interaction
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

# Later, contradicting evidence
memory.revise(
    belief_id=belief_result.id,
    new_evidence=EvidenceInput(
        source_ref="msg_47",
        content="I had a steak last night",
        polarity="attacks",
        weight=0.85,
        reliability=0.9,
    ),
)
# truth_state is now BOTH -- the system knows there is a contradiction
```

Your dict cannot represent "I have conflicting information about this." mnemebrain-lite makes that a first-class concept.

---

## Problem 2: No provenance, no retraction

With a dict, when you set `memory["user_diet"] = "vegetarian"`, you cannot answer:

- **Why** do we believe this?
- **When** did we learn it?
- **How reliable** was the source?
- Can we **undo** just one piece of evidence without losing everything?

mnemebrain-lite maintains an **append-only evidence ledger**. Every piece of evidence is a separate record with `source_ref`, `content`, `polarity`, `weight`, `reliability`, and a `timestamp`. Evidence is never deleted, only invalidated.

```python
# Retract a single piece of evidence
memory.retract(evidence_id=some_uuid)
# All beliefs that depended on that evidence are automatically recomputed
```

If a source turns out to be unreliable, you retract its evidence. The system recomputes truth states and confidence for every affected belief. With a dict, you would have to figure out which keys that source touched and manually decide what they should revert to. That is brittle and error-prone.

---

## Problem 3: No time decay

Knowledge goes stale. A user preference from six months ago is less reliable than one from yesterday. A prediction from last week is probably irrelevant now.

Your dict treats `memory["weather_forecast"] = "sunny tomorrow"` the same whether it was written five minutes ago or five months ago. You would need to build your own TTL/expiry system.

mnemebrain-lite applies **automatic exponential time decay** based on belief type:

| BeliefType | Half-life |
|---|---|
| `FACT` | 365 days |
| `PREFERENCE` | 90 days |
| `INFERENCE` | 30 days |
| `PREDICTION` | 3 days |

Evidence weight decays at compute time, not write time. A three-day-old prediction is automatically worth half as much. This means old predictions naturally fade to `NEITHER` state without anyone cleaning them up.

---

## Problem 4: No explainability

When your agent makes a decision based on `memory["user_diet"]`, can it explain *why* it believes what it believes? With a dict, no. The value is just a string.

mnemebrain-lite has an `explain()` operation that returns the full justification chain:

```python
explanation = memory.explain("user is vegetarian")
# Returns:
#   claim: "user is vegetarian"
#   truth_state: BOTH
#   confidence: 0.52
#   supporting: [Evidence(content="They said no meat please", ...)]
#   attacking: [Evidence(content="I had a steak last night", ...)]
#   expired: []
```

This is the difference between an agent that says "I think you are vegetarian" and one that says "I have conflicting information -- you said no meat in message 12, but mentioned steak in message 47. Can you clarify?"

---

## Problem 5: No semantic deduplication

With a dict, you store whatever keys you pick. If one part of your agent writes `memory["user_diet"]` and another writes `memory["dietary_preference"]`, you have a silent duplicate. You can try to normalize keys, but that is a losing battle as the agent gets more complex.

mnemebrain-lite uses **embedding-based similarity** (cosine similarity at 0.92 threshold) to detect when a new belief is semantically equivalent to an existing one. If you call `believe("user is vegetarian")` and there is already a belief for "the user follows a vegetarian diet", it merges them instead of creating a duplicate.

---

## Problem 6: No working memory for multi-step reasoning

Your dict is a flat global namespace. If your agent is working through a multi-step reasoning task, there is no concept of "the beliefs relevant to this specific reasoning chain."

mnemebrain-lite provides a `WorkingMemoryManager` with scoped frames:

```python
from mnemebrain_core.working_memory import WorkingMemoryManager

wm = WorkingMemoryManager(memory)
frame = wm.open_frame(
    query="plan dinner for the user",
    ttl_seconds=300,
)

# Frame auto-loads relevant beliefs via semantic search
context = wm.get_frame_context(frame.id)
# context.beliefs = [snapshots of relevant beliefs]
# context.conflicts = [beliefs in BOTH state]

# Scratchpad for intermediate reasoning
wm.write_scratchpad(frame.id, "candidate_recipes", ["pasta primavera", "veggie stir fry"])

# Commit results back to the belief graph
wm.commit_frame(frame.id, new_beliefs=[{
    "claim": "user prefers Italian food for dinner",
    "evidence": [{"source_ref": "reasoning_chain_1", "content": "chose pasta", "polarity": "supports"}],
}])
```

Frames have TTLs, automatic expiry, garbage collection, and clean separation between active reasoning state and long-term beliefs. A dict gives you none of this.

---

## Problem 7: Persistence and graph structure

Your dict lives in memory. Process dies, memory is gone. You could serialize it to JSON, but then you lose concurrent access, corruption safety, and queryability.

mnemebrain-lite uses **Kuzu**, an embedded graph database. Beliefs and evidence are stored as graph nodes with `HAS_EVIDENCE` relationships. This gives you:

- Persistent storage that survives process restarts
- Graph traversal (find all beliefs affected by a piece of evidence)
- No external database server to manage (it is embedded, like SQLite)

---

## The honest trade-off

A dict is zero dependencies, zero learning curve, and zero overhead. If your agent is a simple single-turn chatbot that does not need to reason about conflicting information, track provenance, or explain its beliefs, a dict is fine.

But if your agent:
- Operates across many interactions over time
- Needs to handle contradictions gracefully instead of silent overwrites
- Should be able to explain why it believes something
- Works with information that has different shelf lives
- Needs to do multi-step reasoning with scoped context

Then you are going to end up rebuilding pieces of what mnemebrain-lite already provides. The question is whether you want to build and maintain that yourself, or use a library purpose-built for it.

```bash
pip install mnemebrain-lite
```

It is MIT licensed, pure Python, and the core has three lightweight dependencies (Pydantic, Kuzu, NumPy). Embeddings are optional.
