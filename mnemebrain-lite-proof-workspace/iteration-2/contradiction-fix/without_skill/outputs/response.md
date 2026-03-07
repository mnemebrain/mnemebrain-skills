# How MnemeBrain Lite Fixes Contradictory Agent Memory

## The Problem

Traditional agent memory systems use simple key-value stores. When a user says "I'm vegetarian" and later mentions eating steak, the system either:

1. **Overwrites** the old value, silently losing the vegetarian fact, or
2. **Keeps both** with no awareness that they conflict, leading the agent to give contradictory answers depending on which value it retrieves.

Neither approach models what actually happened: the user's dietary identity is now genuinely uncertain, and the agent should know that.

## How MnemeBrain Lite Solves This

MnemeBrain Lite replaces key-value memory with a **belief system backed by an evidence ledger and four-valued logic**. Here is exactly how it handles the vegetarian/steak scenario, grounded in the actual codebase.

### 1. Beliefs Are Not Values -- They Carry an Evidence Ledger

In mnemebrain-lite, "user is vegetarian" is not a string stored under a key. It is a `Belief` object (`src/mnemebrain_core/models.py`) with an **append-only list of `Evidence`** items. Each piece of evidence has:

- **`polarity`**: either `supports` or `attacks` the belief
- **`weight`** and **`reliability`**: how strong and trustworthy this evidence is
- **`timestamp`**: when it was recorded (used for time decay)
- **`source_ref`**: traceability back to the original message

When the user says "no meat please," the agent calls `believe()` with supporting evidence. When the user later mentions eating steak, the agent calls `revise()` to add **attacking evidence** to the same belief. Nothing is overwritten. Both pieces of evidence coexist in the ledger.

### 2. Four-Valued Truth (Belnap Logic) Detects Contradictions Explicitly

The engine (`src/mnemebrain_core/engine.py`, `compute_truth_state()`) computes a `TruthState` from the evidence ledger using Belnap's four-valued logic:

| TruthState | Meaning |
|------------|---------|
| `TRUE` | Sufficient supporting evidence, insufficient attack |
| `FALSE` | Sufficient attacking evidence, insufficient support |
| **`BOTH`** | **Sufficient support AND sufficient attack -- explicit contradiction** |
| `NEITHER` | Not enough evidence either way |

In the vegetarian/steak example, after both pieces of evidence are recorded, `compute_truth_state()` sees that the supporting weight (vegetarian claim) exceeds the `SUPPORT_THRESHOLD` of 0.3, and the attacking weight (steak mention) exceeds the `ATTACK_THRESHOLD` of 0.3. The result: `TruthState.BOTH`.

This is the critical difference. The system does not silently pick one answer. It **knows it has a contradiction** and marks it as such. The `BeliefResult` returned from `believe()` or `revise()` includes a `conflict: bool` field that is `True` whenever `truth_state == BOTH`.

### 3. The Agent Can Query and React to Contradictions

When the agent later queries memory, it can use `explain()` to get the full justification chain for "user is vegetarian":

- **Supporting evidence**: "They said no meat please" (from msg_12)
- **Attacking evidence**: "Mentioned eating steak" (from msg_50)
- **Truth state**: `BOTH`
- **Confidence**: a numerical score reflecting the tension

The agent now has the information it needs to ask the user for clarification rather than giving a contradictory answer.

### 4. Conflict Policies Control How Contradictions Surface

The `ConflictPolicy` enum (`src/mnemebrain_core/models.py`) and `apply_conflict_policy()` function (`src/mnemebrain_core/engine.py`) let the consuming agent decide how to handle `BOTH`-state beliefs at query time:

- **`SURFACE`** (default): Return contradicted beliefs so the agent can address them
- **`CONSERVATIVE`**: Filter out `BOTH`-state beliefs entirely -- the agent only uses beliefs it is confident about
- **`OPTIMISTIC`**: Return everything, trusting the agent to handle conflicts

### 5. Time Decay Naturally Resolves Stale Contradictions

Evidence weight decays over time based on belief type (`effective_weight()` in `engine.py`). A `PREFERENCE` belief like dietary choice has a 90-day half-life. If the "vegetarian" evidence is 6 months old but the "steak" evidence is from yesterday, the steak evidence will have much higher effective weight, and the truth state may naturally shift from `BOTH` to `FALSE` as the old evidence decays below threshold.

This models real human behavior: people change their preferences, and older signals should count less.

### 6. Retraction Provides Surgical Correction

If the steak mention turns out to be a misunderstanding (e.g., the user was ordering for someone else), the agent can call `retract()` with the specific evidence ID. This marks that evidence as `valid = False` without deleting it, recomputes the truth state, and the belief returns to `TRUE`. The retracted evidence is preserved in the ledger for auditability -- it shows up in `explain()` under the `expired` list.

## Concrete Walkthrough

```python
from mnemebrain_core.memory import BeliefMemory
from mnemebrain_core.providers.base import EvidenceInput

memory = BeliefMemory(db_path="./agent_memory")

# Step 1: User says "I'm vegetarian"
result = memory.believe(
    claim="user is vegetarian",
    evidence_items=[EvidenceInput(
        source_ref="msg_12",
        content="User said: I'm vegetarian",
        polarity="supports",
        weight=0.9,
        reliability=0.95,
    )],
    belief_type="preference",
)
# result.truth_state = TRUE, result.conflict = False

# Step 2: User mentions eating steak
result = memory.revise(
    belief_id=result.id,
    new_evidence=EvidenceInput(
        source_ref="msg_50",
        content="User mentioned eating steak for dinner",
        polarity="attacks",
        weight=0.8,
        reliability=0.85,
    ),
)
# result.truth_state = BOTH, result.conflict = True

# Step 3: Agent queries memory before responding
explanation = memory.explain("user is vegetarian")
# explanation.truth_state = BOTH
# explanation.supporting = [Evidence("User said: I'm vegetarian")]
# explanation.attacking = [Evidence("User mentioned eating steak")]

# The agent now knows to ask: "I noticed you mentioned being
# vegetarian earlier but also eating steak -- could you clarify?"
```

## Summary

| Traditional Memory | MnemeBrain Lite |
|--------------------|-----------------|
| Overwrites old value | Appends evidence to ledger |
| No conflict awareness | Explicit `BOTH` truth state |
| Agent gives contradictory answers | Agent knows to ask for clarification |
| No provenance | Every evidence item is traceable and timestamped |
| All information weighted equally | Time decay, reliability, and weight differentiate evidence |
| No undo mechanism | Surgical retraction with full audit trail |

The fundamental shift is from **storing answers** to **storing beliefs with evidence**. When evidence conflicts, the system does not hide it -- it surfaces the contradiction as a first-class concept that the agent can reason about and act on.
