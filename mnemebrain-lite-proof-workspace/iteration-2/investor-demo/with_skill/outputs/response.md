# MnemeBrain vs. Every Other Agent Framework: The Numbers

You asked for a compelling proof for investors. Here it is -- not a feature list, but five failure scenarios that every agent framework hits, with computed numbers showing how MnemeBrain solves each one. The script below ran against real mnemebrain-lite code. Every number is deterministic and reproducible.

The narrative arc for your demo: **"Every agent framework stores memory as flat key-value pairs. Here are five ways that breaks in production -- and here are the actual numbers showing MnemeBrain handles all five."**

---

## The Core Problem You're Demonstrating

Every competing framework -- LangChain, LlamaIndex, CrewAI, AutoGen -- stores agent memory as flat dictionaries or JSON blobs. That means:

- `memory["diet"] = "vegetarian"` is the state of the art
- Overwrite it with `memory["diet"] = "eats meat"` and the old value is gone forever
- No confidence, no source tracking, no decay, no audit trail

MnemeBrain treats memory as **beliefs backed by evidence**, not strings in a dictionary. That single architectural difference unlocks five capabilities no other framework has.

---

## Failure 1: Silent Contradiction (The "Aha Moment" for Your Demo)

**Lead with this one.** It's the most visceral.

**The failure:** An agent learns "user is vegetarian" in message 12, then "user had steak last night" in message 45. With a flat dict:

```python
memory["diet"] = "eats meat"  # Old value silently gone
conflict_detected = False       # No mechanism to detect this
```

The agent now confidently tells the user about great steakhouses, having completely forgotten they said "no meat please" 30 messages ago.

**The MnemeBrain result:**

```
truth_state = both, confidence = 0.520
Conflict detected? True. Both pieces of evidence preserved.
```

MnemeBrain explicitly flags the contradiction with a `both` truth state. The agent can now say: *"I have conflicting information -- you mentioned being vegetarian, but you also had steak recently. Which should I go with?"*

**Talking point:** "Every agent developer has hit silent overwrite. No other framework even detects it."

---

## Failure 2: Evidence Retraction -- The Stale Reference Problem

**The failure:** A calendar invite says "meeting at 3pm." The agent builds prep notes. The invite gets cancelled. You delete `memory["meeting_time"]`, but `memory["meeting_prep"]` still references 3pm. The agent reminds the user about a meeting that no longer exists.

**The MnemeBrain result:**

```
Before retract: truth_state=true, confidence=0.670
After retract:  truth_state=neither, confidence=0.500
Evidence still in ledger (valid=False) for audit.
```

One `retract()` call cascades through all dependent beliefs. The evidence is never deleted -- it's invalidated and preserved for audit. The confidence drops to baseline (0.500), and the truth state moves to `neither`.

**Talking point:** "When you can't cleanly undo, you can't trust your agent's knowledge."

---

## Failure 3: Time Decay -- Stale Predictions Treated as Gospel

**The failure:** 10 days ago the agent stored `memory["prediction"] = "stock will rise tomorrow"`. Today, the flat dict still returns that prediction at 100% weight. The agent cites a 10-day-old "tomorrow" prediction as current fact.

**The MnemeBrain result:**

```
Prediction half-life: 3 days. Evidence age: 10 days.
Effective weight: 0.0556 (9.9% of original)
truth_state=neither, confidence=0.291

Compare: same evidence stored as FACT (365-day half-life) retains 98.1%.
```

Predictions decay rapidly. Facts persist. The engine distinguishes between them automatically based on belief type and half-life parameters. No manual expiration logic needed.

**Talking point:** "An agent that cites a stale prediction as fact is lying by omission. MnemeBrain makes time a first-class concept."

---

## Failure 4: Explainability -- "Why Does the Agent Think That?"

**The failure:** Someone asks why the agent thinks the user is vegetarian. The flat dict answers:

```python
memory["diet"] = "vegetarian"
# That's it. No source. No confidence. No history.
```

**The MnemeBrain result:**

```
Claim: user is vegetarian
Truth state: true
Confidence: 0.570
Supporting evidence (2):
  - [msg_12] "They said 'no meat please'" (effective_weight=0.720)
  - [msg_30] "Ordered a veggie burger" (effective_weight=0.420)
Attacking evidence (0): (none active)
Retracted evidence (1):
  - [msg_5] "Mentioned liking BBQ ribs (old message)" (retracted, kept for audit)
```

Full justification chain. Every belief can explain itself -- what evidence supports it, what attacked it, what was retracted.

**Talking point:** "In regulated domains -- healthcare, finance, legal -- 'the dict said so' is not acceptable. MnemeBrain provides a complete audit trail."

---

## Failure 5: Confidence Ranking -- Which Belief Should the Agent Trust?

**The failure:** The agent has two beliefs. Which one should it prioritize? With a flat dict, both are just strings:

```python
memory["belief_a"] = "the sky is blue"
memory["belief_b"] = "it will rain tomorrow"
# Which does the agent trust more? Unknown.
```

**The MnemeBrain result:**

```
Belief A: "the sky is blue"
  truth_state=true, confidence=0.831
  evidence: 3 pieces, all high-reliability

Belief B: "it will rain tomorrow"
  truth_state=neither, confidence=0.319
  evidence: 1 piece, low-reliability

Ranking: Belief A (0.831) >> Belief B (0.319)
```

Confidence is computed from evidence count, source reliability, and time decay using log-odds aggregation. It is deterministic, explainable, and comparable across beliefs.

**Talking point:** "Without evidence-based confidence, search results are random. MnemeBrain lets the agent know what it actually knows."

---

## The Summary Table (Put This on a Slide)

| Capability | Flat Dict (LangChain, etc.) | MnemeBrain |
|---|---|---|
| Contradiction detection | Silently overwrites | Explicit `BOTH` state |
| Evidence retraction | Manual, error-prone | One call, auto-cascade |
| Time decay | None -- stale forever | Automatic per belief type |
| Explainability | Zero provenance | Full justification chain |
| Confidence ranking | All entries equal | Evidence-based scoring |

**No other agent framework does any of these five things.**

---

## Demo Script Output (Full)

The following output was produced by running `proof_demo.py` against mnemebrain-lite. Every number is computed, not hardcoded.

```
======================================================================
  MNEMEBRAIN PROOF: Belief Memory vs Flat Dict Memory
  5 scenarios. Side-by-side. No embeddings required.
======================================================================

======================================================================
  Scenario 1: Contradiction Detection
======================================================================

  Setup: Agent learns 'user is vegetarian' (msg 12),
         then 'user had steak last night' (msg 45).

  Flat dict:       memory['diet'] = 'eats meat'
    Result:        Conflict detected? False. Old value lost.

  MnemeBrain:      truth_state = both, confidence = 0.520
    Result:        Conflict detected? True. Both pieces of evidence preserved.

  Winner: MnemeBrain
  Why:    Detects contradiction explicitly. Flat dict silently overwrites.

======================================================================
  Scenario 2: Evidence Retraction
======================================================================

  Setup: 'Meeting at 3pm' came from a calendar invite.
         The invite is cancelled. Retract that evidence.

  Flat dict:       Manually deleted meeting_time key
    Result:        Stale references remain: ['meeting_prep']

  MnemeBrain:      Before retract: truth_state=true, confidence=0.670
    Result:        After retract:  truth_state=neither, confidence=0.500.
                   Evidence still in ledger (valid=False) for audit.

  Winner: MnemeBrain
  Why:    One retract call cascades. Flat dict leaves stale references.

======================================================================
  Scenario 3: Time Decay
======================================================================

  Setup: Prediction 'stock will rise tomorrow' stored 10 days ago.
         How much weight does it still carry?

  Flat dict:       memory['prediction'] = 'stock will rise tomorrow'
    Result:        Weight after 10 days: 1.0 (100% -- no decay)

  MnemeBrain:      Prediction half-life: 3 days. Evidence age: 10 days.
    Result:        Effective weight: 0.0556 (9.9% of original).
                   truth_state=neither, confidence=0.291.
                   Compare: same evidence as FACT (365d half-life) retains 98.1%.

  Winner: MnemeBrain
  Why:    Stale predictions fade automatically. Stable facts persist.
          Flat dict treats both the same.

======================================================================
  Scenario 4: Explainability
======================================================================

  Setup: Someone asks 'Why does the agent think the user is vegetarian?'

  --- Flat dict ---
  memory['diet'] = 'vegetarian'
  That's it. No source. No confidence. No history.

  --- MnemeBrain explain() ---
  Claim: user is vegetarian
  Truth state: true
  Confidence: 0.570
  Supporting evidence (2):
    - [msg_12] "They said 'no meat please'" (effective_weight=0.720)
    - [msg_30] "Ordered a veggie burger" (effective_weight=0.420)
  Attacking evidence (0):
    (none active)
  Retracted evidence (1):
    - [msg_5] "Mentioned liking BBQ ribs (old message)"
      (retracted, kept for audit)

  Winner: MnemeBrain
  Why:    Full justification chain. Flat dict has zero provenance.

======================================================================
  Scenario 5: Confidence Ranking
======================================================================

  Setup: Two beliefs exist. Which should the agent trust more?
         Belief A: 3 pieces of high-reliability evidence
         Belief B: 1 piece of low-reliability evidence

  --- Flat dict ---
  memory has 2 entries. Both are strings. No way to rank.

  --- MnemeBrain ---
  Belief A: "the sky is blue"
    truth_state=true, confidence=0.831
    evidence: 3 pieces, all high-reliability
  Belief B: "it will rain tomorrow"
    truth_state=neither, confidence=0.319
    evidence: 1 piece, low-reliability

  Ranking: Belief A (0.831) >> Belief B (0.319)

  Winner: MnemeBrain
  Why:    Computed confidence from evidence.
          Flat dict treats all entries equally.

======================================================================
  Summary: What Flat Memory Can't Do
======================================================================

  Scenario                   Flat dict                MnemeBrain
  -------------------------- ------------------------ ----------------------------
  Contradiction detection    Silently overwrites      Explicit BOTH state
  Evidence retraction        Manual, error-prone      One call, auto-cascade
  Time decay                 None -- stale forever    Automatic per belief type
  Explainability             Zero provenance          Full justification chain
  Confidence ranking         All entries equal        Evidence-based scoring

  MnemeBrain wins all five.
```

---

## The Closing Challenge

Try implementing any one of these five with a dictionary. Contradiction detection alone requires you to build an evidence ledger, a truth computation engine, and a conflict policy system. Time decay requires tracking timestamps and computing half-life curves per belief type. Explainability requires preserving every piece of evidence -- including retracted ones -- with full provenance metadata.

That is what mnemebrain-lite gives you out of the box, in a library with no required external dependencies, pure deterministic functions, and full test coverage. The question for investors is not "should we adopt this library?" -- it is "should every team build all of this themselves?"
