"""Receipt-driven, idempotent intake (spec §7).

The receipt log is one JSONL file with three kinds of lines:
- {"type": "receipt", ...}: the outcome of one row (see Receipt)
- {"type": "intent", ...}: written immediately before an engine mutation (F14)
- {"type": "run-start" | "run-complete", "run_id", "at"}: run markers (F10)
"""

from __future__ import annotations

import json
import os
import uuid
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import UUID

from mnemebrain_core.models import BeliefType

from pilot0.metadata import EvidenceMeta
from pilot0.rows import ProposalRow, to_evidence_input, validate
from pilot0.store import PilotStore

Outcome = Literal[
    "created",
    "revised",
    "skipped-already-ingested",
    "retracted",
    "already-retracted",
    "rejected-invalid",
    "stopped-collision",
    "stopped-ambiguous-key",
    "stopped-readback",
    "stopped-missing-target",
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def crash_point(name: str) -> None:
    """Preflight hook: exit abruptly at a named point when PILOT0_CRASH_AT says so."""
    if os.environ.get("PILOT0_CRASH_AT") == name:
        os._exit(86)


@dataclass
class Receipt:
    intake_id: str
    outcome: str
    at: str
    belief_id: str | None = None
    truth_state: str | None = None
    read_at: str | None = None
    row_page_id: str | None = None
    detail: str = ""
    retracts: str | None = None
    retraction_reason: str | None = None
    artifact_revision: str | None = None

    @property
    def halts(self) -> bool:
        return self.outcome.startswith("stopped-")


class IntakeHalted(Exception):
    def __init__(self, receipt: Receipt) -> None:
        super().__init__(f"{receipt.intake_id}: {receipt.outcome} {receipt.detail}".strip())
        self.receipt = receipt


class ReceiptLog:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def _write(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(data, sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def _lines(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def append(self, r: Receipt) -> None:
        self._write({"type": "receipt", **asdict(r)})

    def intent(self, row: ProposalRow, kind: str) -> None:
        self._write(
            {
                "type": "intent",
                "intake_id": row.intake_id,
                "kind": kind,
                "claim_key": row.claim_key,
                "retracts": row.retracts,
                "retraction_reason": row.retraction_reason,
                "artifact_revision": row.artifact_revision,
                "at": _now(),
            }
        )

    def run_marker(self, kind: str, run_id: str) -> None:
        self._write({"type": kind, "run_id": run_id, "at": _now()})

    def all(self) -> list[Receipt]:
        names = {f.name for f in fields(Receipt)}
        return [
            Receipt(**{k: v for k, v in d.items() if k in names}) for d in self._lines() if d.get("type") == "receipt"
        ]

    def all_intents(self) -> list[dict]:
        return [d for d in self._lines() if d.get("type") == "intent"]

    def intents(self, intake_id: str) -> list[dict]:
        return [d for d in self._lines() if d.get("type") == "intent" and d["intake_id"] == intake_id]

    def latest(self, intake_id: str) -> Receipt | None:
        matches = [r for r in self.all() if r.intake_id == intake_id]
        return matches[-1] if matches else None

    def last_run_complete(self) -> bool:
        markers = [d for d in self._lines() if d.get("type") in ("run-start", "run-complete")]
        if not markers or markers[-1]["type"] != "run-complete":
            return False
        starts = [d for d in markers if d["type"] == "run-start"]
        return bool(starts) and starts[-1]["run_id"] == markers[-1]["run_id"]


# --- helpers ---------------------------------------------------------------------


def _kind(row: ProposalRow) -> str:
    return "retraction" if row.is_retraction else "evidence"


def _receipt(row: ProposalRow, outcome: str, detail: str = "", **kw) -> Receipt:
    return Receipt(
        intake_id=row.intake_id,
        outcome=outcome,
        at=_now(),
        row_page_id=row.row_page_id,
        detail=detail,
        retracts=row.retracts,
        retraction_reason=row.retraction_reason,
        artifact_revision=row.artifact_revision if row.is_retraction else None,
        **kw,
    )


def _with_state(store: PilotStore, receipt: Receipt, belief_id: UUID | str) -> Receipt:
    belief = store.get(UUID(str(belief_id)))
    receipt.belief_id = str(belief_id)
    if belief is not None:
        state, read_at = store.recompute(belief)
        receipt.truth_state = state.value
        receipt.read_at = read_at.isoformat()
    return receipt


def _identity_conflict(store: PilotStore, row: ProposalRow, log: ReceiptLog) -> str | None:
    """intake_ids are immutable across both kinds and their targets (F10, F14)."""
    for r in log.all():
        if r.intake_id != row.intake_id or r.outcome == "rejected-invalid":
            continue
        if (r.retracts is not None) != row.is_retraction:
            return "intake_id: already used for a different kind of row"
        if row.is_retraction and (r.retracts, r.retraction_reason) != (row.retracts, row.retraction_reason):
            return "intake_id: already used for a different retraction"
    for d in log.intents(row.intake_id):
        if d["kind"] != _kind(row):
            return "intake_id: intent logged for a different kind of row"
        if row.is_retraction and (d["retracts"], d["retraction_reason"]) != (row.retracts, row.retraction_reason):
            return "intake_id: intent logged for a different retraction"
    if row.is_retraction and store.find_evidence(row.intake_id):
        return "intake_id: already carried by an evidence item"
    return None


def _readback(store: PilotStore, row: ProposalRow, belief_id: UUID) -> str | None:
    belief = store.get(belief_id)
    if belief is None:
        return "belief not found"
    if row.claim_key not in belief.tags:
        return f"belief lacks tag {row.claim_key}"
    if belief.belief_type != BeliefType.FACT:
        return f"belief_type is {belief.belief_type.value}"
    found = store.find_evidence(row.intake_id)
    if len(found) != 1:
        return f"intake_id found {len(found)} times"
    if found[0][0].id != belief_id:
        return "intake_id is on another belief"
    return None


# --- intake ----------------------------------------------------------------------


def ingest_row(store: PilotStore, row: ProposalRow, log: ReceiptLog) -> Receipt:
    """Ingest one approved row and log its receipt. A `stopped-*` receipt means halt."""
    errors = validate(row)
    if not errors:
        conflict = _identity_conflict(store, row, log)
        errors = [conflict] if conflict else []
    if errors:
        receipt = _receipt(row, "rejected-invalid", "; ".join(errors))
        log.append(receipt)
        return receipt

    if row.is_retraction:
        return _ingest_retraction(store, row, log)
    return _ingest_evidence(store, row, log)


def _ingest_evidence(store: PilotStore, row: ProposalRow, log: ReceiptLog) -> Receipt:
    ev = to_evidence_input(row)

    # 1. Already ingested? (whole store, not just this key: an earlier silent merge may hide it)
    existing = store.find_evidence(row.intake_id)
    if existing:
        belief, stored = existing[0]
        details = []
        if stored.content != ev.content or stored.polarity.value != ev.polarity:
            details.append("content-differs")
        if row.claim_key not in belief.tags:
            details.append("tag-mismatch")
        # PR review F2: a crash between the receipt and read-back leaves an unverified write, so
        # verify again before skipping. Retracted evidence is exempt: retracting a misplaced item
        # clears the halt (operational recovery). The audit still reports it as an incorrect
        # merge (PR follow-up R2).
        problem = _readback(store, row, belief.id) if stored.valid else None
        if problem:
            receipt = _with_state(store, _receipt(row, "stopped-readback", problem), belief.id)
            log.append(receipt)
            return receipt
        receipt = _with_state(store, _receipt(row, "skipped-already-ingested", "; ".join(details)), belief.id)
        log.append(receipt)
        return receipt

    beliefs = store.beliefs_by_key(row.claim_key)
    if len(beliefs) > 1:
        receipt = _receipt(row, "stopped-ambiguous-key", f"{len(beliefs)} beliefs tagged {row.claim_key}")
        log.append(receipt)
        return receipt

    if beliefs:
        # 2. Existing key: add evidence; no similarity involved.
        belief = beliefs[0]
        if row.canonical_claim != belief.claim:
            receipt = _receipt(row, "rejected-invalid", "canonical_claim: differs from stored claim")
            log.append(receipt)
            return receipt
        log.intent(row, "evidence")
        store.add(belief.id, ev)
        belief_id, outcome, detail = belief.id, "revised", ""
    else:
        # 3. New key: must be marked NEW, and must not collide with another key's claim.
        if not row.is_new_key:
            receipt = _receipt(row, "rejected-invalid", "claim_key: unknown key not marked NEW")
            log.append(receipt)
            return receipt
        collisions = store.similar(row.canonical_claim)
        if collisions:
            detail = ", ".join(f"{', '.join(b.tags) or b.claim} ({sim:.2f})" for b, sim in collisions)
            receipt = _receipt(row, "stopped-collision", detail)
            log.append(receipt)
            return receipt
        nearest = store.nearest(row.canonical_claim)
        detail = "nearest: " + (
            ", ".join(f"{', '.join(b.tags) or b.claim} ({sim:.2f})" for b, sim in nearest) or "none"
        )
        log.intent(row, "evidence")
        belief_id = store.create(row.canonical_claim, row.claim_key, ev)
        outcome = "created"

    crash_point("after-engine-write")
    receipt = _with_state(store, _receipt(row, outcome, detail), belief_id)
    log.append(receipt)
    crash_point("after-receipt")

    problem = _readback(store, row, belief_id)
    if problem:
        receipt = _with_state(store, _receipt(row, "stopped-readback", problem), belief_id)
        log.append(receipt)
    return receipt


def _ingest_retraction(store: PilotStore, row: ProposalRow, log: ReceiptLog) -> Receipt:
    """Retract the evidence item carrying `row.retracts` (wrong or obsolete, spec §6).

    lite stores no retraction reason: the receipt (and the Notion row) is its record.
    """
    targets = store.find_evidence(row.retracts)
    if not targets:
        receipt = _receipt(row, "stopped-missing-target", f"no evidence carries {row.retracts}")
        log.append(receipt)
        return receipt
    belief, evidence = targets[0]
    meta = EvidenceMeta.from_source_ref(evidence.source_ref)
    if meta is None or meta.claim_key != row.claim_key:
        receipt = _with_state(store, _receipt(row, "stopped-readback", "retract-key-mismatch"), belief.id)
        log.append(receipt)
        return receipt
    if not evidence.valid:
        # Already retracted, possibly by an earlier run interrupted before its receipt
        # (or inside lite's two-step retract): complete the record, change nothing.
        receipt = _with_state(store, _receipt(row, "already-retracted"), belief.id)
        log.append(receipt)
        return receipt

    before = {ev.id: ev.valid for ev in belief.evidence if ev.id != evidence.id}
    log.intent(row, "retraction")
    store.retract(evidence.id)

    crash_point("after-engine-write")
    receipt = _with_state(store, _receipt(row, "retracted"), belief.id)
    log.append(receipt)
    crash_point("after-receipt")

    after = store.get(belief.id)
    problem = None
    if after is None:
        problem = "belief not found"
    else:
        validity = {ev.id: ev.valid for ev in after.evidence}
        if validity.get(evidence.id) is not False:
            problem = "retracted evidence is still valid"
        elif any(validity.get(ev_id) != valid for ev_id, valid in before.items()):
            problem = "retraction changed other evidence"
    if problem:
        receipt = _with_state(store, _receipt(row, "stopped-readback", problem), belief.id)
        log.append(receipt)
    return receipt


def ingest(
    store: PilotStore,
    rows: Iterable[ProposalRow],
    log: ReceiptLog,
    writeback: Callable[[Receipt], None] | None = None,
) -> list[Receipt]:
    """Ingest approved rows. Halts on any stopped-* outcome.

    Order: retractions of evidence already in the store, then evidence rows, then retractions of
    evidence added by this batch. A corrective retraction of a misplaced item therefore runs
    before that item's still-approved row, which would otherwise halt first (PR follow-up R2).
    """
    approved = [r for r in rows if r.approval in ("approved", "corrected")]
    if not approved:
        return []
    retractions = [r for r in approved if r.is_retraction]
    early = [r for r in retractions if store.find_evidence(r.retracts)]
    late = [r for r in retractions if r not in early]
    ordered = early + [r for r in approved if not r.is_retraction] + late
    run_id = uuid.uuid4().hex
    log.run_marker("run-start", run_id)
    receipts: list[Receipt] = []
    for row in ordered:
        receipt = ingest_row(store, row, log)
        receipts.append(receipt)
        if writeback is not None:
            try:
                writeback(receipt)
            except Exception:  # noqa: BLE001 - a writeback failure never stops intake; retried later
                pass
        if receipt.halts:
            raise IntakeHalted(receipt)
    log.run_marker("run-complete", run_id)
    return receipts
