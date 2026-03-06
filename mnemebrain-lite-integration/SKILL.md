---
name: mnemebrain-integration
description: >
  Help developers integrate with MnemeBrain using the official Python and TypeScript SDKs.
  Use this skill when the user mentions MnemeBrain, belief memory, belief graphs, Belnap logic,
  truth states (true/false/both/neither), evidence polarity, or wants to store/query/retract/revise
  beliefs programmatically. Also use when someone asks about WorkingMemoryFrame, confidence ranking,
  conflict policies, the Brain high-level API, or embedding providers for MnemeBrain. Trigger even
  if the user just says "connect to the memory system" or "add beliefs" in a MnemeBrain project context.
---

# MnemeBrain Integration

MnemeBrain is a belief memory system for LLM agents. It stores beliefs backed by an append-only evidence ledger, computes truth states using Belnap's four-valued logic, and supports semantic deduplication and ranked retrieval.

There are two official SDKs. Always guide developers to use these rather than raw HTTP calls:

- **Python**: `pip install mnemebrain` — uses `httpx` under the hood
- **TypeScript**: `npm install mnemebrain` — uses native `fetch`

Both SDKs provide two API levels:
1. **`Brain`** — high-level, experiment-friendly (believe/ask/feedback)
2. **`MnemeBrainClient`** — low-level, full API coverage (all 6 operations + WorkingMemoryFrame)

For full endpoint schemas, data model details, and the REST API reference, read `references/api-reference.md`.

## Core Concepts

### The six operations

| Operation   | Python method              | TS method              | Idempotent? |
|-------------|---------------------------|------------------------|-------------|
| **believe** | `client.believe()`        | `client.believe()`     | No (appends evidence) |
| **retract** | `client.retract()`        | `client.retract()`     | No |
| **explain** | `client.explain()`        | `client.explain()`     | Yes |
| **revise**  | `client.revise()`         | `client.revise()`      | No |
| **search**  | `client.search()`         | `client.search()`      | Yes |
| **list**    | `client.list_beliefs()`   | `client.listBeliefs()` | Yes |

### Belnap truth states

Truth states form a four-valued lattice (not booleans):

- **true** — sufficient support, insufficient attack
- **false** — sufficient attack, insufficient support
- **both** — sufficient support AND attack (conflict exists)
- **neither** — insufficient evidence in either direction

Both SDKs export a `TruthState` enum for type-safe comparisons.

### Evidence model

Every piece of evidence has:
- **polarity**: `"supports"` or `"attacks"` (both SDKs export a `Polarity` enum)
- **weight** (0-1, default 0.7): how strong this evidence is
- **reliability** (0-1, default 0.8): how trustworthy the source is
- **source_ref**: identifies where this evidence came from

Evidence is never deleted, only invalidated via `retract()`.

### Belief types and decay

| Type         | Half-life | Use for                      |
|--------------|-----------|------------------------------|
| `fact`       | 365 days  | Stable knowledge             |
| `preference` | 90 days   | User preferences             |
| `inference`  | 30 days   | Derived conclusions          |
| `prediction` | 3 days    | Time-sensitive predictions   |

Both SDKs export a `BeliefType` enum.

## Python SDK

### Install

```bash
pip install mnemebrain
```

Requires Python 3.10+ and a running MnemeBrain backend.

### Brain (high-level API)

Simplified interface for experiments and quick agent integration:

```python
from mnemebrain import Brain

brain = Brain(agent_id="my-agent", base_url="http://localhost:8000")

# Store a belief — evidence refs are just string identifiers
brain.believe(
    claim="user is vegetarian",
    evidence=["msg_12"],
    confidence=0.9,
)

# Semantic search
result = brain.ask("Is the user vegetarian?")
for belief in result.retrieved_beliefs:
    print(f"{belief.claim} (confidence={belief.confidence:.2f})")
```

`Brain.believe()` auto-creates `EvidenceInput` objects from your string refs, using the confidence value for both weight and reliability. For fine-grained control, use `MnemeBrainClient`.

### MnemeBrainClient (low-level API)

Full control over all operations. Supports context manager for clean connection handling:

```python
from mnemebrain import MnemeBrainClient, EvidenceInput

with MnemeBrainClient(base_url="http://localhost:8000") as client:
    # Store a belief with detailed evidence
    result = client.believe(
        claim="user is vegetarian",
        evidence=[EvidenceInput(
            source_ref="msg_12",
            content="They said no meat please",
            polarity="supports",
            weight=0.8,
            reliability=0.9,
        )],
        belief_type="preference",
        tags=["dietary"],
    )
    # result.id, result.truth_state, result.confidence, result.conflict

    # Explain a belief — returns None if not found
    explanation = client.explain("user is vegetarian")
    if explanation:
        print(f"Supporting: {len(explanation.supporting)}")
        print(f"Attacking: {len(explanation.attacking)}")

    # Search with ranking
    results = client.search(query="dietary preferences", limit=5)
    for hit in results.results:
        print(f"{hit.claim} (sim={hit.similarity:.2f})")

    # List with filters
    page = client.list_beliefs(truth_state="true", belief_type="preference", limit=20)

    # Revise with new evidence
    client.revise(
        belief_id=result.id,
        evidence=EvidenceInput(
            source_ref="msg_50",
            content="confirmed vegetarian",
            polarity="supports",
            weight=0.9,
            reliability=0.95,
        ),
    )

    # Retract evidence
    client.retract(evidence_id="<uuid>")
```

### WorkingMemoryFrame (Python)

```python
with MnemeBrainClient(base_url="http://localhost:8000") as client:
    # Open frame — auto-loads relevant beliefs
    frame = client.frame_open(
        query="should we refactor auth?",
        preload_claims=["auth uses JWT"],
        ttl_seconds=600,
    )

    # Add beliefs mid-reasoning
    client.frame_add(frame.frame_id, "JWT tokens expire after 1 hour")

    # Scratchpad for intermediate steps
    client.frame_scratchpad(frame.frame_id, "step_1", "JWT is well established")

    # Get full context
    ctx = client.frame_context(frame.frame_id)
    print(f"Beliefs: {len(ctx.beliefs)}, Steps: {ctx.step_count}")

    # Commit conclusions back to belief graph
    client.frame_commit(
        frame.frame_id,
        new_beliefs=[{
            "claim": "auth refactor not needed",
            "evidence": [],
            "belief_type": "inference",
        }],
    )

    # Or abandon: client.frame_close(frame.frame_id)
```

## TypeScript SDK

### Install

```bash
npm install mnemebrain
```

### Brain (high-level API)

```typescript
import { Brain } from "mnemebrain";

const brain = new Brain("my-agent", "http://localhost:8000");

// Store a belief
await brain.believe("user is vegetarian", ["msg_12"], 0.9);

// Semantic search
const result = await brain.ask("Is the user vegetarian?");
for (const belief of result.retrievedBeliefs) {
  console.log(`${belief.claim} (confidence=${belief.confidence.toFixed(2)})`);
}
```

Access the underlying client via `brain.rawClient` for full API operations.

### MnemeBrainClient (low-level API)

```typescript
import { MnemeBrainClient, EvidenceInput } from "mnemebrain";

const client = new MnemeBrainClient("http://localhost:8000");

// Store a belief
const result = await client.believe(
  "user is vegetarian",
  [new EvidenceInput({
    sourceRef: "msg_12",
    content: "They said no meat please",
    polarity: "supports",
    weight: 0.8,
    reliability: 0.9,
  })],
  "preference",
  ["dietary"],
);
// result.id, result.truthState, result.confidence, result.conflict

// Explain — returns null if not found
const explanation = await client.explain("user is vegetarian");

// Search
const searchResults = await client.search("dietary preferences", 5);

// List with filters
const page = await client.listBeliefs({
  truthState: "true",
  beliefType: "preference",
  limit: 20,
});

// Revise
await client.revise(
  result.id,
  new EvidenceInput({
    sourceRef: "msg_50",
    content: "confirmed vegetarian",
    polarity: "supports",
  }),
);

// Retract
await client.retract("<evidence-uuid>");
```

### WorkingMemoryFrame (TypeScript)

```typescript
const frame = await client.frameOpen("should we refactor auth?", ["auth uses JWT"], 600);
await client.frameAdd(frame.frameId, "JWT tokens expire after 1 hour");
await client.frameScratchpad(frame.frameId, "step_1", "JWT is well established");
const ctx = await client.frameContext(frame.frameId);
await client.frameCommit(frame.frameId, [
  { claim: "auth refactor not needed", evidence: [], belief_type: "inference" },
]);
// Or abandon: await client.frameClose(frame.frameId);
```

## Key differences between Python and TypeScript SDKs

| Aspect | Python | TypeScript |
|--------|--------|------------|
| Naming | `snake_case` (`frame_open`, `list_beliefs`) | `camelCase` (`frameOpen`, `listBeliefs`) |
| EvidenceInput | Dataclass with `source_ref` | Class with `sourceRef`, needs `new` |
| Response fields | `snake_case` (`truth_state`, `belief_id`) | `camelCase` (`truthState`, `beliefId`) |
| Connection | Context manager (`with ... as client`) | No cleanup needed (uses `fetch`) |
| Explain 404 | Returns `None` | Returns `null` |
| Error type | `httpx.HTTPStatusError` | `MnemeBrainError` (with `.status`) |

## Common Integration Patterns

### Agent that learns from conversations
1. Extract claims from user messages
2. `client.believe()` with evidence from the conversation
3. On future queries, `client.search()` to retrieve relevant beliefs
4. Include beliefs in the LLM prompt context

### Agent that reasons over beliefs
1. `client.frame_open()` with the user's question
2. Review loaded beliefs, add more via `frame_add()`
3. Use `frame_scratchpad()` for intermediate steps
4. `frame_commit()` to persist conclusions

### Conflict resolution workflow
1. `client.search()` with `conflict_policy="surface"`
2. For results where `truth_state == "both"`, call `client.explain()`
3. Present supporting and attacking evidence to the user
4. `client.revise()` with the user's resolution as new evidence

### Search tuning

The `alpha` parameter controls the ranking blend:
- `alpha=1.0` — pure semantic similarity
- `alpha=0.0` — pure confidence
- `alpha=0.7` — default blend (recommended for most use cases)
