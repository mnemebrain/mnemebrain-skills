# MnemeBrain API Reference

> **Version:** 1.0.0-alpha | **Base URL:** `http://localhost:8000` | **Content-Type:** `application/json`

## Table of Contents

1. [SDK Packages](#sdk-packages)
2. [Server Setup](#server-setup)
3. [Python SDK Models](#python-sdk-models)
4. [TypeScript SDK Models](#typescript-sdk-models)
5. [REST Endpoints](#rest-endpoints) (for when you need raw HTTP)
6. [WorkingMemoryFrame Endpoints](#workingmemoryframe-endpoints)
7. [Data Model](#data-model)
8. [Embedding Providers](#embedding-providers)
9. [Benchmark Suite](#benchmark-suite)

---

## SDK Packages

**Always prefer the SDKs over raw REST calls.**

### Python (`mnemebrain` on PyPI — v1.0.0a2)

```bash
pip install mnemebrain
```

Exports: `Brain`, `MnemeBrainClient`, `EvidenceInput`, `BeliefResult`, `ExplanationResult`, `SearchResponse`, `SearchResult`, `BeliefListResponse`, `BeliefListItem`, `FrameOpenResult`, `FrameContextResult`, `FrameCommitResult`, `BeliefSnapshot`, `AskResult`, `RetrievedBelief`, `TruthState`, `BeliefType`, `Polarity`

### TypeScript (`mnemebrain` on npm — v1.0.0-alpha.1)

```bash
npm install mnemebrain
```

Exports same types in camelCase. `EvidenceInput` is a class (use `new EvidenceInput({...})`).

---

## Python SDK Models

All models are dataclasses:

- `EvidenceInput(source_ref, content, polarity="supports", weight=0.7, reliability=0.8, scope=None)` — has `.to_dict()`
- `BeliefResult(id, truth_state, confidence, conflict)`
- `EvidenceDetail(id, source_ref, content, polarity, weight, reliability, scope)`
- `ExplanationResult(claim, truth_state, confidence, supporting, attacking, expired)`
- `SearchResult(belief_id, claim, truth_state, confidence, similarity, rank_score)`
- `SearchResponse(results: list[SearchResult])`
- `BeliefListItem(id, claim, belief_type, truth_state, confidence, tag_count, evidence_count, created_at, last_revised)`
- `BeliefListResponse(beliefs, total, offset, limit)`
- `BeliefSnapshot(belief_id, claim, truth_state, confidence, belief_type, evidence_count, conflict)`
- `FrameOpenResult(frame_id, beliefs_loaded, conflicts, snapshots)`
- `FrameContextResult(query, beliefs, scratchpad, conflicts, step_count)`
- `FrameCommitResult(frame_id, beliefs_created, beliefs_revised)`
- `RetrievedBelief(claim, confidence, similarity)` — simplified for `Brain.ask()`
- `AskResult(query_id, retrieved_beliefs)`

Enums: `TruthState(TRUE, FALSE, BOTH, NEITHER)`, `BeliefType(FACT, PREFERENCE, INFERENCE, PREDICTION)`, `Polarity(SUPPORTS, ATTACKS)`

---

## TypeScript SDK Models

All interfaces (except `EvidenceInput` which is a class):

- `EvidenceInput({ sourceRef, content, polarity?, weight?, reliability?, scope? })` — class, has `.toDict()`
- `BeliefResult { id, truthState, confidence, conflict }`
- `EvidenceDetail { id, sourceRef, content, polarity, weight, reliability, scope? }`
- `ExplanationResult { claim, truthState, confidence, supporting, attacking, expired }`
- `SearchResult { beliefId, claim, truthState, confidence, similarity, rankScore }`
- `SearchResponse { results: SearchResult[] }`
- `BeliefListItem { id, claim, beliefType, truthState, confidence, tagCount, evidenceCount, createdAt, lastRevised }`
- `BeliefListResponse { beliefs, total, offset, limit }`
- `BeliefSnapshot { beliefId, claim, truthState, confidence, beliefType, evidenceCount, conflict }`
- `FrameOpenResult { frameId, beliefsLoaded, conflicts, snapshots }`
- `FrameContextResult { query, beliefs, scratchpad, conflicts, stepCount }`
- `FrameCommitResult { frameId, beliefsCreated, beliefsRevised }`

Enums: `TruthState`, `BeliefType`, `Polarity`

Error class: `MnemeBrainError` (extends `Error`, has `.status: number`)

---

## Server Setup

```bash
uv sync --extra dev
uv run python -m mnemebrain_core [DB_PATH]
# Default DB_PATH: ./mnemebrain_data
# Listens on 0.0.0.0:8000
```

Health check: `GET /health` returns `{"status": "ok"}`

---

## REST Endpoints

Use these only when you need raw HTTP (e.g., from a language without an SDK, or for debugging). For Python and TypeScript, use the SDKs above.

### POST /believe

Store a belief with evidence. Merges into existing belief if cosine similarity >= 0.92.

**Request:**

| Field          | Type              | Required | Default       |
|----------------|-------------------|----------|---------------|
| `claim`        | string            | Yes      |               |
| `evidence`     | EvidenceInput[]   | Yes      |               |
| `belief_type`  | string            | No       | `"inference"` |
| `tags`         | string[]          | No       | `[]`          |
| `source_agent` | string            | No       | `""`          |

**EvidenceInput:**

| Field         | Type           | Required | Default |
|---------------|----------------|----------|---------|
| `source_ref`  | string         | Yes      |         |
| `content`     | string         | Yes      |         |
| `polarity`    | string         | Yes      |         |
| `weight`      | float (0-1)    | No       | `0.7`   |
| `reliability` | float (0-1)    | No       | `0.8`   |
| `scope`       | string \| null | No       | `null`  |

**Response:** `{"id": "uuid", "truth_state": "true", "confidence": 0.82, "conflict": false}`

**belief_type values:** `fact`, `preference`, `inference`, `prediction`

**polarity values:** `"supports"` or `"attacks"`

---

## POST /retract

Invalidate evidence by ID. Recomputes truth state for all affected beliefs.

**Request:** `{"evidence_id": "uuid"}`

**Response:** Array of `BeliefResponse` for all affected beliefs.

---

## GET /explain

Full justification chain for a belief. Matches by semantic similarity (>= 0.80) or exact claim.

**Query params:** `?claim=<text>`

**Response:**
```json
{
  "claim": "...",
  "truth_state": "true",
  "confidence": 0.82,
  "supporting": [{ "id": "...", "source_ref": "...", "content": "...", "polarity": "supports", "weight": 0.95, "reliability": 1.0, "scope": null }],
  "attacking": [],
  "expired": []
}
```

**Errors:** `404` if no matching belief found.

---

## POST /revise

Add new evidence to an existing belief.

**Request:** `{"belief_id": "uuid", "evidence": {EvidenceInput}}`

**Response:** `BeliefResponse` with recomputed state.

---

## GET /search

Ranked retrieval blending semantic similarity and confidence.

**Query params:**

| Param             | Type   | Default     | Description                                            |
|-------------------|--------|-------------|--------------------------------------------------------|
| `query`           | string | (required)  | Natural language search                                |
| `limit`           | int    | `10`        | Max results                                            |
| `alpha`           | float  | `0.7`       | 1.0 = pure similarity, 0.0 = pure confidence           |
| `conflict_policy` | string | `"surface"` | `surface` / `conservative` / `optimistic`              |

**Conflict policies:**
- `surface`: include BOTH-state beliefs, flag them
- `conservative`: exclude BOTH-state beliefs
- `optimistic`: include BOTH-state beliefs, treat as TRUE

**Response:**
```json
{
  "results": [{
    "belief_id": "...", "claim": "...", "truth_state": "true",
    "confidence": 0.92, "similarity": 0.95, "rank_score": 0.86
  }]
}
```

---

## GET /beliefs

List beliefs with filters, sorted by confidence descending.

**Query params:**

| Param            | Type   | Default |
|------------------|--------|---------|
| `truth_state`    | string |         |
| `belief_type`    | string |         |
| `tag`            | string |         |
| `min_confidence` | float  | `0.0`   |
| `max_confidence` | float  | `1.0`   |
| `limit`          | int    | `50`    |
| `offset`         | int    | `0`     |

`truth_state` and `belief_type` accept comma-separated values.

**Response:**
```json
{
  "beliefs": [{
    "id": "...", "claim": "...", "belief_type": "inference",
    "truth_state": "true", "confidence": 0.92, "tag_count": 2,
    "evidence_count": 3, "created_at": "...", "last_revised": "..."
  }],
  "total": 42, "offset": 0, "limit": 50
}
```

---

## WorkingMemoryFrame Endpoints

Ephemeral context buffer for multi-step reasoning. Frames are in-memory with TTL.

### POST /frame/open

| Field            | Type     | Required | Default |
|------------------|----------|----------|---------|
| `query`          | string   | Yes      |         |
| `preload_claims` | string[] | No       | `[]`    |
| `ttl_seconds`    | int      | No       | `300`   |
| `source_agent`   | string   | No       | `""`    |

**Response:** `{"frame_id": "...", "beliefs_loaded": 5, "conflicts": 1, "snapshots": [...]}`

### POST /frame/{frame_id}/add

**Request:** `{"claim": "..."}`
**Response:** BeliefSnapshot or 404.

### POST /frame/{frame_id}/scratchpad

**Request:** `{"key": "step_1", "value": <any JSON>}`
**Response:** 204

### GET /frame/{frame_id}/context

**Response:** `{"query": "...", "beliefs": [...], "scratchpad": {...}, "conflicts": [...], "step_count": 2}`

### POST /frame/{frame_id}/commit

**Request:** `{"new_beliefs": [{claim, evidence, belief_type, tags}], "revisions": [{belief_id, evidence}]}`
**Response:** `{"frame_id": "...", "beliefs_created": 1, "beliefs_revised": 0}`

### DELETE /frame/{frame_id}

Abandon frame. **Response:** 204

---

## Data Model

### Thresholds

| Threshold         | Value | Purpose                                  |
|--------------------|-------|------------------------------------------|
| Support threshold  | 0.3   | Min weighted support for true/both       |
| Attack threshold   | 0.3   | Min weighted attack for false/both       |
| Dedup similarity   | 0.92  | Merge threshold for believe()            |
| Explain similarity | 0.80  | Match threshold for explain()            |

---

## Embedding Providers

### SentenceTransformers (default)

```python
from mnemebrain_core.providers.embeddings.sentence_transformers import SentenceTransformerProvider
provider = SentenceTransformerProvider()  # uses all-MiniLM-L6-v2
```

### OpenAI

```python
from mnemebrain.providers.embeddings.openai import OpenAIEmbeddingProvider
provider = OpenAIEmbeddingProvider(
    model_name="text-embedding-3-small",
    api_key="sk-...",  # or OPENAI_API_KEY env var
)
```

### Custom

```python
from mnemebrain_core.providers.base import EmbeddingProvider

class MyProvider(EmbeddingProvider):
    def embed(self, text: str) -> list[float]: ...
    def similarity(self, a: list[float], b: list[float]) -> float: ...  # 0.0-1.0
```

---

## Benchmark Suite

### Embedding benchmark
```bash
python -m mnemebrain.benchmark
```
Evaluates duplicate detection: precision, recall, F1, latency, throughput.

### System benchmark
```bash
python -m mnemebrain.benchmark.system_cli
```
22 scenarios across: contradiction, retraction, decay, dedup, extraction, lifecycle.

### Custom MemorySystem

```python
from mnemebrain.benchmark.interface import MemorySystem, Capability

class MySystem(MemorySystem):
    def name(self) -> str: return "my-system"
    def capabilities(self) -> set[Capability]:
        return {Capability.STORE, Capability.QUERY, Capability.RETRACT,
                Capability.EXPLAIN, Capability.CONTRADICTION, Capability.DECAY}
    def store(self, claim, evidence) -> StoreResult: ...
    def query(self, claim) -> list[QueryResult]: ...
    def retract(self, evidence_id) -> RetractResult: ...
    def explain(self, claim) -> ExplainResult: ...
    def set_time_offset_days(self, days) -> None: ...
    def reset(self) -> None: ...
```
