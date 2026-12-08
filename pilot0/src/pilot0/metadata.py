"""Pilot 0 evidence metadata (spec §6), stored as JSON in Evidence.source_ref."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields

PRODUCERS: dict[str, str] = {
    "reviewer-claude": "anthropic",
    "reviewer-chatgpt": "openai",
    "reviewer-codex": "openai",
    "owner": "human",
}

# (reliability, weight), fixed for the whole pilot (spec §6)
WEIGHTS: dict[str, tuple[float, float]] = {
    "agent-asserted": (0.6, 0.6),
    "human-confirmed": (0.9, 0.9),
}

DERIVATION_METHODS = (
    "document-interpretation",
    "static-code-inspection",
    "test-execution",
    "primary-source-research",
    "repeated-assertion",
    "context-derived",
)

DISPOSITIONS = ("confirm-support", "confirm-attack", "accept-for-action", "defer", "unresolved")

_TUPLE_FIELDS = ("parent_refs", "context_belief_refs", "supersedes")


@dataclass(frozen=True)
class EvidenceMeta:
    intake_id: str
    claim_key: str
    producer: str
    provider: str
    model: str
    round: str
    condition: str
    source_ref: str
    primary_source: str
    artifact_id: str
    artifact_revision: str
    observed_at: str
    derivation_method: str
    parent_refs: tuple[str, ...]
    context_belief_refs: tuple[str, ...]
    supersedes: tuple[str, ...]
    stance: str
    provenance: str
    disposition: str | None
    intake: str = "human-approved"

    def to_source_ref(self) -> str:
        data = asdict(self)
        for name in _TUPLE_FIELDS:
            data[name] = list(data[name])
        return json.dumps(data, sort_keys=True, separators=(",", ":"))

    @classmethod
    def from_source_ref(cls, s: str) -> EvidenceMeta | None:
        """Parse a source_ref; None when it is not pilot metadata."""
        try:
            data = json.loads(s)
        except (TypeError, ValueError):
            return None
        if not isinstance(data, dict) or "intake_id" not in data:
            return None
        known = {f.name for f in fields(cls)}
        data = {k: v for k, v in data.items() if k in known}
        for name in _TUPLE_FIELDS:
            data[name] = tuple(data.get(name) or ())
        try:
            return cls(**data)
        except TypeError:
            return None
