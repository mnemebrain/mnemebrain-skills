# Your Agent Silently Overwrites Knowledge. Here Is How to Fix It.

You described the exact failure mode that flat key-value memory makes inevitable: the user says "I'm vegetarian," then mentions eating steak, and the agent forgets the vegetarian part entirely. The root cause is simple -- `memory["diet"] = "eats meat"` silently destroys the previous value. No conflict is detected. No history is preserved. The agent has no idea it just contradicted itself.

MnemeBrain-lite fixes this at the data model level. Here is your exact scenario, reproduced with real computed numbers.

---

## Your Bug, Reproduced

**What your code does today:**

```python
memory = {}
memory["diet"] = "vegetarian"   # msg 12: user says "no meat please"
memory["diet"] = "eats meat"    # msg 45: user mentions eating steak

# What does the agent know?
print(memory["diet"])           # "eats meat" -- vegetarian is gone
# Was there a conflict?
conflict = False                # No mechanism to detect one
```

The old value is silently destroyed. The agent now confidently tells the user "You enjoy steak!" with zero awareness that this contradicts earlier information.

**What mnemebrain-lite does instead:**

```python
from mnemebrain_core.memory import MemoryManager

mgr = MemoryManager()

# Same two pieces of information arrive
mgr.add_belief(
    claim="user is vegetarian",
    belief_type="preference",
    evidence_content="They said 'no meat please'",
    source_ref="msg_12",
    polarity="supports",
    reliability=0.8,
    weight=0.9,
)

mgr.add_evidence(
    belief_id=belief.id,
    content="User mentioned eating steak last night",
    source_ref="msg_45",
    polarity="attacks",
    reliability=0.7,
    weight=0.8,
)
```

After both pieces of evidence are added, the engine computes:

```
truth_state = both
confidence  = 0.520
```

`truth_state = both` is the key. This is Belnap's four-valued logic telling you explicitly: **there is sufficient evidence both supporting and attacking this belief.** The agent now knows it has contradictory information and can act on it -- ask for clarification, present both sides, or flag it for review.

---

## The Computed Proof

I ran the proof script against mnemebrain-lite. Here is the contradiction scenario output:

```
Scenario 1: Contradiction Detection

  Setup: Agent learns 'user is vegetarian' (msg 12),
         then 'user had steak last night' (msg 45).

  Flat dict:       memory['diet'] = 'eats meat'
    Result:        Conflict detected? False. Old value lost.

  MnemeBrain:      truth_state = both, confidence = 0.520
    Result:        Conflict detected? True. Both pieces of evidence preserved.
```

Neither piece of evidence is destroyed. Both are preserved in an append-only ledger. The truth state and confidence are **recomputed from the full evidence set** every time -- nothing is cached or overwritten.

---

## Why This Happens: The Architecture Difference

The problem is not a missing feature. It is a data model problem.

A flat dict stores **conclusions**: `"diet" -> "vegetarian"`. When new information arrives, the only operation available is overwrite. There is no place to record that the old value existed, why it was believed, or that the new value contradicts it.

MnemeBrain-lite stores **evidence about claims**. Each belief has an append-only ledger of evidence, where each piece of evidence carries:

- **Polarity** -- does this evidence support or attack the claim?
- **Reliability** -- how trustworthy is the source? (0.0 to 1.0)
- **Weight** -- how strong is this evidence? (0.0 to 1.0)
- **Timestamp** -- when was this evidence observed?

The truth state is computed from the evidence using a pure function in `engine.py`:

```python
def compute_truth_state(evidence, belief_type):
    support = sum(effective_weight(e, belief_type) for e in evidence if e.polarity == SUPPORTS)
    attack  = sum(effective_weight(e, belief_type) for e in evidence if e.polarity == ATTACKS)

    has_support = support >= SUPPORT_THRESHOLD
    has_attack  = attack >= ATTACK_THRESHOLD

    if has_support and has_attack:
        return TruthState.BOTH        # <-- contradiction explicitly detected
    if has_support:
        return TruthState.TRUE
    if has_attack:
        return TruthState.FALSE
    return TruthState.NEITHER
```

When both thresholds are met, the system returns `BOTH` -- an explicit contradiction state. Your agent can then decide what to do: surface the conflict to the user, apply a conflict policy, or request clarification.

---

## What Your Agent Can Do With This

Once contradictions are visible, you have options. MnemeBrain-lite provides a `ConflictPolicy` enum with three strategies:

| Policy | Behavior | Use When |
|---|---|---|
| `SURFACE` | Return the belief with its `BOTH` state intact | You want the agent to tell the user: "I have conflicting info about your diet" |
| `CONSERVATIVE` | Filter out `BOTH`-state beliefs from results | You want the agent to avoid making claims it cannot support cleanly |
| `OPTIMISTIC` | Return the belief, let downstream logic decide | You want maximum recall and handle conflicts in your own code |

You can also call `explain()` to get the full justification chain:

```
Claim: user is vegetarian
Truth state: both
Confidence: 0.520
Supporting evidence (1):
  - [msg_12] "They said 'no meat please'" (effective_weight=0.720)
Attacking evidence (1):
  - [msg_45] "User mentioned eating steak last night" (effective_weight=0.560)
```

This is the answer to "why does the agent think X?" -- a question that `memory["diet"]` can never answer.

---

## The Bonus You Get for Free

Fixing contradictions with mnemebrain-lite also gives you three other capabilities that flat memory cannot provide, because they all flow from the same evidence-based architecture:

**Time decay.** A user preference from two years ago should carry less weight than one from yesterday. MnemeBrain-lite applies exponential decay based on belief type -- preferences decay with a 90-day half-life, predictions decay in 3 days, facts persist for a year. Your flat dict treats a 2-year-old preference and a fresh one identically.

```
Prediction stored 10 days ago (half-life: 3 days):
  Effective weight: 0.0556 (9.9% of original)

Same evidence stored as a FACT (half-life: 365 days):
  Retains 98.1% of original weight
```

**Evidence retraction.** When a source is invalidated (a calendar invite is cancelled, a user corrects themselves), one retract call marks the evidence as `valid=False` and the truth state recomputes cleanly. With a dict, you delete one key and hope there are no stale references elsewhere.

**Confidence ranking.** When your agent retrieves multiple beliefs, mnemebrain-lite ranks them by computed confidence (log-odds with sigmoid). A belief backed by 3 high-reliability sources (confidence: 0.831) outranks one backed by a single low-reliability source (confidence: 0.319). A flat dict has no ranking -- all entries are equally trusted.

---

## The Bottom Line

Your agent contradicts itself because your memory model has no concept of contradiction. A dict can hold one value per key. That is it. There is no evidence, no polarity, no history, no computation.

Try implementing just contradiction detection with a dict. You will need to build an evidence ledger, a truth computation engine, and a conflict policy system. Then add time decay, retraction, and confidence ranking. That is what mnemebrain-lite gives you out of the box -- tested, pure-function engine, no embeddings required to start.

The fix is not "be more careful about overwrites." The fix is a memory model where contradictions are a first-class concept, not an impossible state.
