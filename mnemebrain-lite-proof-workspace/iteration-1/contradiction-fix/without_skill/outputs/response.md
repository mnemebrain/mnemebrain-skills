# How MnemeBrain Lite Fixes the Contradiction Overwrite Problem

## The Problem

In typical agent memory systems, user facts are stored as key-value pairs. When a user says "I'm vegetarian," the system writes `diet = vegetarian`. When the user later mentions eating steak, the system overwrites that to `diet = eats_steak`, and the vegetarian fact is gone forever. The agent has no awareness that a contradiction occurred. It just silently loses information.

This is a fundamental architectural flaw: flat memory treats every new input as the single source of truth, with no capacity to hold, detect, or reason about conflicting information.

## How MnemeBrain Lite Solves This

MnemeBrain Lite replaces key-value storage with a **belief memory system** built on three interlocking mechanisms: an append-only evidence ledger, four-valued truth logic, and time-decayed confidence scoring. Here is how each one applies to the vegetarian/steak scenario.

### 1. Append-Only Evidence Ledger: Nothing Is Ever Overwritten

When the user says "I'm vegetarian," your agent calls `believe()`:

```python
memory.believe(
    claim="user is vegetarian",
    evidence_items=[EvidenceInput(
        source_ref="msg_12",
        content="User said: no meat please",
        polarity="supports",
        weight=0.8,
        reliability=0.9,
    )],
    belief_type="preference",
)
```

This creates a **Belief** node with one piece of **Evidence** in its ledger. The evidence records the source, the content, the polarity (supports), a weight, and a reliability score.

Later, when the user mentions eating steak, your agent calls `believe()` again with attacking evidence. Because the claim "user is vegetarian" already exists (matched via embedding similarity at a 0.92 threshold), MnemeBrain does **not** create a new belief. Instead, it **appends** the new evidence to the existing belief's ledger:

```python
memory.believe(
    claim="user is vegetarian",
    evidence_items=[EvidenceInput(
        source_ref="msg_47",
        content="User mentioned eating steak for dinner",
        polarity="attacks",
        weight=0.7,
        reliability=0.85,
    )],
    belief_type="preference",
)
```

The original "no meat please" evidence is still there. It was never deleted, never overwritten. The belief now has two pieces of evidence: one supporting, one attacking.

### 2. Belnap Four-Valued Truth State: Contradictions Are Explicit

After appending the attacking evidence, MnemeBrain recomputes the belief's `TruthState` using Belnap's four-valued logic:

| TruthState | Meaning |
|---|---|
| `TRUE` | Sufficient supporting evidence, insufficient attacking evidence |
| `FALSE` | Sufficient attacking evidence, insufficient supporting evidence |
| `BOTH` | Sufficient evidence on **both** sides -- an explicit, detected contradiction |
| `NEITHER` | Insufficient evidence in either direction |

In the vegetarian/steak case, both the supporting evidence (weight 0.8 x reliability 0.9 = 0.72) and the attacking evidence (weight 0.7 x reliability 0.85 = 0.595) exceed the system's thresholds (0.3 each). The belief's truth state becomes **`BOTH`** -- the system is explicitly telling your agent: "I have credible evidence for and against this claim."

This is the critical difference. A key-value store cannot represent "I don't know which is true." MnemeBrain can.

### 3. What Your Agent Does With the Contradiction

Once the truth state is `BOTH`, your agent has multiple options depending on the `ConflictPolicy` it uses when querying:

- **`SURFACE`** (default): Return the belief with its `BOTH` state and let the agent decide. The agent can see the contradiction, present both sides to the user, and ask for clarification: "You mentioned being vegetarian earlier, but you also mentioned eating steak. Could you clarify?"

- **`CONSERVATIVE`**: Filter out `BOTH`-state beliefs from results entirely, so the agent never acts on contradicted information.

- **`OPTIMISTIC`**: Return everything, trusting downstream logic to handle it.

Your agent can also call `explain()` to get the full justification chain:

```python
result = memory.explain("user is vegetarian")
# result.truth_state = "both"
# result.supporting = [Evidence("User said: no meat please", ...)]
# result.attacking  = [Evidence("User mentioned eating steak for dinner", ...)]
```

This gives the agent complete transparency into *why* a contradiction exists and what specific evidence created it.

### 4. Time Decay Adds Nuance

Because the belief type is `PREFERENCE`, its evidence has a 90-day half-life. If the vegetarian statement was made 6 months ago and the steak mention was yesterday, the old evidence has decayed significantly. The effective weights shift, and the truth state may resolve to `FALSE` (no longer vegetarian) on its own -- without any explicit overwrite. The system models the intuition that recent preferences matter more than old ones.

### 5. Resolution Through Retraction or Revision

When the user clarifies ("oh, that steak was for my partner"), the agent can resolve the contradiction cleanly:

- **Retract** the steak evidence: `memory.retract(steak_evidence_id)` marks the evidence as invalid and recomputes the belief. Truth state goes back to `TRUE`. The retracted evidence is still in the ledger (audit trail), but it no longer affects computation.

- **Revise** with new clarifying evidence: `memory.revise(belief_id, new_evidence)` adds a third piece of evidence that supports the vegetarian claim, tipping the balance back.

Either way, the full history is preserved. You can always inspect what happened and why.

## Summary

| Flat Key-Value Memory | MnemeBrain Lite |
|---|---|
| Overwrites old value with new value | Appends evidence to an immutable ledger |
| No concept of contradiction | Explicit `BOTH` truth state when evidence conflicts |
| Agent silently gives wrong answers | Agent is told a contradiction exists and can act on it |
| No audit trail | Full provenance: every piece of evidence, its source, weight, and timestamp |
| No temporal reasoning | Time-decayed evidence weights model changing preferences naturally |
| Binary: the fact is either there or not | Four-valued logic: TRUE, FALSE, BOTH, NEITHER |

The core insight is that memory is not a dictionary. It is an evidence-weighted belief graph. MnemeBrain Lite gives your agent the ability to hold uncertain, conflicting, and evolving knowledge -- and to know the difference.
