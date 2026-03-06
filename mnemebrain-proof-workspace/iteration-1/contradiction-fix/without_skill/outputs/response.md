# How MnemeBrain Lite Fixes the Contradiction Overwrite Problem

## The Problem

In a typical agent memory system, user facts are stored as simple key-value pairs:

```
diet: vegetarian
```

When the user later mentions eating steak, the system overwrites:

```
diet: steak-eater    # "vegetarian" is gone forever
```

The agent now has no record the user ever said they were vegetarian. It cannot recognize the contradiction, ask for clarification, or reason about which statement is more reliable. The old value is simply destroyed.

## How MnemeBrain Lite Solves This

MnemeBrain Lite replaces flat key-value storage with a **belief system** built on three architectural pillars that make contradictions visible rather than invisible.

### 1. Append-Only Evidence Ledger (Nothing Is Ever Overwritten)

Every piece of information is stored as an `Evidence` entry attached to a `Belief`. Evidence is **never deleted or overwritten** -- it is only appended. Each evidence entry carries metadata:

- **polarity**: `supports` or `attacks` the belief
- **reliability**: how trustworthy the source is (0.0 to 1.0)
- **weight**: how strongly it bears on the claim (0.0 to 1.0)
- **timestamp**: when the evidence was recorded
- **source_ref**: where it came from (e.g., a specific message ID)

For the vegetarian scenario, the system would hold a belief with claim `"user is vegetarian"` and two evidence entries:

| Evidence | Polarity | Content | Weight |
|----------|----------|---------|--------|
| Evidence 1 | `supports` | "They said no meat please" | 0.8 |
| Evidence 2 | `attacks` | "User mentioned eating steak" | 0.7 |

Both pieces of evidence coexist. Neither destroys the other.

### 2. Four-Valued Truth Logic (Belnap) -- Contradictions Are a First-Class State

Instead of a binary true/false, every belief has a `TruthState` computed from its evidence using Belnap's four-valued logic:

| TruthState | Meaning |
|------------|---------|
| `TRUE` | Sufficient supporting evidence, no significant attack |
| `FALSE` | Sufficient attacking evidence, no significant support |
| **`BOTH`** | **Sufficient evidence on BOTH sides -- explicit contradiction** |
| `NEITHER` | Not enough evidence either way |

When the user says "I'm vegetarian" (supporting evidence) and then mentions eating steak (attacking evidence), the belief's truth state is computed as **`BOTH`** -- not silently overwritten to one or the other. The system explicitly knows there is a contradiction.

The computation happens in the `compute_truth_state()` function in `engine.py`:

```python
if has_support and has_attack:
    return TruthState.BOTH  # Contradiction is surfaced, not hidden
```

### 3. Conflict Policies -- The Agent Can Choose How to Handle Contradictions

When querying beliefs, the agent chooses a `ConflictPolicy`:

- **`SURFACE`**: Return contradicted beliefs as-is, with `BOTH` state visible. The agent (or a downstream LLM) can ask the user for clarification.
- **`CONSERVATIVE`**: Filter out beliefs in `BOTH` state. The agent avoids making claims it cannot back up.
- **`OPTIMISTIC`**: Return all beliefs, trusting that the most recent or highest-weighted evidence is likely correct.

This means the agent can say: *"I have conflicting information -- you mentioned being vegetarian, but you also mentioned eating steak. Can you clarify?"* instead of confidently giving a wrong answer.

### 4. Time Decay -- Preferences Naturally Fade

Evidence weight decays over time based on belief type. Preferences have a 90-day half-life, meaning older dietary statements gradually lose influence compared to newer ones. If the user said "I'm vegetarian" a year ago and mentioned steak yesterday, the system naturally weights the recent evidence more heavily -- but it still retains the historical record and can explain its reasoning.

### 5. Explain and Revise -- Full Audit Trail

The `explain()` operation returns the complete justification chain for any belief: all supporting evidence, all attacking evidence, and all expired evidence. The agent can inspect exactly why it holds a belief and what contradicts it.

The `revise()` operation adds new evidence to an existing belief and recomputes its truth state. The `retract()` operation invalidates specific evidence (marking it invalid, not deleting it) and recomputes.

## Concrete Walkthrough: The Vegetarian Scenario

**Step 1 -- User says "I'm vegetarian":**

```python
memory.believe(
    claim="user is vegetarian",
    evidence_items=[EvidenceInput(
        source_ref="msg_12",
        content="User stated: no meat please",
        polarity="supports",
        weight=0.8,
        reliability=0.9,
    )],
    belief_type=BeliefType.PREFERENCE,
)
# Result: truth_state=TRUE, confidence=0.73, conflict=False
```

**Step 2 -- User mentions eating steak:**

```python
memory.believe(
    claim="user is vegetarian",
    evidence_items=[EvidenceInput(
        source_ref="msg_45",
        content="User said they had a steak dinner last night",
        polarity="attacks",
        weight=0.7,
        reliability=0.85,
    )],
    belief_type=BeliefType.PREFERENCE,
)
# Result: truth_state=BOTH, confidence=0.52, conflict=True
```

The system merges this into the existing belief (via embedding similarity) rather than creating a new one. Both evidence entries now live on the same belief. The truth state flips to `BOTH` and `conflict=True` is returned.

**Step 3 -- Agent queries memory:**

```python
results = memory.search("user dietary preferences", conflict_policy=ConflictPolicy.SURFACE)
# Returns the belief with truth_state=BOTH
# Agent sees the conflict and can ask: "You mentioned being vegetarian,
# but also eating steak -- has your diet changed?"
```

**Step 4 -- User clarifies "I was vegetarian, but I started eating meat again":**

```python
memory.revise(
    belief_id=belief_uuid,
    new_evidence=EvidenceInput(
        source_ref="msg_50",
        content="User confirmed they stopped being vegetarian",
        polarity="attacks",
        weight=0.9,
        reliability=0.95,
    ),
)
# Result: truth_state=FALSE, confidence=0.31, conflict=False
```

The belief now has strong attacking evidence. Truth state moves to `FALSE`. The full history is preserved.

## Summary

| Problem | Traditional Memory | MnemeBrain Lite |
|---------|-------------------|-----------------|
| Conflicting information | Silently overwrites old value | Stores both as evidence; computes `BOTH` state |
| Agent gives contradictory answers | Yes, because it only sees the latest value | No, because conflicts are explicitly flagged |
| Audit trail | None | Full evidence ledger with timestamps and sources |
| Resolving contradictions | Impossible (old data is gone) | Agent can surface conflict, ask user, add clarifying evidence |
| Time-based relevance | Manual expiry or none | Automatic decay based on belief type |

The fundamental shift is from **storage** (key-value, last-write-wins) to **reasoning** (evidence-weighted beliefs with explicit contradiction handling). MnemeBrain Lite does not just remember what the user said -- it maintains a reasoned, auditable, revisable model of what it believes and why.
