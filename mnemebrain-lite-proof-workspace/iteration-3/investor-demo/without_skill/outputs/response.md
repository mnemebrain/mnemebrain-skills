# MnemeBrain Investor Demo: Why Belief Memory Wins

## The Problem Every Agent Framework Gets Wrong

Today's agent frameworks -- LangChain, CrewAI, AutoGen, LlamaIndex -- treat memory as **text storage**. They store strings, retrieve strings, maybe embed strings into vectors. When an agent "remembers" something, it is doing keyword or semantic search over a flat pile of text chunks.

This is fundamentally broken for three reasons:

1. **No confidence.** The agent treats a rumor the same as a verified fact.
2. **No contradiction handling.** If two pieces of information conflict, the agent has no mechanism to detect or resolve the conflict -- it just returns whichever chunk scored highest on cosine similarity.
3. **No retraction.** When information is invalidated, there is no principled way to propagate that change. You delete a row, and hope nothing depended on it.

MnemeBrain solves all three. It does not store text. It stores **beliefs**.

---

## What MnemeBrain Actually Does Differently

### 1. Beliefs, Not Strings

Every piece of knowledge in MnemeBrain is a first-class **Belief** object:

```
Belief:
  claim:        "user is vegetarian"
  belief_type:  PREFERENCE (90-day half-life)
  truth_state:  TRUE
  confidence:   0.87
  evidence:     [append-only ledger]
  source_agent: "onboarding-agent"
  tags:         ["dietary", "user-profile"]
```

Compare this to what LangChain stores:

```
{"text": "The user mentioned they don't eat meat", "metadata": {"source": "chat_12"}}
```

One is a structured epistemic object. The other is a string with a label.

### 2. Four-Valued Truth (Belnap Logic)

MnemeBrain uses Belnap's four-valued logic to represent the epistemic state of every belief:

| TruthState | Meaning | When it happens |
|---|---|---|
| **TRUE** | Sufficient supporting evidence, no significant attack | Normal confirmed belief |
| **FALSE** | Sufficient attacking evidence, no significant support | Belief has been refuted |
| **BOTH** | Sufficient support AND attack simultaneously | **Explicit contradiction detected** |
| **NEITHER** | Insufficient evidence in either direction | Not enough data to decide |

No other agent framework has this. LangChain, CrewAI, AutoGen -- they all operate in a binary world where information either exists or it does not. MnemeBrain operates in a world where **contradictions are first-class objects that surface to the agent**.

This matters enormously. When an agent encounters conflicting user preferences ("I'm vegetarian" vs. "I had steak last night"), MnemeBrain does not silently pick one. It marks the belief as `BOTH` and surfaces the conflict so the agent can ask the user to clarify.

### 3. Evidence Ledger with Time Decay

Evidence is **append-only**. Nothing is ever deleted from the ledger. When evidence is retracted, it is marked `valid: false`, and every belief that depended on it is automatically recomputed.

Each evidence item carries:
- **polarity** -- supports or attacks the belief
- **weight** -- how strong this evidence is (0.0 to 1.0)
- **reliability** -- how trustworthy the source is (0.0 to 1.0)
- **time decay** -- evidence weight decays over time based on the belief type

The decay rates are calibrated to match how knowledge actually works:

| Belief Type | Half-life | Rationale |
|---|---|---|
| FACT | 365 days | "Paris is the capital of France" -- stable |
| PREFERENCE | 90 days | "User prefers dark mode" -- drifts over time |
| INFERENCE | 30 days | "User seems busy on Mondays" -- needs refreshing |
| PREDICTION | 3 days | "It will rain tomorrow" -- expires fast |

No other agent framework models the temporal reliability of knowledge.

### 4. Four Core Operations (Not CRUD)

MnemeBrain's API is not "create, read, update, delete." It is built around four epistemic operations:

| Operation | What it does | Why it matters |
|---|---|---|
| **believe()** | Store a claim with evidence. Automatically merges with existing beliefs via embedding similarity (threshold 0.92). Computes truth state and confidence. | Prevents duplicate beliefs. Forces evidence-backed knowledge. |
| **retract()** | Invalidate a piece of evidence. Recomputes truth state and confidence for every affected belief. | Principled belief revision. One retraction can cascade across the graph. |
| **explain()** | Return the full justification chain: supporting evidence, attacking evidence, expired evidence. | The agent can **explain why it believes something** -- not just what it believes. |
| **revise()** | Add new evidence to an existing belief. Recomputes truth state and confidence. | Beliefs evolve over time as new information arrives. |

### 5. Graph-Native Storage

Beliefs and evidence are stored in a Kuzu graph database with explicit `HAS_EVIDENCE` relationships. This is not a vector store with metadata bolted on. The graph structure enables:

- Traversal of evidence chains
- Finding all beliefs affected by a single evidence retraction
- Multi-hop reasoning through connected beliefs

### 6. Working Memory Frames

For multi-step reasoning, MnemeBrain provides a **WorkingMemoryFrame** -- a scoped context buffer that:

- Auto-loads relevant beliefs from the graph based on the query
- Maintains a scratchpad for intermediate reasoning
- Has TTL-based expiration (default 5 minutes)
- Can be **committed** back to the belief graph, creating new beliefs or revising existing ones
- Surfaces contradictions in the active belief set

This is analogous to how human working memory operates: you pull relevant knowledge into an active context, reason over it, and commit conclusions back to long-term memory.

---

## Head-to-Head Comparison

| Capability | LangChain / LlamaIndex | CrewAI / AutoGen | **MnemeBrain** |
|---|---|---|---|
| Storage unit | Text chunk | Text chunk | **Structured belief with evidence** |
| Truth representation | Binary (exists or not) | Binary | **4-valued (TRUE, FALSE, BOTH, NEITHER)** |
| Contradiction detection | None | None | **Automatic -- surfaces BOTH state** |
| Confidence scoring | None (or bolted-on metadata) | None | **Computed from evidence via log-odds + sigmoid** |
| Evidence retraction | Delete the row | Delete the row | **Mark invalid, cascade recomputation** |
| Time decay | None | None | **Exponential decay with type-specific half-lives** |
| Explainability | "Here is the chunk" | "Here is the chunk" | **Full justification chain: supporting, attacking, expired** |
| Duplicate detection | None (or manual dedup) | None | **Automatic via embedding similarity merge** |
| Working memory | Stateless per call | Shared state dict | **Scoped frames with TTL, scratchpad, and commit** |
| Belief revision | Overwrite | Overwrite | **Append-only evidence ledger with recomputation** |
| Multi-hop reasoning | Vector similarity only | Vector similarity only | **Graph traversal + evidence chains** |

---

## The Quantitative Case: 7B + MnemeBrain vs. 70B Alone

We have designed a reproducible benchmark using HotpotQA (a standard multi-hop question-answering dataset):

| Condition | Model | Memory | Expected Accuracy |
|---|---|---|---|
| A | Mistral 7B | None | 15-25% |
| B | **Mistral 7B** | **MnemeBrain** | **45-65%** |
| C | Llama 3.1 70B | None | 35-50% |

**The thesis:** A small model with the right memory architecture outperforms a model with 10x more parameters that relies solely on knowledge baked into its weights at training time.

This is supported by published research:

- **HippoRAG (NeurIPS 2024):** Graph-based retrieval beats vector search by up to 20% on multi-hop QA, at 10-30x lower cost.
- **Titans (Google Research, NeurIPS 2025):** Smaller models with neural long-term memory outperform larger vanilla Transformers.
- **Lewis et al., 2020 (RAG):** Retrieval-augmented models outperform larger parametric-only models on knowledge tasks.

MnemeBrain goes further than RAG. It is not retrieving text chunks -- it is retrieving **justified beliefs with confidence scores and evidence chains**.

---

## Live Demo Scenario: The Dietary Preference Problem

This scenario demonstrates every capability in under 2 minutes.

### Step 1: Initial Belief

```bash
POST /believe
{
  "claim": "user is vegetarian",
  "evidence": [{
    "source_ref": "msg_12",
    "content": "They said no meat please",
    "polarity": "supports",
    "weight": 0.8,
    "reliability": 0.9
  }]
}
```

**Result:** Belief created. TruthState = TRUE, confidence = 0.73.

### Step 2: Contradicting Evidence

```bash
POST /revise
{
  "belief_id": "<uuid>",
  "evidence": {
    "source_ref": "msg_45",
    "content": "User ordered a steak dinner",
    "polarity": "attacks",
    "weight": 0.85,
    "reliability": 0.95
  }
}
```

**Result:** TruthState changes to **BOTH** (contradiction detected). Confidence drops. The agent now knows there is a conflict -- it can ask the user to clarify.

**What LangChain would do:** Store both strings. Return whichever one has a higher cosine similarity to the query. No conflict detection. The agent might confidently recommend a steak restaurant to a vegetarian.

### Step 3: Explain the Belief

```bash
GET /explain?claim=user+is+vegetarian
```

**Result:**
```json
{
  "claim": "user is vegetarian",
  "truth_state": "both",
  "confidence": 0.48,
  "supporting": [
    {"content": "They said no meat please", "source_ref": "msg_12", "weight": 0.8}
  ],
  "attacking": [
    {"content": "User ordered a steak dinner", "source_ref": "msg_45", "weight": 0.85}
  ],
  "expired": []
}
```

The agent can now say: "I have conflicting information about your diet. You mentioned no meat in message 12, but I noticed a steak order in message 45. Could you clarify?"

No other agent framework can do this.

### Step 4: Retract and Cascade

```bash
POST /retract
{"evidence_id": "<uuid of steak evidence>"}
```

The user explains the steak was for a friend. The attacking evidence is invalidated. MnemeBrain automatically recomputes:
- TruthState reverts to TRUE
- Confidence returns to 0.73
- The evidence remains in the ledger (marked invalid) for audit

---

## Why This Matters for Investors

### 1. Technical Moat
MnemeBrain is not a wrapper around a vector database. The Belnap truth logic, evidence ledger, time decay model, and graph-native storage constitute a genuine architectural innovation. This is defensible IP.

### 2. Reduction in Compute Costs
If a 7B model + MnemeBrain can match or exceed a 70B model on knowledge tasks, this translates directly to:
- 10x reduction in GPU requirements
- Ability to run on-device (edge AI)
- Dramatically lower inference costs at scale

### 3. Safety and Compliance
The explain() operation provides full audit trails. Every belief can be traced back to its evidence, with timestamps, source references, and reliability scores. This is a requirement for regulated industries (healthcare, finance, legal).

### 4. Platform Play
MnemeBrain is model-agnostic and framework-agnostic. It slots in as a memory layer for any agent -- regardless of whether the agent is built on LangChain, CrewAI, or a custom framework. This positions it as infrastructure, not a point solution.

---

## Architecture Summary

```
src/mnemebrain_core/
  models.py          Belief, Evidence, TruthState, BeliefType, Polarity
  engine.py          Pure functions: compute_truth_state, confidence, decay
  store.py           KuzuGraphStore -- embedded graph database
  memory.py          BeliefMemory -- the 4 core operations
  working_memory.py  WorkingMemoryFrame -- scoped reasoning context
  providers/
    base.py          Abstract EmbeddingProvider interface
    embeddings/      sentence-transformers (pluggable)
  api/
    app.py           FastAPI application
    routes.py        REST endpoints
    schemas.py       Request/response models
```

**Tech stack:** Python 3.12+, FastAPI, Kuzu (embedded graph DB), Pydantic v2, sentence-transformers (optional/pluggable).

**Package:** `pip install mnemebrain-lite` -- currently in alpha (1.0.0a1).

---

## Summary

Every agent framework today treats memory as a text retrieval problem. MnemeBrain treats it as an **epistemology problem**. Beliefs are not strings -- they are structured objects with evidence, confidence, provenance, contradiction detection, time decay, and principled revision.

This is not an incremental improvement. It is a category shift in how AI agents manage knowledge.
