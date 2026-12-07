"""Scribe proposal rows (spec §7): validation and conversion to engine input."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, fields
from datetime import datetime
from pathlib import Path

from mnemebrain_core.providers.base import EvidenceInput

from pilot0.metadata import DERIVATION_METHODS, PRODUCERS, WEIGHTS, EvidenceMeta

INTAKE_ID_RE = re.compile(r"^pilot0-\d{3}-row-\d{3}$")
CLAIM_KEY_RE = re.compile(r"^[a-z0-9_]+(\.[a-z0-9_]+)+$")
CONFIRMATIONS = {"confirm-support": "support", "confirm-attack": "attack"}


@dataclass
class ProposalRow:
    intake_id: str
    claim_key: str
    canonical_claim: str
    stance: str
    producer: str
    provider: str
    model: str
    condition: str
    provenance: str
    disposition: str | None
    source_ref: str
    primary_source: str
    artifact_id: str
    artifact_revision: str
    observed_at: str
    derivation_method: str
    parent_refs: list[str] = field(default_factory=list)
    context_belief_refs: list[str] = field(default_factory=list)
    paraphrase: str = ""
    retracts: str | None = None
    retraction_reason: str | None = None
    approval: str = "pending"
    row_page_id: str | None = None
    is_new_key: bool = False

    @property
    def round(self) -> str:
        return self.intake_id.rsplit("-row-", 1)[0]

    @property
    def is_retraction(self) -> bool:
        return self.retracts is not None


def validate(row: ProposalRow) -> list[str]:
    """Return one error per broken rule, each starting with the field name; [] means valid."""
    errors: list[str] = []
    if not INTAKE_ID_RE.match(row.intake_id or ""):
        errors.append("intake_id: must match pilot0-NNN-row-NNN")
    if row.retracts is not None and not INTAKE_ID_RE.match(row.retracts):
        errors.append("retracts: must match pilot0-NNN-row-NNN")
    if not CLAIM_KEY_RE.match(row.claim_key or ""):
        errors.append("claim_key: must be a dotted lowercase key")
    if row.is_retraction:
        # A retraction writes no evidence: only its own fields apply (review finding 2), so an
        # owner may retract without inventing a stance, disposition or paraphrase.
        if row.retraction_reason not in ("wrong", "obsolete"):
            errors.append("retraction_reason: must be wrong or obsolete")
        if not row.artifact_revision:
            errors.append("artifact_revision: required for a retraction")
        return errors

    if row.stance not in ("support", "attack"):
        errors.append("stance: must be support or attack")

    if row.producer not in PRODUCERS:
        errors.append(f"producer: unknown producer {row.producer!r}")
    elif row.provider != PRODUCERS[row.producer]:
        errors.append(f"provider: {row.producer} is provided by {PRODUCERS[row.producer]}")

    # Anti-laundering (spec §2, §6): only the owner confirms, and only through a confirming disposition.
    if row.provenance not in WEIGHTS:
        errors.append(f"provenance: unknown provenance {row.provenance!r}")
    elif row.provenance == "human-confirmed":
        if row.producer != "owner":
            errors.append("provenance: human-confirmed requires producer owner")
        if row.disposition not in CONFIRMATIONS:
            errors.append("disposition: human-confirmed requires confirm-support or confirm-attack")
        elif row.stance != CONFIRMATIONS[row.disposition]:
            errors.append(f"stance: {row.disposition} requires stance {CONFIRMATIONS[row.disposition]}")
    else:
        if row.producer == "owner":
            errors.append("provenance: owner rows are human-confirmed")
        if row.disposition:
            errors.append("disposition: must be empty for agent-asserted rows")

    if row.derivation_method not in DERIVATION_METHODS:
        errors.append("derivation_method: required, one of " + ", ".join(DERIVATION_METHODS))
    elif row.derivation_method == "context-derived" and not row.parent_refs:
        errors.append("parent_refs: context-derived requires parent_refs")

    if row.producer != "owner" and row.condition not in ("A", "B", "C"):
        errors.append("condition: must be A, B or C")
    elif row.producer == "owner" and row.condition not in ("", "A", "B", "C"):
        errors.append("condition: must be empty, A, B or C")

    try:
        datetime.fromisoformat(row.observed_at)
    except (TypeError, ValueError):
        errors.append("observed_at: must be ISO-8601")

    if not row.paraphrase:
        errors.append("paraphrase: required")
    elif "\n" in row.paraphrase or len(row.paraphrase) > 300:
        errors.append("paraphrase: one line, at most 300 characters")

    if not row.primary_source:
        # An empty source would form (or merge) independent groups by accident.
        errors.append("primary_source: required")
    return errors


def to_meta(row: ProposalRow) -> EvidenceMeta:
    return EvidenceMeta(
        intake_id=row.intake_id,
        claim_key=row.claim_key,
        producer=row.producer,
        provider=row.provider,
        model=row.model,
        round=row.round,
        condition=row.condition,
        source_ref=row.source_ref,
        primary_source=row.primary_source,
        artifact_id=row.artifact_id,
        artifact_revision=row.artifact_revision,
        observed_at=row.observed_at,
        derivation_method=row.derivation_method,
        parent_refs=tuple(row.parent_refs),
        context_belief_refs=tuple(row.context_belief_refs),
        supersedes=(),
        stance=row.stance,
        provenance=row.provenance,
        disposition=row.disposition or None,
    )


def to_evidence_input(row: ProposalRow) -> EvidenceInput:
    reliability, weight = WEIGHTS[row.provenance]
    return EvidenceInput(
        source_ref=to_meta(row).to_source_ref(),
        content=row.paraphrase,
        polarity="supports" if row.stance == "support" else "attacks",
        weight=weight,
        reliability=reliability,
        scope=None,
    )


def load_rows_json(path: Path) -> list[ProposalRow]:
    """Load a JSON array of row objects keyed by field name (unknown keys are ignored)."""
    known = {f.name for f in fields(ProposalRow)}
    data = json.loads(Path(path).read_text())
    return [ProposalRow(**{k: v for k, v in item.items() if k in known}) for item in data]
