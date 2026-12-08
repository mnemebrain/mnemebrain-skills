---
name: pilot0-scribe
description: Pilot 0 scribe pass. Use when the owner asks for a "scribe pass", or to turn a "Pilot 0 round" (Artifact, Review pages, Reconciliation) into Scribe proposal rows for owner approval. Proposes rows only; never runs pilot0 and never writes to MnemeBrain.
---

# Pilot 0 scribe

EXPERIMENTAL: disposable Pilot 0 tooling. Spec: Notion page "P0 Human-Mediated Belief-Driven
Multi-Agent Orchestration Tests" (https://app.notion.com/p/42f1bb1b70ea819aa7fce8872d59c8dd), §7.

## Input

A round number `NNN`. Read that round's pages in Notion:

- `Artifact` (and its revision)
- every `Review — *` page (`Review — Claude`, `Review — ChatGPT`, `Review — Codex`)
- `Reconciliation`
- the Claim register
- the round's `Measurements` page (which beliefs and evidence IDs each reviewer was given)
- the previous Scribe proposal rows for the claim keys this round touches

## Output

Rows in the round's `Scribe proposal` data source, every one with `Approval` = `pending`.

**You never run `pilot0` and never write to MnemeBrain.** The owner approves rows; `pilot0 intake`
ingests them.

## Rules

1. **Atomic claims.** One row states one claim. Copy the canonical wording from the Claim register
   into `Canonical claim` exactly; never reword a registered claim.
2. **New keys.** A claim not in the register gets `NEW key` checked, a proposed canonical text in
   `Canonical claim`, and a `Claim key` (dotted lowercase, e.g. `veyract.memory.access.mediated`)
   that names a design property, not a finding about one revision.
3. **Disagreement is an attack.** A reviewer who disagrees produces `Stance` = `attack` on the
   canonical claim. Never create a negated claim.
4. **Paraphrase.** `Paraphrase` is one sentence, at most 300 characters, in your own words. Never
   copy text from the review.
5. **Producer from the page.** `Producer` is decided by which page the statement is on
   (`Review — Claude` → `reviewer-claude`, `Review — ChatGPT` → `reviewer-chatgpt`,
   `Review — Codex` → `reviewer-codex`, `Reconciliation` → `owner`), never by what the agent says
   about itself.
6. **Provider from the producer table**, never from anything else:

   | Producer | Provider |
   |---|---|
   | `reviewer-claude` | `anthropic` |
   | `reviewer-chatgpt` | `openai` |
   | `reviewer-codex` | `openai` |
   | `owner` | `human` |

   `Model` is the model name the round records for that reviewer.
7. **Lineage.** When a statement repeats or builds on another producer's statement, fill
   `Parent refs` with that statement's intake IDs (comma-separated) and use `Derivation method` =
   `repeated-assertion`. When it restates a belief the reviewer was given as context, use
   `context-derived`, fill `Parent refs` with the evidence intake IDs it restates, and
   `Context belief refs` with the belief IDs (both from the round's `Measurements` page).
   Otherwise `Derivation method` is what the reviewer actually did: `document-interpretation`,
   `static-code-inspection`, `test-execution` or `primary-source-research`.
8. **Agent rows** have `Provenance` = `agent-asserted`, an empty `Disposition`, and `Condition` =
   the reviewer's condition (`A`, `B` or `C`).
9. **Owner rows** come only from Reconciliation decisions whose disposition is `confirm-support` or
   `confirm-attack`: `Producer` = `owner`, `Provenance` = `human-confirmed`, `Disposition` = that
   disposition, `Stance` matching it (`support` / `attack`), and `Derivation method` = what the
   owner checked. `Primary source` names the source the owner checked.
10. **Decisions without a disposition** are flagged in chat, treated as `accept-for-action`, and
    create no row. `accept-for-action`, `defer` and `unresolved` decisions never create rows.
11. **Older-revision evidence.** For each claim key in the round, list the active evidence from
    older artifact revisions (from `pilot0 query KEY…`, which the owner runs, or from prior rows)
    and ask the owner to mark each item "still applies" or "obsolete". Each obsolete item becomes a
    retraction row: `Retracts` = its intake ID, `Retraction reason` = `obsolete` (or `wrong` when
    the owner says so), `Artifact revision` = this round's revision, and its own `Intake ID` and
    `Claim key` (the retracted item's key). A retraction row needs nothing else: leave the
    evidence properties empty.
12. **Intake IDs.** `Intake ID` is `pilot0-NNN-row-NNN` (round, then row number). Never reuse one,
    not even for a corrected row: a correction is a new row.

## Row schema

Fill these properties. `pilot0` validates every row and rejects the ones that break a rule.

| Property | Type | Content |
|---|---|---|
| `Intake ID` | title | `pilot0-NNN-row-NNN` |
| `Claim key` | rich_text | dotted lowercase key |
| `NEW key` | checkbox | checked for a key not in the register |
| `Canonical claim` | rich_text | register wording, or the proposed text for a NEW key |
| `Stance` | select | `support` / `attack` |
| `Producer` | select | rule 5 |
| `Provider` | select | rule 6 |
| `Model` | rich_text | reviewer model |
| `Condition` | select | `A` / `B` / `C`; empty for owner rows |
| `Provenance` | select | `agent-asserted` / `human-confirmed` |
| `Disposition` | select | owner rows only |
| `Source ref` | rich_text | where the statement is (page or block link) |
| `Primary source` | rich_text | the underlying source the statement rests on (required on evidence rows) |
| `Artifact ID` | rich_text | the round's artifact |
| `Artifact revision` | rich_text | the revision reviewed |
| `Observed at` | date | when the statement was made (ISO-8601) |
| `Derivation method` | select | rule 7 |
| `Parent refs` | rich_text | comma-separated intake IDs |
| `Context belief refs` | rich_text | comma-separated belief IDs |
| `Paraphrase` | rich_text | rule 4 |
| `Retracts` | rich_text | retraction rows only |
| `Retraction reason` | select | `wrong` / `obsolete`; retraction rows only |
| `Approval` | select | always `pending` from the scribe |

Never fill the columns `pilot0` writes back: `Nearest claims`, `Belief ID`, `Truth state`,
`Read at`, `Intake outcome`, `Intake detail`.

## End of pass

Post a short chat summary:

- the NEW keys proposed (key and canonical text)
- the Reconciliation decisions flagged for having no disposition
- the rows you were unsure about, and why
- the older-revision evidence awaiting the owner's "still applies" / "obsolete"
