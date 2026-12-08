"""Integrity audit: one check per "must be 0" metric of spec §8 and §11."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from mnemebrain_core.models import BeliefType

from pilot0.intake import Receipt, ReceiptLog
from pilot0.metadata import EvidenceMeta
from pilot0.store import PilotStore


_WRITES = ("created", "revised", "retracted")


@dataclass
class AuditResult:
    duplicate_intake_ids: list[str] = field(default_factory=list)
    # Valid evidence on a belief without its claim_key tag: the belief is still affected.
    tag_mismatches: list[str] = field(default_factory=list)
    # Every evidence item, valid or retracted, ever committed to a belief without its claim_key
    # tag. Retraction repairs the belief but never this record: any entry violates the §11
    # criterion "zero incorrect committed merges" for this store (PR follow-up R2).
    incorrect_merges: list[str] = field(default_factory=list)
    non_fact_beliefs: list[str] = field(default_factory=list)
    untagged_beliefs: list[str] = field(default_factory=list)
    orphan_evidence: list[str] = field(default_factory=list)
    incomplete_run: bool = False
    decay_changes: list[str] = field(default_factory=list)
    unresolved_rejections: list[str] = field(default_factory=list)
    ambiguous_claim_keys: list[str] = field(default_factory=list)
    multi_key_beliefs: list[str] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        return not (
            self.duplicate_intake_ids
            or self.tag_mismatches
            or self.incorrect_merges
            or self.non_fact_beliefs
            or self.untagged_beliefs
            or self.orphan_evidence
            or self.incomplete_run
            or self.decay_changes
            or self.unresolved_rejections
            or self.ambiguous_claim_keys
            or self.multi_key_beliefs
        )


def ack_orphan(path: Path, evidence_id: str) -> None:
    """Record that the owner inspected an orphan evidence node (F13)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"evidence_id": evidence_id, "at": datetime.now(timezone.utc).isoformat()}) + "\n")


def _occurrence(r: Receipt) -> dict:
    return {"intake_id": r.intake_id, "row_page_id": r.row_page_id, "rejected_at": r.at}


def open_rejections(log: ReceiptLog) -> list[Receipt]:
    """Rejected rows not yet superseded, one per (intake_id, Notion page) (PR follow-up R1).

    Each row page is its own obligation: an accepted receipt on one page never resolves a
    rejection on another page that reuses the intake_id. A later accepted receipt on the same
    page does resolve it (the corrected row went through).
    """
    if not log.path.exists():
        return []
    latest: dict[tuple[str, str | None], Receipt] = {}
    for r in log.all():
        latest[(r.intake_id, r.row_page_id)] = r
    return [r for r in latest.values() if r.outcome == "rejected-invalid"]


def _acked_rejections(path: Path | None) -> list[dict]:
    if path is None or not Path(path).exists():
        return []
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def _is_acked(r: Receipt, acks: list[dict]) -> bool:
    occurrence = _occurrence(r)
    return any(all(a.get(k) == v for k, v in occurrence.items()) for a in acks)


def ack_rejection(
    path: Path, log: ReceiptLog, intake_id: str, reason: str, row_page_id: str | None = None
) -> list[dict]:
    """Record that the owner resolved one rejected row outside intake (PR review F1, follow-up R1).

    The acknowledgement is bound to the rejected receipt (intake_id, row page, rejection time),
    so a later rejection of the same row needs a fresh one. Raises ValueError when the reason is
    empty, nothing is open, or several pages are open and none is named.
    """
    if not reason.strip():
        raise ValueError("a resolution reason is required")
    acks = _acked_rejections(path)
    candidates = [r for r in open_rejections(log) if r.intake_id == intake_id and not _is_acked(r, acks)]
    if row_page_id is not None:
        candidates = [r for r in candidates if r.row_page_id == row_page_id]
    if not candidates:
        raise ValueError(f"no unresolved rejection for {intake_id}")
    if len(candidates) > 1:
        pages = ", ".join(str(r.row_page_id) for r in candidates)
        raise ValueError(f"{intake_id} is rejected on several pages ({pages}): name the page")
    entry = {**_occurrence(candidates[0]), "reason": reason.strip(), "at": datetime.now(timezone.utc).isoformat()}
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return [entry]


def _acked(path: Path | None, key: str = "evidence_id") -> set[str]:
    if path is None or not Path(path).exists():
        return set()
    return {json.loads(line)[key] for line in Path(path).read_text().splitlines() if line.strip()}


def _orphans(store: PilotStore) -> list[str]:
    # Second deliberate private access: lite's upsert writes the evidence node and its
    # HAS_EVIDENCE edge separately, so a crash between them leaves a node no belief reaches.
    # lite has no public way to list evidence nodes. Orphans never affect truth states
    # (`get` reads evidence through the edges), but they are reported.
    result = store.memory._store._query(
        "MATCH (e:EvidenceNode) WHERE NOT EXISTS { MATCH (:Belief)-[:HAS_EVIDENCE]->(e) } RETURN e.id"
    )
    ids = []
    while result.has_next():
        ids.append(str(result.get_next()[0]))
    return sorted(ids)


def _ts(value: str) -> datetime:
    return datetime.fromisoformat(value)


def audit(
    store: PilotStore,
    log: ReceiptLog,
    snapshots_path: Path,
    orphan_acks_path: Path | None = None,
    rejection_acks_path: Path | None = None,
) -> AuditResult:
    result = AuditResult()
    beliefs = store.all_beliefs()

    key_counts: Counter[str] = Counter(tag for belief in beliefs for tag in set(belief.tags))
    result.ambiguous_claim_keys = sorted(k for k, n in key_counts.items() if n > 1)
    result.multi_key_beliefs = sorted(str(b.id) for b in beliefs if len(set(b.tags)) > 1)

    # A row whose latest receipt is rejected-invalid was approved but never applied (e.g. a
    # needed retraction): it blocks reviewer context until fixed or acknowledged (PR review F1),
    # per row page and per rejection occurrence (PR follow-up R1).
    rejection_acks = _acked_rejections(rejection_acks_path)
    result.unresolved_rejections = sorted(
        f"{r.intake_id} (page {r.row_page_id or '-'}, rejected {r.at})"
        for r in open_rejections(log)
        if not _is_acked(r, rejection_acks)
    )

    counts: Counter[str] = Counter()
    belief_of: dict[str, str] = {}
    for belief in beliefs:
        if belief.belief_type != BeliefType.FACT:
            result.non_fact_beliefs.append(str(belief.id))
        if not belief.tags:
            result.untagged_beliefs.append(str(belief.id))
        for ev in belief.evidence:
            meta = EvidenceMeta.from_source_ref(ev.source_ref)
            if meta is None:
                continue
            counts[meta.intake_id] += 1
            belief_of[meta.intake_id] = str(belief.id)
            if meta.claim_key not in belief.tags:
                result.incorrect_merges.append(meta.intake_id)
                if ev.valid:
                    result.tag_mismatches.append(meta.intake_id)
    result.duplicate_intake_ids = sorted(i for i, n in counts.items() if n > 1)
    result.tag_mismatches.sort()
    result.incorrect_merges.sort()

    acked = _acked(orphan_acks_path)
    result.orphan_evidence = [o for o in _orphans(store) if o not in acked]
    result.incomplete_run = not log.last_run_complete() if log.path.exists() else False

    # Decay: a state change between two snapshots of a belief with no write to that belief in
    # between. Writes are the receipts that changed something, plus intent lines (written just
    # before every engine mutation, so a crash after the write still counts). Skipped,
    # already-retracted, rejected and stopped receipts wrote nothing (review finding 3).
    changes_at: dict[str, list[datetime]] = defaultdict(list)

    def note(at: str, belief_id: str | None, intake_id: str | None, retracts: str | None) -> None:
        targets = {belief_id} if belief_id else set()
        for ref in (intake_id, retracts):
            if ref and ref in belief_of:
                targets.add(belief_of[ref])
        for bid in targets:
            changes_at[bid].append(_ts(at))

    for r in log.all():
        if r.outcome in _WRITES:
            note(r.at, r.belief_id, None if r.retracts else r.intake_id, r.retracts)
    for d in log.all_intents():
        note(d["at"], None, None if d.get("retracts") else d["intake_id"], d.get("retracts"))

    snapshots: dict[str, list[dict]] = defaultdict(list)
    if Path(snapshots_path).exists():
        for line in Path(snapshots_path).read_text().splitlines():
            if line.strip():
                snap = json.loads(line)
                snapshots[snap["belief_id"]].append(snap)
    for bid, snaps in snapshots.items():
        snaps.sort(key=lambda s: _ts(s["read_at"]))
        for prev, nxt in zip(snaps, snaps[1:], strict=False):
            if prev["state"] == nxt["state"]:
                continue
            lo, hi = _ts(prev["read_at"]), _ts(nxt["read_at"])
            if not any(lo < t <= hi for t in changes_at.get(bid, [])):
                result.decay_changes.append(
                    f"{bid}: {prev['state']} -> {nxt['state']} between {prev['read_at']} and {nxt['read_at']}"
                )
    return result
