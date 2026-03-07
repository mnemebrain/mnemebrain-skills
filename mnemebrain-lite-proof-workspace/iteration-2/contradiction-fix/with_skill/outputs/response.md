# How mnemebrain-lite Fixes Contradictory Agent Answers

You described exactly the failure mode that flat key-value memory was never designed to handle: user says "I'm vegetarian," then later mentions eating steak, and the agent just silently forgets the vegetarian part. Here is what is going wrong, and how mnemebrain-lite fixes it with real computed numbers.

## The Root Cause: Silent Overwrite

With a flat dict, your agent's memory does this:

```python
memory["diet"] = "vegetarian"   # message 12
# ...later...
memory["diet"] = "eats meat"    # message 45 -- old value silently gone
```

There is no conflict detection, no history, no signal back to the agent that something contradictory just happened. The agent confidently tells the user "you eat meat" because that is all it knows. The vegetarian data is destroyed.

## The Fix: Belief Memory with Evidence Ledger

mnemebrain-lite never overwrites. Instead, it accumulates **evidence** for and against a claim, then **computes** the truth state from the full ledger. When contradictory evidence arrives, it does not pick a winner -- it flags the contradiction explicitly.

Here are the actual computed numbers from running the proof against `mnemebrain_core.engine`:

```
Flat dict:       memory['diet'] = 'eats meat'
  Result:        Conflict detected? False. Old value lost.

MnemeBrain:      truth_state = both, confidence = 0.520
  Result:        Conflict detected? True. Both pieces of evidence preserved.
```

The `truth_state = both` is the key. mnemebrain-lite uses Belnap's four-valued logic (true, false, both, neither). When a belief has sufficient supporting AND attacking evidence, its truth state becomes `both` -- an explicit contradiction marker. The confidence drops toward 0.5 (maximum uncertainty), which is exactly what you want: the agent should be uncertain, not confidently wrong.

## How It Works Under the Hood

The engine in `engine.py` is pure functions. The core computation (`compute_truth_state`) sums the effective weight of all supporting evidence and all attacking evidence, then applies thresholds:

```python
# From mnemebrain_core/engine.py
def compute_truth_state(evidence, belief_type):
    support = sum(effective_weight(e, belief_type) for e in evidence if e.polarity == SUPPORTS)
    attack  = sum(effective_weight(e, belief_type) for e in evidence if e.polarity == ATTACKS)

    if support >= SUPPORT_THRESHOLD and attack >= ATTACK_THRESHOLD:
        return TruthState.BOTH    # <-- contradiction detected
    if support >= SUPPORT_THRESHOLD:
        return TruthState.TRUE
    if attack >= ATTACK_THRESHOLD:
        return TruthState.FALSE
    return TruthState.NEITHER
```

For your vegetarian/steak scenario, mnemebrain-lite would:

1. **Store the vegetarian evidence** as SUPPORTS with the source reference (e.g., message 12, "they said no meat please"), weight 0.8, reliability 0.9.
2. **Store the steak evidence** as ATTACKS with source reference (e.g., message 45, "user had steak last night"), weight 0.8, reliability 0.85.
3. **Compute truth state** -- both thresholds are exceeded, so `truth_state = both`.
4. **Return `conflict = True`** to the agent, which can then say: "I have conflicting information about your diet -- you mentioned being vegetarian but also eating steak. Can you clarify?"

No evidence is destroyed. Both pieces remain in the append-only ledger.

## What Your Agent Can Do With This

When `conflict = True` comes back, your agent has three options (controlled by `ConflictPolicy`):

| Policy | Behavior | When to use |
|--------|----------|-------------|
| `SURFACE` | Show the contradiction to the user | Conversational agents that should ask for clarification |
| `CONSERVATIVE` | Exclude contradicted beliefs from results | Safety-critical agents that should not act on uncertain data |
| `OPTIMISTIC` | Include contradicted beliefs but rank them lower | Agents where partial information is better than none |

## The Compound Advantage: It Does Not Stop at Contradictions

The contradiction fix alone would justify switching. But the same evidence ledger architecture gives you four more things a flat dict cannot do:

```
Scenario                   Flat dict                MnemeBrain
-------------------------- ------------------------ ----------------------------
Contradiction detection    Silently overwrites      Explicit BOTH state
Evidence retraction        Manual, error-prone      One call, auto-cascade
Time decay                 None -- stale forever    Automatic per belief type
Explainability             Zero provenance          Full justification chain
Confidence ranking         All entries equal        Evidence-based scoring
```

**Evidence retraction** matters for your case too: if the user later says "actually I was eating a plant-based steak," you retract the attacking evidence with one call. The belief recomputes to `truth_state = true`, and the retracted evidence stays in the ledger (marked `valid=False`) for audit.

**Explainability** lets your agent explain *why* it believes something:

```
Claim: user is vegetarian
Truth state: true
Confidence: 0.570
Supporting evidence (2):
  - [msg_12] "They said 'no meat please'" (effective_weight=0.720)
  - [msg_30] "Ordered a veggie burger" (effective_weight=0.420)
Attacking evidence (0):
  (none active)
Retracted evidence (1):
  - [msg_5] "Mentioned liking BBQ ribs (old message)" (retracted, kept for audit)
```

Compare that to `memory["diet"] = "vegetarian"` -- no source, no confidence, no history.

## The Challenge

Try implementing contradiction detection with a dict. You need an evidence ledger, a truth computation engine, a conflict policy system, and a retraction mechanism that cascades cleanly. That is what mnemebrain-lite gives you out of the box -- and the engine is pure functions, fully deterministic, no embeddings required for the core logic.
