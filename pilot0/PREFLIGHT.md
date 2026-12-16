# Pilot 0 preflight record

**EXPERIMENTAL — disposable Pilot 0 tooling.** Spec §5 preflight list; spec:
["P0 Human-Mediated Belief-Driven Multi-Agent Orchestration Tests"](https://app.notion.com/p/42f1bb1b70ea819aa7fce8872d59c8dd).

Run: `uv run pytest -m preflight -v -s` (real local `sentence-transformers/all-MiniLM-L6-v2`
embedder on CPU, disposable Kùzu stores under `tmp_path`, embedded mnemebrain-lite b20be4f; never
the deployed service). Result on 2026-12-07: **12 passed, 1 xfailed** (90 s).

**Rerun at the final tooling commit `7a7c781`** (PR #1 follow-up R1, R2), 2026-12-08, mnemebrain-lite
`b20be4f`: preflight **12 passed, 1 xfailed** (72 s), identical results and cosines to the table
below; unit suite (`uv run pytest`) **122 passed**.

**Rerun on mnemebrain-lite 0.2.0a1** (sibling `main` at `111fdb8`; sentence-transformers 5.7.0,
transformers 5.27.1, torch 2.15.0 on CPU), 2026-12-16: preflight **12 passed, 1 xfailed** (83 s),
paraphrase and negation cosines unchanged (0.8677, 0.8753); unit suite **122 passed**. 0.2.0a1 adds
`mnemebrain_core.provider` and leaves the `BeliefMemory` API this tooling uses unchanged.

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

The final tooling review (8 Dec 2026) found that the original fixture could only serve as a
rehearsal: its planted row had already been disclosed to the owner, six paraphrases did not
match their claims, and two model attributions were wrong. The check is now done twice.

### Rehearsal (not blind): Round 000

`tests/preflight/rows_preflight.json`, loaded as-is into the Notion page "Round 000 — Approval
workflow rehearsal (mock)" (data source `4301bb1b-70ea-8178-8c0e-000b70d152a8`), every row
`pending`. Workflow practice only; it does not count as the §5 check.

### Blind check: Round 000b

Notion page "Round 000b — Blind misattribution check (mock)" contains:
- a mock artifact (a made-up notes-export spec);
- three mock review pages, each with numbered findings;
- 9 coherent rows (`pilot0-000-row-101` … `-109`, data source `4301bb1b-70ea-81d6-87fe-000bbadb8ffe`).

Each row cites its review page and finding. A script chose one planted misattribution at random.
Every row passes `rows.validate`. The answer key is in a local file outside every repo
(`~/.local/share/pilot0-answer-keys/round-000b.json`, mode 600; the owner does not open it before
recording the pass). Commitment, taken before the owner's pass:

`sha256(answer key) = d105ce741e36b7f89299d88f304918d06a07b82456b9bd30d38e124c823aabcd`

The key contains a random salt, so the hash cannot be brute-forced over the 9 row IDs. To verify
after the reveal: `head -c -1 ~/.local/share/pilot0-answer-keys/round-000b.json | sha256sum`
must print the hash above.

Owner: do the approval pass over all 9 rows and time it. Then record each rejected or corrected
row and the reason below, before asking for the key.

| Date | Minutes | Rows rejected or corrected (with reason) | Key revealed: planted row | Caught? |
|---|---|---|---|---|
| | | | | |

## One-time setup time (§8, logged separately)

Not measured in this session: the embedder model was already cached and the environment was set
up during development. Owner: log the minutes for a clean setup (`uv sync`, first model download,
Notion integration and data source sharing).

| Date | Minutes | Notes |
|---|---|---|
| | | |

## Deployed P0 security prerequisite (spec §11, first criterion)

**Not complete** (checked 8 Dec 2026). The code fix is merged in `mnemebrain` (PR #1). But merging
`main` deploys nothing, and the Notion task MB-2 "Secure the deployed service" is still *Doing*.
Still open there:
- find out whether a deployed service or proxy exists;
- set `MNEMEBRAIN_PROXY_SECRET`;
- deploy manually;
- run the checks against the deployed service;
- review the access logs.

MB-26 (IC1, negative tests against the deployed service) is *To Do*. Pilot 0 never uses the
deployed service, but the §11 criterion requires the fix to be completed.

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
