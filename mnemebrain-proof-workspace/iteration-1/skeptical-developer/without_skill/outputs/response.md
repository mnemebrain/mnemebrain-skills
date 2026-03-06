# Why mnemebrain-lite Instead of a Plain Dict for Agent Memory

Fair question. A Python dict works. It gets you started fast. But it silently breaks in ways that matter once your agent handles real conversations. Here is a concrete walkthrough of what you are missing.

---

## The Problem With a Dict

A typical LangChain agent memory dict looks something like this:

```python
memory = {
    "user_is_vegetarian": True,
    "favorite_color": "blue",
    "wants_to_visit_japan": True,
}
```

This works until it does not. Here are five specific failure modes a dict cannot handle.

---

### 1. Contradictory Information

A user says "I'm vegetarian" in message 5, then orders a steak in message 40. With a dict:

```python
# Message 5
memory["user_is_vegetarian"] = True

# Message 40 -- overwrites silently
memory["user_is_vegetarian"] = False
```

The old information is gone. You cannot explain the contradiction. You cannot ask the user about it. You just silently flipped a bit.

**mnemebrain-lite** uses Belnap's four-valued logic. When supporting AND attacking evidence both exceed the threshold, the belief enters a `BOTH` (contradiction) state. Your agent can detect this and ask: "You mentioned being vegetarian earlier, but you just ordered a steak -- which is accurate?"

```python
from mnemebrain_core.memory import BeliefMemory
from mnemebrain_core.providers.base import EvidenceInput

mem = BeliefMemory(db_path="./agent_data")

# Message 5
mem.believe(
    claim="user is vegetarian",
    evidence_items=[EvidenceInput(
        source_ref="msg_5",
        content="User said: I'm vegetarian",
        polarity="supports",
        weight=0.8,
        reliability=0.9,
    )],
    belief_type="preference",
)

# Message 40
mem.revise(
    belief_id=belief_result.id,
    new_evidence=EvidenceInput(
        source_ref="msg_40",
        content="User ordered a steak",
        polarity="attacks",
        weight=0.85,
        reliability=0.9,
    ),
)
# truth_state is now "both" -- explicit contradiction, not silent overwrite
```

---

### 2. No Provenance -- "Why Does My Agent Believe This?"

With a dict, there is no trail. You cannot answer "where did this come from?" or "what evidence supports this?"

```python
# Dict tells you nothing about *why*
memory["user_is_vegetarian"]  # True. Based on what? When? From whom?
```

mnemebrain-lite keeps an append-only evidence ledger. Every belief carries its full justification chain:

```python
explanation = mem.explain("user is vegetarian")
# Returns:
#   claim: "user is vegetarian"
#   truth_state: "both"
#   confidence: 0.55
#   supporting: [Evidence(source_ref="msg_5", content="User said: I'm vegetarian", ...)]
#   attacking:  [Evidence(source_ref="msg_40", content="User ordered a steak", ...)]
#   expired:    []
```

Your agent can cite its sources. Your debugging becomes tractable. Auditors can inspect the chain.

---

### 3. No Decay -- Stale Information Treated as Current

A dict has no concept of time. A prediction from three months ago has the same weight as a fact confirmed yesterday.

```python
# Set in January
memory["stock_will_rise"] = True

# Still "True" in April -- but this was a 3-day prediction
```

mnemebrain-lite applies exponential time decay based on belief type:

| Belief Type  | Half-Life |
|-------------|-----------|
| `fact`       | 365 days  |
| `preference` | 90 days   |
| `inference`  | 30 days   |
| `prediction` | 3 days    |

A prediction's evidence weight halves every 3 days. After a month it is effectively zero. A fact stays strong for a year. This happens automatically at query time -- no cron jobs, no manual cleanup.

---

### 4. No Retraction -- You Cannot Undo Cleanly

With a dict, "undoing" means deleting a key or flipping a value. But what if multiple beliefs depended on the same piece of evidence?

```python
# Oops, that source was unreliable
del memory["user_is_vegetarian"]  # Blunt instrument. What else was affected?
```

mnemebrain-lite lets you retract a specific piece of evidence by its ID. It then automatically recomputes the truth state and confidence of every belief that referenced it:

```python
results = mem.retract(evidence_id=unreliable_evidence_uuid)
# Returns all affected beliefs with their new truth states
# Other beliefs using different evidence are untouched
```

Evidence is never deleted from the ledger -- it is marked invalid. The audit trail is preserved.

---

### 5. No Deduplication -- Redundant Beliefs Pile Up

With a dict you need to manually choose keys, and "user is vegetarian" vs "the user doesn't eat meat" are completely unrelated strings.

```python
memory["user_is_vegetarian"] = True
memory["user_doesnt_eat_meat"] = True  # Duplicate, but dict doesn't know
```

mnemebrain-lite uses embedding similarity (cosine >= 0.92) to automatically merge evidence into existing beliefs when the claims are semantically equivalent. "User is vegetarian" and "the user doesn't eat meat" collapse into one belief with combined evidence.

---

## What You Are Actually Getting

| Capability | `dict` | `mnemebrain-lite` |
|---|---|---|
| Store a fact | Yes | Yes |
| Contradiction detection | No | Yes (`BOTH` state) |
| Evidence provenance | No | Yes (append-only ledger) |
| Time decay | No | Yes (per belief type) |
| Clean retraction with cascading recomputation | No | Yes |
| Semantic deduplication | No | Yes (embedding similarity) |
| Explainability ("why does the agent believe X?") | No | Yes (`explain()`) |
| Confidence ranking | No | Yes (log-odds sigmoid) |
| Graph persistence across restarts | No | Yes (Kuzu embedded DB) |
| REST API for multi-agent access | No | Yes (FastAPI) |

---

## Integration Cost

It is a drop-in. If you are already using LangChain, the integration is a few lines:

```python
from mnemebrain_core.memory import BeliefMemory
from mnemebrain_core.providers.base import EvidenceInput

# Replace this:
memory = {}

# With this:
memory = BeliefMemory(db_path="./my_agent_data")
```

Install:

```bash
pip install mnemebrain-lite
```

The four operations -- `believe()`, `retract()`, `explain()`, `revise()` -- cover the full lifecycle of agent knowledge. The REST API at `localhost:8000` lets multiple agents share the same belief store if needed.

---

## The Bottom Line

A dict is a flat key-value store with no semantics. It cannot tell you *why* something is true, *when* it stopped being true, or *whether it contradicts something else*. For a demo or prototype, that is fine. For an agent that needs to reason about what it knows -- handle contradictions, cite evidence, let stale predictions fade, retract cleanly -- you need structured belief management. That is what mnemebrain-lite provides.

Your coworker is right.
