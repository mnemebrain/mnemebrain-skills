"""Query helper (spec §7): beliefs by claim_key, recomputed state, independent source groups."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from mnemebrain_core.engine import effective_weight
from mnemebrain_core.models import Polarity

from pilot0.metadata import EvidenceMeta
from pilot0.store import PilotStore

# Derivations that restate someone else's statement: they must name what they restate.
_RESTATEMENTS = ("context-derived", "repeated-assertion")


@dataclass
class SideSummary:
    count: int = 0
    effective_weight: float = 0.0
    independent_groups: int = 0
    unknown_provenance: int = 0
    items: list[EvidenceMeta] = field(default_factory=list)
    provenance_issues: list[str] = field(default_factory=list)


@dataclass
class BeliefReport:
    claim_key: str
    belief_id: str
    claim: str
    belief_type: str
    state: str
    stored_state: str
    read_at: str
    support: SideSummary
    attack: SideSummary
    retracted: list[EvidenceMeta]


def _roots(meta: EvidenceMeta, index: dict[str, EvidenceMeta]) -> tuple[set[str], str | None]:
    """Primary sources at the leaves of meta's ancestry, or (empty, issue) for unknown provenance."""
    if meta.derivation_method in _RESTATEMENTS and not meta.parent_refs:
        return set(), f"unlinked-repeat:{meta.intake_id}"
    roots: set[str] = set()
    on_path: set[str] = set()
    done: set[str] = set()

    def walk(m: EvidenceMeta) -> str | None:
        if m.intake_id in on_path:
            return f"cycle:{meta.intake_id}"
        if m.intake_id in done:
            return None
        if m is not meta and m.derivation_method in _RESTATEMENTS and not m.parent_refs:
            return f"unlinked-repeat:{m.intake_id}"
        if not m.parent_refs:
            roots.add(m.primary_source)
            done.add(m.intake_id)
            return None
        on_path.add(m.intake_id)
        for parent_id in m.parent_refs:
            parent = index.get(parent_id)
            if parent is None:
                return f"missing-parent:{parent_id}"
            issue = walk(parent)
            if issue:
                return issue
        on_path.discard(m.intake_id)
        done.add(m.intake_id)
        return None

    issue = walk(meta)
    return (set(), issue) if issue else (roots, None)


def independent_groups(items: list[EvidenceMeta], index: dict[str, EvidenceMeta]) -> tuple[int, int, list[str]]:
    """(independent groups, unknown provenance, issues) for one side of a belief (architecture N5, F9).

    Items whose ancestry is broken (missing parent, cycle, unlinked restatement) are unknown
    provenance: counted and listed, never grouped. The rest are grouped by union-find: two
    items share a group when their root primary-source sets intersect.
    """
    issues: list[str] = []
    known: list[set[str]] = []
    for meta in items:
        roots, issue = _roots(meta, index)
        if issue:
            issues.append(issue)
        else:
            known.append(roots)

    parent = list(range(len(known)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(known)):
        for j in range(i + 1, len(known)):
            if known[i] & known[j]:
                parent[find(i)] = find(j)
    groups = len({find(i) for i in range(len(known))})
    return groups, len(items) - len(known), issues


def _index(store: PilotStore) -> dict[str, EvidenceMeta]:
    index: dict[str, EvidenceMeta] = {}
    for belief in store.all_beliefs():
        for ev in belief.evidence:
            meta = EvidenceMeta.from_source_ref(ev.source_ref)
            if meta is not None:
                index[meta.intake_id] = meta
    return index


def report(store: PilotStore, claim_key: str) -> BeliefReport | None:
    """None when the key was never created. A key with all evidence retracted is `neither`
    with a non-empty `retracted` list, so the two cases stay distinguishable (spec §5)."""
    beliefs = store.beliefs_by_key(claim_key)
    if not beliefs:
        return None
    if len(beliefs) > 1:
        raise ValueError(f"{len(beliefs)} beliefs carry the tag {claim_key}")
    belief = beliefs[0]
    state, read_at = store.recompute(belief)
    index = _index(store)

    sides = {Polarity.SUPPORTS: SideSummary(), Polarity.ATTACKS: SideSummary()}
    retracted: list[EvidenceMeta] = []
    for ev in belief.evidence:
        meta = EvidenceMeta.from_source_ref(ev.source_ref)
        if meta is None:
            continue
        if not ev.valid:
            retracted.append(meta)
            continue
        side = sides[ev.polarity]
        side.count += 1
        side.effective_weight += effective_weight(ev, belief.belief_type)
        side.items.append(meta)
    for side in sides.values():
        side.independent_groups, side.unknown_provenance, side.provenance_issues = independent_groups(side.items, index)

    return BeliefReport(
        claim_key=claim_key,
        belief_id=str(belief.id),
        claim=belief.claim,
        belief_type=belief.belief_type.value,
        state=state.value,
        stored_state=belief.truth_state.value,
        read_at=read_at.isoformat(),
        support=sides[Polarity.SUPPORTS],
        attack=sides[Polarity.ATTACKS],
        retracted=retracted,
    )


def format_report(r: BeliefReport) -> str:
    lines = [
        f"{r.claim_key}  belief {r.belief_id}",
        f"  claim: {r.claim}",
        f"  state: {r.state}  (read at {r.read_at})"
        + (f"  stored state: {r.stored_state}" if r.stored_state != r.state else ""),
    ]
    for name, side in (("support", r.support), ("attack", r.attack)):
        lines.append(
            f"  {name}: raw: {side.count}  Σ effective weight: {side.effective_weight:.3f}"
            f"  independent groups: {side.independent_groups}  unknown provenance: {side.unknown_provenance}"
        )
        for m in side.items:
            lines.append(f"    {m.producer}  {m.derivation_method}  {m.primary_source}  {m.intake_id}")
        for issue in side.provenance_issues:
            lines.append(f"    ! {issue}")
    if r.retracted:
        lines.append(f"  retracted: {len(r.retracted)}  " + ", ".join(m.intake_id for m in r.retracted))
    return "\n".join(lines)


def append_snapshot(path: Path, r: BeliefReport) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    active = [m.intake_id for m in r.support.items + r.attack.items]
    entry = {
        "claim_key": r.claim_key,
        "belief_id": r.belief_id,
        "state": r.state,
        "read_at": r.read_at,
        "active_intake_ids": active,
    }
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
