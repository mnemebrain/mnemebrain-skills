# Pilot 0 preflight record

**EXPERIMENTAL — disposable Pilot 0 tooling.** Spec §5 preflight list; spec:
["P0 Human-Mediated Belief-Driven Multi-Agent Orchestration Tests"](https://app.notion.com/p/42f1bb1b70ea819aa7fce8872d59c8dd).

Run: `uv run pytest -m preflight -v -s` (real local `sentence-transformers/all-MiniLM-L6-v2`
embedder on CPU, disposable Kùzu stores under `tmp_path`, embedded mnemebrain-lite b20be4f; never
the deployed service). Result on 2026-12-07: **12 passed, 1 xfailed** (90 s).

**Rerun at the final tooling commit `7a7c781`** (PR #1 follow-up R1, R2), 2026-12-08, mnemebrain-lite
`b20be4f`: preflight **12 passed, 1 xfailed** (72 s), identical results and cosines to the table
below; unit suite (`uv run pytest`) **122 passed**.

**Round 1 must not start until the owner has reviewed this record and completed the manual item
below.** Material preflight problems return to the owner before round 1 (spec §5).

## Results

| # | §5 item | Test | Result | Evidence (test output) | Date |
|---|---|---|---|---|---|
| 1 | Four truth states reachable | `test_four_truth_states` | PASS | `{'pilot.intake.log.first': 'true', 'pilot.context.regenerated': 'false', 'pilot.writeback.aborts': 'both', 'pilot.keys.from.similarity': 'neither'}` | 2026-12-07 |
| 2 | All-retracted distinguishable from never-created | `test_all_retracted_distinguishable_from_never_created` | PASS | retracted key: state `neither`, `retracted = [pilot0-000-row-005]`; unknown key: `None` | 2026-12-07 |
| 3a | Killed intake is idempotent: after engine write | `test_killed_intake_is_idempotent[after-engine-write]` | PASS | crash exit 86; rerun exit 0: `pilot0-000-row-010 skipped-already-ingested true`; evidence count 1; audit clean | 2026-12-07 |
| 3b | … after receipt | `test_killed_intake_is_idempotent[after-receipt]` | PASS | crash exit 86; rerun exit 0: `pilot0-000-row-010 skipped-already-ingested true`; evidence count 1; audit clean | 2026-12-07 |
| 3c | … inside lite's upsert (F10) | `test_killed_intake_is_idempotent[mid-upsert]` | PASS | crash exit 86; rerun exit 0: `pilot0-000-row-010 revised true`; visible evidence 1; audit: exactly 1 orphan evidence node, no duplicates | 2026-12-07 |
| 3d | … Notion writeback fails | `test_failed_writeback_is_idempotent` | PASS | 503 → 1 pending; `retry_writebacks` → `(1, 0)`; evidence count 1 | 2026-12-07 |
| 4 | Killed retraction is idempotent (F10) | `test_killed_retraction_is_idempotent` | PASS | crash exit 86 after `update_evidence`; rerun exit 0: `pilot0-000-row-012 already-retracted neither`; recomputed state = evidence = `neither`; audit clean | 2026-12-07 |
| 5 | Retraction reusing an unreceipted intake_id rejected (F14) | `test_retraction_after_unreceipted_write_rejected` | PASS | exit 1: `pilot0-000-row-010 rejected-invalid - intake_id: intent logged for a different kind of row` | 2026-12-07 |
| 6 | Paraphrase and negation stopped by the pre-write check | `test_paraphrase_and_negation_stopped` | **XFAIL** (characterisation, not a criterion since spec §5 rev. 7 Dec 2026) | both rows `created` under new keys; cosines below | 2026-12-07 |
| 7 | Paraphrase and negation surfaced before approval (F7, revised §5 criterion) | `test_neighbours_surface_paraphrase_and_negation` | PASS | `nearest` returns the canonical belief first for both (0.8677, 0.8753) | 2026-12-07 |
| 8 | Same-batch NEW claims shown next to each other (F15) | `test_neighbours_compare_pending_new_rows` | PASS | p1: `pending: veyract.memory.every.agent · 0.85 · …`; p2: `pending: veyract.memory.mediated.by · 0.85 · …` | 2026-12-07 |
| 9 | Every belief FACT and tagged | `test_every_belief_fact_and_tagged` | PASS | `audit(...).clean` on the scripted store | 2026-12-07 |
| 10 | Query state matches `explain` | `test_query_matches_explain` | PASS | 4/4 beliefs: `report().state == explain().truth_state` | 2026-12-07 |
| 11 | Misattribution caught at approval (manual) | — | **PENDING — owner** | see below | — |

## Measured cosines (MiniLM, CPU)

Canonical: "Veyract mediates all agent access to memory."

| Text | Cosine | Threshold | Pre-write check |
|---|---|---|---|
| Paraphrase: "All agent memory access in Veyract is mediated." | 0.8677 | 0.92 | not stopped (created) |
| Negation: "Veyract does not mediate agent access to memory." | 0.8753 | 0.92 | not stopped (created) |
| Same-batch NEW pair: "All agent memory access is mediated by Veyract." / "Veyract mediates every agent's access to memory." | 0.85 | — | shown as `pending:` neighbours |

The negation scores *higher* than the paraphrase: embedding similarity cannot tell agreement from
contradiction, which is why claim identity comes from the claim key, not from similarity.

## Manual check: misattribution caught at approval

`tests/preflight/rows_preflight.json` contains `pilot0-000-row-099`, attributed to
`reviewer-codex` but with `Source ref` = `notion:round-000/Review — Claude#block-17` (the Claude
review page). It is `pending`, so intake never ingests it (checked in `test_four_truth_states`).

Owner: load these rows into a mock Scribe proposal data source, do an approval pass, and record
here whether row 099 was rejected.

| Date | Row 099 rejected? | Notes |
|---|---|---|
| | | |

## One-time setup time (§8, logged separately)

Not measured in this session: the embedder model was already cached and the environment was set
up during development. Owner: log the minutes for a clean setup (`uv sync`, first model download,
Notion integration and data source sharing).

| Date | Minutes | Notes |
|---|---|---|
| | | |

## Finding for owner

From the plan's Review Focus (recorded 2026-12-07, before any code):

> with the real MiniLM embedder, the canonical claim "Veyract mediates all agent access to
> memory." scores 0.868 against the paraphrase "All agent memory access in Veyract is mediated."
> and 0.875 against the negation "Veyract does not mediate agent access to memory.". Both are below
> 0.92, so preflight item "paraphrase and negation are stopped by the pre-write check" (§5) is
> expected to **fail**.

Measured: 0.8677 and 0.8753, as predicted. The threshold and the texts were not changed. Under the
spec as revised on 7 Dec 2026, the criterion is "surfaced before approval and mapped to the
existing key" (items 7 and 8: PASS), and go/no-go requires zero detected unresolved semantic claim
splits. Spec rule: material preflight problems return to the owner before round 1.
