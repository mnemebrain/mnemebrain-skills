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
