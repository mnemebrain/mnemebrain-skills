# pilot0

**EXPERIMENTAL — disposable Pilot 0 tooling; nothing here is promoted to production.**

Tooling for the Pilot 0 experiment: the spec is the Notion page
["P0 Human-Mediated Belief-Driven Multi-Agent Orchestration Tests"](https://app.notion.com/p/42f1bb1b70ea819aa7fce8872d59c8dd).
It ingests owner-approved review statements into a **local** Kùzu store using embedded
`mnemebrain-lite` (never the deployed MnemeBrain service), and reports truth states and
independent source groups per claim key.

## Setup

```bash
cd pilot0
uv sync
uv run pytest            # unit tests; preflight tests: uv run pytest -m preflight
export NOTION_TOKEN=...  # a Notion integration token (Notion commands only)
```

CPU only: the package sets `CUDA_VISIBLE_DEVICES=""` on import, so the local
sentence-transformers embedder never touches a GPU. The first run downloads the model.

## Per-round sequence

Every command takes `--db PATH` (the local store) and `--state-dir DIR` (default
`./pilot0-state`: `receipts.jsonl`, `acks.jsonl`, `snapshots.jsonl`, `orphan-acks.jsonl`,
`context/`).

1. **Scribe pass:** run the `pilot0-scribe` skill (`scribe/SKILL.md`) for round `NNN`. It writes
   `pending` rows to the round's Scribe proposal data source and nothing else.
2. **Neighbours:** `pilot0 neighbours --data-source DS_ID` fills `Nearest claims` on pending
   NEW-key rows (the store's nearest claims, plus similar pending NEW rows of the same batch), so
   the owner sees likely duplicates before approving.
3. **Owner approval** in Notion: set `Approval` to `approved`, `corrected` or `rejected`.
4. **Intake:** `pilot0 intake --data-source DS_ID`. Exit 0 ok, 1 some rows rejected-invalid,
   3 halted (the halting receipt is printed; fix it and rerun, intake is idempotent).
5. **Writeback**, if any failed: `pilot0 writeback` retries from the receipt log; it never
   re-runs intake.
6. **Audit:** `pilot0 audit` must print `audit: clean`. Inspected orphan evidence nodes are
   acknowledged with `pilot0 audit --ack-orphan EVIDENCE_ID`. An approved row that intake
   rejected (`rejected-invalid`) keeps the audit unclean until a corrected row with the same
   intake ID is accepted, or the owner records it as resolved with
   `pilot0 audit --ack-rejected INTAKE_ID`. A rerun that finds an already-ingested row re-checks
   it and halts (`stopped-readback`) if it is misplaced; retracting the misplaced item clears it.
7. **Read states:** `pilot0 query KEY… --snapshot` (diagnostic output; snapshots feed the decay
   check).
8. **Reviewer context** for condition C: `pilot0 context --round NNN --reviewer PRODUCER
   --condition C --reconciled KEY…`, only once the round's reconciliation, including retractions,
   is done. It refuses (exit 4) after an incomplete intake run or an unclean audit, and writes a
   frozen package `context/NNN-PRODUCER-C.json` (text, length, SHA-256, exact IDs) that is never
   overwritten.

## Known limitations

- Condition C context (`pilot0 context`) lists claims, truth states, producers, derivation
  methods, primary sources and intake IDs, but not the evidence paraphrases, as the frozen plan
  specifies. If C does worse than B, that may reflect sparse evidence summaries rather than
  belief-driven context as such; record this when interpreting results.

## Notion templates

Page tree per round:

```
Round NNN
├── Artifact
├── Review — Claude
├── Review — ChatGPT
├── Review — Codex
├── Reconciliation
├── Scribe proposal      (inline data source, schema below)
└── Measurements
```

**Claim register** (one data source for the pilot): `Claim key` (title), `Canonical claim`
(rich_text), `Last decision` (rich_text, "disposition · round"), `Status` (select `NEW` /
`active`).

**Scribe proposal** schema. The scribe fills the first block; `pilot0` writes the second.

| Property | Type | Values |
|---|---|---|
| `Intake ID` | title | `pilot0-NNN-row-NNN` |
| `Claim key` | rich_text | dotted lowercase key |
| `NEW key` | checkbox | |
| `Canonical claim` | rich_text | |
| `Stance` | select | `support`, `attack` |
| `Producer` | select | `reviewer-claude`, `reviewer-chatgpt`, `reviewer-codex`, `owner` |
| `Provider` | select | `anthropic`, `openai`, `human` |
| `Model` | rich_text | |
| `Condition` | select | `A`, `B`, `C` |
| `Provenance` | select | `agent-asserted`, `human-confirmed` |
| `Disposition` | select | `confirm-support`, `confirm-attack`, `accept-for-action`, `defer`, `unresolved` |
| `Source ref` | rich_text | |
| `Primary source` | rich_text | |
| `Artifact ID` | rich_text | |
| `Artifact revision` | rich_text | |
| `Observed at` | date | |
| `Derivation method` | select | `document-interpretation`, `static-code-inspection`, `test-execution`, `primary-source-research`, `repeated-assertion`, `context-derived` |
| `Parent refs` | rich_text | comma-separated intake IDs |
| `Context belief refs` | rich_text | comma-separated belief IDs |
| `Paraphrase` | rich_text | |
| `Retracts` | rich_text | intake ID |
| `Retraction reason` | select | `wrong`, `obsolete` |
| `Approval` | select | `pending`, `approved`, `corrected`, `rejected` |
| `Nearest claims` | rich_text | written by `pilot0 neighbours` |
| `Belief ID` | rich_text | written by intake |
| `Truth state` | select | `true`, `false`, `both`, `neither` |
| `Read at` | date | written by intake |
| `Intake outcome` | select | intake outcome |
| `Intake detail` | rich_text | written by intake |

The Notion integration behind `NOTION_TOKEN` needs access to each round's Scribe proposal data
source (share the page with the integration). Property names must match exactly;
`tests/test_docs.py` checks that this README and the scribe skill list every one.
