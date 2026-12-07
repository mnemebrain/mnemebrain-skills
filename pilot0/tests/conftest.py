"""Shared fixtures for the Pilot 0 tests."""

from __future__ import annotations

import pytest

from pilot0.rows import ProposalRow


def make_row(**overrides) -> ProposalRow:
    """A valid agent-asserted evidence row; override any field."""
    fields = dict(
        intake_id="pilot0-001-row-001",
        claim_key="veyract.memory.access.mediated",
        canonical_claim="Veyract mediates all agent access to memory.",
        stance="support",
        producer="reviewer-claude",
        provider="anthropic",
        model="claude-opus-5-5",
        condition="A",
        provenance="agent-asserted",
        disposition=None,
        source_ref="notion:block-1",
        primary_source="artifact:spec-v1",
        artifact_id="notion:artifact-1",
        artifact_revision="v1",
        observed_at="2026-12-07T10:00:00+00:00",
        derivation_method="document-interpretation",
        parent_refs=[],
        context_belief_refs=[],
        paraphrase="The reviewer says every agent reaches memory only through Veyract.",
        retracts=None,
        retraction_reason=None,
        approval="approved",
        row_page_id=None,
        is_new_key=True,
    )
    fields.update(overrides)
    return ProposalRow(**fields)


@pytest.fixture
def row_factory():
    return make_row


class KeyedEmbedder:
    """Deterministic test embedder: one one-hot vector per distinct text (512 dims),
    assigned in first-seen order; a text listed in `aliases` reuses its target's
    vector, so the two have cosine 1.0. Distinct texts have cosine 0.0."""

    DIM = 512

    def __init__(self, aliases: dict[str, str] | None = None) -> None:
        self.aliases = aliases or {}
        self._index: dict[str, int] = {}

    def embed(self, text: str) -> list[float]:
        text = self.aliases.get(text, text)
        i = self._index.setdefault(text, len(self._index))
        if i >= self.DIM:
            raise ValueError("KeyedEmbedder ran out of dimensions")
        vec = [0.0] * self.DIM
        vec[i] = 1.0
        return vec

    def similarity(self, a: list[float], b: list[float]) -> float:
        return float(sum(x * y for x, y in zip(a, b, strict=True)))


@pytest.fixture
def store(tmp_path):
    from pilot0.store import PilotStore

    return PilotStore(str(tmp_path / "kuzu"), KeyedEmbedder())
