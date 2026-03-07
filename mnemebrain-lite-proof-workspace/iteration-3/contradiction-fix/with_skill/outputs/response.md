# How MnemeBrain-Lite Fixes the Contradiction Problem

You're hitting the exact failure mode that flat key-value memory guarantees: silent overwrite. Here's what's happening, why it breaks, and how mnemebrain-lite solves it with actual computed numbers.

## Your Problem, Reproduced

Your agent stores user preferences as key-value pairs. The conversation goes like this:

```
Message 12: User says "I'm vegetarian"
  --> memory["diet"] = "vegetarian"

Message 45: User says "I had a great steak last night"
  --> memory["diet"] = "eats meat"
```

The vegetarian fact is gone. Not archived, not flagged, not marked as conflicting -- just erased. Your agent now confidently tells the user about steakhouses because as far as it knows, they eat meat. No conflict was detected because a dict *cannot* detect conflicts. It only holds one value per key.

```python
# This is all your agent knows:
memory["diet"]  # --> "eats meat"
# Was there ever a different value? No way to tell.
# Should the agent ask for clarification? It doesn't know it needs to.
```

## How MnemeBrain-Lite Handles This

MnemeBrain-lite does not store "the answer." It stores **evidence** -- every piece of it -- and computes a truth state from the full ledger. Here's what happens with the same conversation:

**Message 12:** Agent calls `believe("user is vegetarian", evidence=[...])` with the supporting evidence "They said 'no meat please'" from message 12.

**Message 45:** Agent calls `believe("user is vegetarian", evidence=[...])` with *attacking* evidence "User had steak last night" from message 45.

Because mnemebrain-lite finds the existing belief via semantic similarity (threshold 0.92), the new evidence is **appended** to the same belief's ledger. Nothing is overwritten. Then the engine recomputes the truth state using Belnap's four-valued logic:

```
truth_state = both
confidence  = 0.520
```

**`both` means: there is sufficient evidence supporting AND attacking this belief.** This is an explicit contradiction, not a silent overwrite.

### The Computed Proof

From the proof script run against the mnemebrain-lite codebase:

```
Scenario 1: Contradiction Detection

  Flat dict:       memory['diet'] = 'eats meat'
    Result:        Conflict detected? False. Old value lost.

  MnemeBrain:      truth_state = both, confidence = 0.520
    Result:        Conflict detected? True. Both pieces of evidence preserved.
```

The `BeliefResult` returned by `believe()` includes a `conflict` flag (`belief.truth_state == TruthState.BOTH`), so your agent can immediately branch on it:

```python
result = memory.believe(
    "user is vegetarian",
    evidence_items=[EvidenceInput(
        source_ref="msg_45",
        content="User had steak last night",
        polarity="attacks",
        reliability=0.7,
        weight=0.8,
    )],
    belief_type=BeliefType.PREFERENCE,
)

if result.conflict:
    # Ask the user to clarify instead of guessing
    return "I noticed you mentioned being vegetarian earlier, but you also mentioned having steak. Do you have any dietary preferences I should know about?"
```

## What's Happening Under the Hood

The contradiction detection is not a heuristic or a string comparison. It's a computation in `engine.py` (`compute_truth_state`):

1. **Evidence is append-only.** The original "no meat please" evidence and the new "had steak" evidence both exist in the belief's ledger. Neither is deleted.

2. **Each piece of evidence has a polarity** -- `SUPPORTS` or `ATTACKS` -- plus a `reliability` score and a `weight`.

3. **The engine sums effective weights** for supporting and attacking evidence separately, applying time decay based on belief type (preferences have a 90-day half-life).

4. **Belnap's four-valued logic decides the truth state:**
   - Support >= 0.3 AND attack >= 0.3 --> `BOTH` (contradiction)
   - Support >= 0.3, attack < 0.3 --> `TRUE`
   - Attack >= 0.3, support < 0.3 --> `FALSE`
   - Both below threshold --> `NEITHER`

So when your agent receives `truth_state=both`, it *knows* there is conflicting information and can act accordingly -- ask for clarification, surface both sides, or apply a conflict policy.

## You Also Get Explainability for Free

When the contradiction is detected, your agent can call `explain("user is vegetarian")` to get the full justification chain:

```
Claim: user is vegetarian
Truth state: true  (or both, after the steak evidence)
Confidence: 0.570
Supporting evidence (2):
  - [msg_12] "They said 'no meat please'" (effective_weight=0.720)
  - [msg_30] "Ordered a veggie burger" (effective_weight=0.420)
Attacking evidence (0):
  (none active -- until the steak evidence arrives)
Retracted evidence (1):
  - [msg_5] "Mentioned liking BBQ ribs (old message)" (retracted, kept for audit)
```

With a dict, when someone asks "why does the agent think the user eats meat?", the only answer is: `memory['diet'] = 'eats meat'`. No source, no confidence, no history.

## What You'd Have to Build Yourself

To get contradiction detection with a plain dict, you'd need to build:

1. **An evidence ledger** -- append-only storage for every observation, with source tracking, timestamps, and validity flags.
2. **A truth computation engine** -- something that aggregates evidence and determines whether a belief is supported, contradicted, or in conflict.
3. **A conflict policy system** -- logic to decide what to do when contradictions are detected (surface them, suppress them, resolve them).
4. **Semantic similarity matching** -- so that "user is vegetarian" and "user doesn't eat meat" map to the same belief node rather than creating separate keys.

That's what mnemebrain-lite gives you out of the box. The `believe()` call handles all four, returns a `BeliefResult` with `conflict=True`, and your agent can branch on it in one line.

## The Fix in Practice

Replace your dict writes with `believe()` calls. Tag evidence with polarity. Check `result.conflict` on every write. That's it:

```python
from mnemebrain_core.memory import BeliefMemory
from mnemebrain_core.models import BeliefType
from mnemebrain_core.providers.base import EvidenceInput

memory = BeliefMemory(db_path="./agent_memory")

# Message 12: user says they're vegetarian
result = memory.believe(
    claim="user is vegetarian",
    evidence_items=[EvidenceInput(
        source_ref="msg_12",
        content="User said 'no meat please'",
        polarity="supports",
        reliability=0.8,
        weight=0.9,
    )],
    belief_type=BeliefType.PREFERENCE,
)
# result.conflict == False, result.truth_state == "true"

# Message 45: user mentions eating steak
result = memory.believe(
    claim="user is vegetarian",
    evidence_items=[EvidenceInput(
        source_ref="msg_45",
        content="User had steak last night",
        polarity="attacks",
        reliability=0.7,
        weight=0.8,
    )],
    belief_type=BeliefType.PREFERENCE,
)
# result.conflict == True, result.truth_state == "both"
# --> Agent knows to ask for clarification instead of guessing
```

No more silent overwrites. No more contradictory answers. The contradiction is a first-class state that your agent can reason about.
