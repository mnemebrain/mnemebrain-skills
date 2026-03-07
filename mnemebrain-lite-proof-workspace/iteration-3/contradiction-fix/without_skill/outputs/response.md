# How MnemeBrain Lite Fixes the Contradiction Overwrite Problem

## The Problem

In a typical agent memory system, user facts are stored as simple key-value pairs:

```
diet: vegetarian
```

When the user later mentions eating steak, the system either:

1. **Overwrites silently** -- `diet: steak-eater` -- erasing the vegetarian claim entirely, or
2. **Keeps only the latest** -- the agent now confidently tells the user "you eat steak" with no awareness that this contradicts earlier information.

Either way, the agent gives contradictory answers across conversations because it has no model of *conflict*. The old value is gone. There is nothing to reconcile.

## How MnemeBrain Lite Solves This

MnemeBrain Lite replaces flat key-value storage with a **belief graph** backed by an append-only evidence ledger and Belnap's four-valued logic. The architecture has several specific mechanisms that directly address the contradiction problem.

### 1. Beliefs Are Not Values -- They Carry an Evidence Ledger

When the user says "no meat please," MnemeBrain does not store `diet = vegetarian`. It creates a **belief** ("user is vegetarian") and attaches an **evidence** record to it:

```python
memory.believe(
    claim="user is vegetarian",
    evidence_items=[EvidenceInput(
        source_ref="msg_12",
        content="They said no meat please",
        polarity="supports",   # This evidence SUPPORTS the claim
        weight=0.8,
        reliability=0.9,
    )],
    belief_type=BeliefType.PREFERENCE,
)
```

The evidence is append-only. It is never deleted, only potentially invalidated. This means historical context is always preserved.

### 2. Contradictory Evidence Produces an Explicit BOTH State

When the user later mentions eating steak, MnemeBrain does not overwrite the belief. Instead, it adds *attacking* evidence to the same belief (matched via embedding similarity at a 0.92 threshold):

```python
memory.revise(
    belief_id=vegetarian_belief_id,
    new_evidence=EvidenceInput(
        source_ref="msg_50",
        content="user ordered a ribeye steak",
        polarity="attacks",    # This evidence ATTACKS the claim
        weight=0.85,
        reliability=0.9,
    ),
)
```

The engine then recomputes the belief's truth state using `compute_truth_state()`. This function sums the effective weights of all supporting evidence and all attacking evidence. When both sides exceed the threshold (0.3 by default), the belief enters `TruthState.BOTH` -- an **explicit contradiction state**:

```python
# From engine.py -- the core logic
def compute_truth_state(evidence, belief_type):
    support = sum(effective_weight(e, belief_type) for e in evidence if e.polarity == SUPPORTS)
    attack  = sum(effective_weight(e, belief_type) for e in evidence if e.polarity == ATTACKS)

    has_support = support >= SUPPORT_THRESHOLD
    has_attack  = attack  >= ATTACK_THRESHOLD

    if has_support and has_attack:
        return TruthState.BOTH       # Contradiction is a first-class state
    if has_support:
        return TruthState.TRUE
    if has_attack:
        return TruthState.FALSE
    return TruthState.NEITHER
```

This is Belnap's four-valued logic. Unlike Boolean true/false, it has four states:
- **TRUE** -- sufficient supporting evidence, no significant attack
- **FALSE** -- sufficient attacking evidence, no significant support
- **BOTH** -- significant evidence on both sides (contradiction detected)
- **NEITHER** -- insufficient evidence in either direction

The key insight: **contradiction is not an error -- it is a computable state**. The system does not panic, overwrite, or ignore. It labels the situation accurately.

### 3. The Agent Can Query and React to Contradictions

Once a belief is in the BOTH state, the agent has multiple ways to handle it:

**Conflict policies at query time.** When searching beliefs, the agent can choose how to handle contradictions via `ConflictPolicy`:
- `SURFACE` -- return contradictory beliefs so the agent can ask the user to clarify
- `CONSERVATIVE` -- filter out contradictory beliefs to avoid giving wrong answers

**Full explanation chains.** The `explain()` operation returns the complete justification for any belief, broken down into supporting evidence, attacking evidence, and expired evidence. The agent can present this to the user:

> "You mentioned being vegetarian (msg_12), but you also ordered a ribeye (msg_50). Can you clarify your current dietary preferences?"

**Working memory surfaces conflicts automatically.** When the `WorkingMemoryManager` opens a frame for multi-step reasoning, it loads relevant beliefs and explicitly tracks which ones are in conflict via the `FrameContext.conflicts` list. The agent sees these conflicts before generating a response.

### 4. Time Decay Resolves Stale Contradictions Naturally

Evidence weight decays over time based on belief type. For preferences (like dietary choices), the half-life is 90 days. This means if the user said "vegetarian" 6 months ago but ordered steak yesterday, the steak evidence will have much higher effective weight:

```python
def effective_weight(evidence, belief_type):
    halflife_days = DECAY_HALFLIFE[belief_type]  # 90 days for PREFERENCE
    age_days = (now - evidence.timestamp).total_seconds() / 86400.0
    decay = 0.5 ** (age_days / halflife_days)
    return evidence.weight * evidence.reliability * decay
```

After enough time, the old "vegetarian" evidence decays below the support threshold, and the belief naturally shifts from BOTH to FALSE (or the agent can retract the outdated evidence explicitly).

### 5. Retraction Without Deletion

If the user explicitly clarifies ("I used to be vegetarian but I eat meat now"), the agent can retract the old evidence:

```python
memory.retract(evidence_id=vegetarian_evidence_uuid)
```

This marks the evidence as `valid = False`. It is never deleted from the ledger -- the system maintains full provenance. The belief is then recomputed with only the remaining valid evidence, and the truth state updates accordingly (likely shifting from BOTH to FALSE).

## Summary: Why This Matters

| Flat Key-Value Memory | MnemeBrain Lite |
|---|---|
| `diet = vegetarian` then `diet = steak-eater` | Belief "user is vegetarian" with supporting AND attacking evidence |
| Old value silently lost | Append-only ledger preserves all evidence |
| No concept of conflict | `TruthState.BOTH` explicitly represents contradiction |
| Agent gives contradictory answers | Agent detects contradiction and can ask for clarification |
| No temporal reasoning | Time decay naturally weakens stale evidence |
| No audit trail | `explain()` returns full justification chain |

The fundamental difference: MnemeBrain Lite treats memory as a **belief revision problem**, not a storage problem. When contradictory information arrives, the system does not choose sides or silently overwrite. It records both pieces of evidence, computes the resulting truth state, and gives the agent the tools to handle the conflict intelligently -- whether that means asking the user, applying a policy, or letting time decay resolve it.
