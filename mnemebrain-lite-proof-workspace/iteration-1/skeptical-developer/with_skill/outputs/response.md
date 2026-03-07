# Why Your Dict Will Betray You (and When)

Fair question -- a dict works, until it doesn't. For a single-turn agent with simple state, `memory = {}` is fine. But LangChain agents that run multi-turn conversations, accumulate facts over time, or make decisions based on past context will hit failure modes that a dict literally cannot handle. Let me show you six of them with actual computed numbers, not hand-waving.

I ran a side-by-side proof script against mnemebrain-lite. Here's what happened.

---

## 1. Contradiction Detection: Silent Overwrites

You've probably already hit this one. Your agent learns "user is vegetarian" in message 12, then "user had steak last night" in message 45.

**Your dict:**

```python
memory["diet"] = "vegetarian"   # message 12
# ... 33 messages later ...
memory["diet"] = "eats meat"    # message 45 -- old value gone
# conflict_detected? False. You never even knew.
```

**mnemebrain-lite:**

```
truth_state = both, confidence = 0.520
Conflict detected? True. Both pieces of evidence preserved.
```

The `both` truth state means mnemebrain explicitly knows both claims exist and are in tension. Your agent can now ask the user to clarify instead of silently forgetting they said "no meat please."

**Why this matters:** Every agent developer has hit silent overwrite. The question is whether you noticed before your users did.

---

## 2. Evidence Retraction: The Stale Reference Problem

A calendar invite says "meeting at 3pm." Your agent stores that and also creates a `meeting_prep` entry. The invite gets cancelled. You delete the key.

**Your dict:**

```python
del memory["meeting_time"]
# But memory["meeting_prep"] still references the 3pm meeting.
# Stale references remain: ['meeting_prep']
```

**mnemebrain-lite:**

```
Before retract: truth_state=true, confidence=0.670
After retract:  truth_state=neither, confidence=0.500
Evidence still in ledger (valid=False) for audit.
```

One `retract()` call cascades. The belief drops to `neither` (unknown). The original evidence is kept in the ledger with `valid=False` so you have a full audit trail, but it no longer influences the agent's decisions.

**Why this matters:** When you can't cleanly undo, you can't trust your agent's knowledge. And in a dict, you're always one `del` away from an orphaned reference.

---

## 3. Time Decay: Stale Predictions Treated as Gospel

Your agent stored "stock will rise tomorrow" 10 days ago. How much weight does it carry?

**Your dict:**

```python
memory["prediction"] = "stock will rise tomorrow"
# Weight after 10 days: 1.0 (100%). No decay. Ever.
```

**mnemebrain-lite:**

```
Prediction half-life: 3 days. Evidence age: 10 days.
Effective weight: 0.0556 (9.9% of original).
truth_state=neither, confidence=0.291

Compare: same evidence stored as a FACT (365-day half-life) retains 98.1%.
```

mnemebrain-lite decays predictions aggressively (3-day half-life) while stable facts barely budge (365-day half-life). After 10 days, that prediction carries less than 10% of its original weight. The confidence drops to 0.291 -- effectively "I don't know anymore."

**Why this matters:** An agent that cites a 10-day-old prediction as fact is lying by omission. Your dict has no concept of this.

---

## 4. Explainability: "Why Does the Agent Think That?"

Someone asks why your agent believes the user is vegetarian.

**Your dict:**

```python
memory["diet"] = "vegetarian"
# That's it. No source. No confidence. No history.
```

**mnemebrain-lite `explain()`:**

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

Two supporting sources, zero active attacks, one retracted piece of evidence kept for the audit trail. Full provenance.

**Why this matters:** "The dict said so" is not an acceptable answer in production. If your agent makes a decision based on stored memory, someone will eventually ask why. You need the receipts.

---

## 5. Confidence Ranking: Which Belief Should the Agent Trust?

Two beliefs exist. Belief A has 3 pieces of high-reliability evidence. Belief B has 1 piece of low-reliability evidence.

**Your dict:**

```python
memory["belief_a"] = "the sky is blue"
memory["belief_b"] = "it will rain tomorrow"
# Both are strings. No way to rank. Which does the agent trust more? Unknown.
```

**mnemebrain-lite:**

```
Belief A: "the sky is blue"
  truth_state=true, confidence=0.831
  evidence: 3 pieces, all high-reliability

Belief B: "it will rain tomorrow"
  truth_state=neither, confidence=0.319
  evidence: 1 piece, low-reliability

Ranking: Belief A (0.831) >> Belief B (0.319)
```

Confidence is computed from actual evidence using log-odds aggregation -- not a vibes-based number you assign manually.

**Why this matters:** Without evidence-based confidence, every piece of memory has equal standing. Your agent's retrieval results are effectively random when it needs to prioritize.

---

## 6. Working Memory: Multi-Step Reasoning

Your agent needs to reason over multiple beliefs to answer a complex question like "should we refactor auth?"

**Your dict:**

```python
context = {}
context["relevant"] = [memory[k] for k in memory if "auth" in k]
context["scratch"] = {}
context["scratch"]["step_1"] = "JWT is standard"
# No TTL. No conflict detection. No atomic commit.
# If you forget to clean up, stale context pollutes future reasoning.
```

**mnemebrain-lite WorkingMemoryFrame:**

```
Frame query: "should we refactor auth?"
Status: active
TTL: 300 seconds (auto-expires)
Loaded beliefs: 3
  - "auth uses JWT tokens" (confidence=0.85, truth_state=true)
  - "JWT tokens expire after 1 hour" (confidence=0.72, truth_state=true)
  - "auth system is reliable" (confidence=0.48, truth_state=both) ** CONFLICT **
Conflicts detected: 1
  - "auth system is reliable" has contradictory evidence (4 pieces)
Scratchpad steps: 2
  step_1: "JWT is well-established standard"
  step_2: "But reliability evidence conflicts -- needs investigation"
Commit: new beliefs written back to graph atomically
Abandon: frame discarded, no side effects
```

Auto-loaded relevant beliefs with their confidence scores. Conflicts flagged automatically. A scratchpad for intermediate reasoning. Atomic commit (write conclusions back to the belief graph) or abandon (discard the frame with zero side effects). TTL ensures stale frames expire.

**Why this matters:** Complex reasoning needs structured episodes, not piles of ad-hoc dicts that you hope someone cleans up.

---

## The Scoreboard

| Scenario | Python dict | mnemebrain-lite |
|---|---|---|
| Contradiction detection | Silently overwrites | Explicit `both` state (confidence=0.520) |
| Evidence retraction | Manual, leaves orphans | One call, auto-cascade, audit trail |
| Time decay | None -- stale forever | Automatic per belief type (prediction: 9.9% at 10d) |
| Explainability | Zero provenance | Full justification chain with sources |
| Confidence ranking | All entries equal | Evidence-based scoring (0.831 vs 0.319) |
| Working memory | Ad-hoc, no cleanup | Frames with TTL, conflict detection, atomic commit |

---

## The Real Question

You could build any one of these yourself on top of a dict. But contradiction detection alone requires an evidence ledger, a truth computation engine, and a conflict policy system. Working memory requires frames with TTL, auto-loading, conflict detection, and atomic commit. Time decay requires half-life math per belief type. Explainability requires keeping every piece of evidence ever recorded, even retracted ones.

That is what mnemebrain-lite gives you out of the box. The question isn't "should I adopt this library?" It's "should I build all of this myself?"

```bash
pip install mnemebrain-lite
```
