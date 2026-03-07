# Why Your Dict Will Betray You: 5 Failures You Can't Fix Without Belief Memory

You're using a Python dict for agent memory. It works. Until it doesn't. Here are five specific ways it breaks in production -- with computed numbers, not hand-waving.

I ran a side-by-side comparison script against mnemebrain-lite. Every number below is from actual code execution, not marketing copy.

---

## 1. Your Agent Silently Contradicts Itself

You learn the user is vegetarian in message 12. In message 45, they mention having steak last night. Here's what happens:

```python
# Your dict
memory["diet"] = "vegetarian"   # msg 12
memory["diet"] = "eats meat"    # msg 45 -- old value gone
conflict_detected = False        # you have no idea there's a contradiction
```

With mnemebrain-lite, both pieces of evidence are preserved. The engine computes:

```
truth_state = both, confidence = 0.520
Conflict detected? True
```

The `both` truth state means: "I have credible evidence on both sides." Your agent can now *ask the user to clarify* instead of quietly flip-flopping between answers across conversations.

**How would you do this with a dict?** You'd need to build an evidence ledger, track every write, compute conflicts across keys. That's not a dict anymore -- that's a belief engine.

---

## 2. Retraction Leaves Stale References Everywhere

A calendar invite says "meeting at 3pm." Your agent builds prep notes. The invite gets cancelled.

```python
# Your dict
del memory["meeting_time"]
# But memory["meeting_prep"] still says "prepare for 3pm meeting"
# Stale references remain: ['meeting_prep']
```

mnemebrain-lite handles this with a single retract call:

```
Before retract: truth_state=true, confidence=0.670
After retract:  truth_state=neither, confidence=0.500
Evidence still in ledger (valid=False) for audit.
```

One call cascades. The evidence isn't deleted -- it's invalidated, so you have a full audit trail of *why* the belief changed. With your dict, you'd need to grep through every key to find and update stale references. Every time. Manually.

---

## 3. A 10-Day-Old Prediction Has the Same Weight as a Fact

Your agent stored "stock will rise tomorrow" 10 days ago. How much should it trust that now?

```python
# Your dict
memory["prediction"] = "stock will rise tomorrow"
# Weight after 10 days: 1.0 (100% -- no decay)
```

That prediction is treated as gospel forever. mnemebrain-lite applies automatic time decay based on belief type:

```
Prediction (half-life: 3 days), age: 10 days
Effective weight: 0.0556 (9.9% of original)
truth_state=neither, confidence=0.291

Compare: same evidence stored as a FACT (half-life: 365 days)
retains 98.1% of its weight.
```

Predictions fade. Facts persist. Your dict treats both the same -- which means your agent cites stale predictions with the same authority as established facts. That's lying by omission.

---

## 4. "Why Does the Agent Think That?" -- You Can't Answer

Someone asks why your agent thinks the user is vegetarian.

```python
# Your dict
memory["diet"] = "vegetarian"
# That's it. No source. No confidence. No history.
```

mnemebrain-lite's `explain()` function returns the full justification chain:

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

Two supporting sources, zero active attacks, one retracted piece of evidence kept for audit. In any regulated domain -- healthcare, finance, legal -- "the dict said so" isn't an acceptable answer.

---

## 5. Two Beliefs, No Way to Rank Them

Your agent has two beliefs. Which should it trust more when making a decision?

```python
# Your dict
memory["belief_a"] = "the sky is blue"
memory["belief_b"] = "it will rain tomorrow"
# Which does the agent trust more? Unknown. Both are strings.
```

mnemebrain-lite computes confidence from the underlying evidence:

```
Belief A: "the sky is blue"
  truth_state=true, confidence=0.831
  evidence: 3 pieces, all high-reliability

Belief B: "it will rain tomorrow"
  truth_state=neither, confidence=0.319
  evidence: 1 piece, low-reliability

Ranking: Belief A (0.831) >> Belief B (0.319)
```

When your agent retrieves context for a prompt, it can now prioritize high-confidence beliefs over speculative ones. With a dict, retrieval order is arbitrary.

---

## The Scoreboard

| Scenario | Flat dict | mnemebrain-lite |
|---|---|---|
| Contradiction detection | Silently overwrites | Explicit BOTH state |
| Evidence retraction | Manual, error-prone | One call, auto-cascade |
| Time decay | None -- stale forever | Automatic per belief type |
| Explainability | Zero provenance | Full justification chain |
| Confidence ranking | All entries equal | Evidence-based scoring |

---

## The Real Question

Try implementing any one of these five with a dict. Contradiction detection alone requires you to build an evidence ledger, a truth computation engine, and a conflict policy system. Time decay requires tracking timestamps per evidence source and computing half-life curves on read. Explainability requires preserving every piece of evidence that ever supported or attacked a belief, including retracted ones.

That's not "adding a few helper functions to a dict." That's building a belief engine from scratch. mnemebrain-lite gives you all five out of the box, with deterministic pure-function computations you can test and audit.

Your coworker is right.
