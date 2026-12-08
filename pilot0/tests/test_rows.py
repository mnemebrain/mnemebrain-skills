import pytest

from conftest import make_row
from pilot0.metadata import EvidenceMeta
from pilot0.rows import ProposalRow, to_evidence_input, to_meta, validate

OWNER = dict(producer="owner", provider="human", provenance="human-confirmed", condition="")


def test_valid_agent_row_has_no_errors():
    assert validate(make_row()) == []


def test_owner_confirmation_valid():
    row = make_row(**OWNER, disposition="confirm-attack", stance="attack")
    assert validate(row) == []


@pytest.mark.parametrize(
    "overrides",
    [
        dict(provenance="human-confirmed", disposition="confirm-support"),  # agent claims confirmation
        dict(**OWNER, disposition="accept-for-action"),  # non-confirming disposition
        dict(**OWNER, disposition="confirm-support", stance="attack"),  # stance contradicts disposition
        dict(disposition="defer"),  # agent row with a disposition
    ],
)
def test_laundering_rejected(overrides):
    assert validate(make_row(**overrides)) != []


def test_provider_must_match_producer():
    errors = validate(make_row(producer="reviewer-codex", provider="anthropic"))
    assert any(e.startswith("provider") for e in errors)


def test_confirmation_without_derivation_rejected():
    row = make_row(**OWNER, disposition="confirm-support", derivation_method="")
    assert any(e.startswith("derivation_method") for e in validate(row))


def test_context_derived_needs_parent_refs():
    errors = validate(make_row(derivation_method="context-derived", parent_refs=[]))
    assert any(e.startswith("parent_refs") for e in errors)
    assert validate(make_row(derivation_method="context-derived", parent_refs=["pilot0-001-row-002"])) == []


def test_retraction_row_requires_reason_and_revision():
    row = make_row(intake_id="pilot0-002-row-001", retracts="pilot0-001-row-001", retraction_reason=None, artifact_revision="")
    errors = validate(row)
    assert any(e.startswith("retraction_reason") for e in errors)
    assert any(e.startswith("artifact_revision") for e in errors)
    ok = make_row(intake_id="pilot0-002-row-001", retracts="pilot0-001-row-001", retraction_reason="obsolete", artifact_revision="v2")
    assert validate(ok) == []


def test_evidence_input_weights():
    agent = to_evidence_input(make_row())
    assert agent.reliability == agent.weight == 0.6
    assert agent.polarity == "supports"
    assert agent.content == make_row().paraphrase
    owner = to_evidence_input(make_row(**OWNER, disposition="confirm-attack", stance="attack"))
    assert (owner.reliability, owner.weight, owner.polarity) == (0.9, 0.9, "attacks")


def test_source_ref_round_trip():
    row = make_row(parent_refs=["pilot0-001-row-002"])
    meta = to_meta(row)
    assert EvidenceMeta.from_source_ref(meta.to_source_ref()) == meta
    assert to_evidence_input(row).source_ref == meta.to_source_ref()
    assert EvidenceMeta.from_source_ref("notion:abc") is None
    assert EvidenceMeta.from_source_ref('{"claim_key": "a.b"}') is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("intake_id", "pilot0-1-row-1"),
        ("claim_key", "NoDots"),
        ("observed_at", "yesterday"),
        ("paraphrase", ""),
        ("paraphrase", "two\nlines"),
        ("paraphrase", "x" * 301),
        ("condition", "D"),
        ("derivation_method", "vibes"),
    ],
)
def test_field_errors_name_the_field(field, value):
    errors = validate(make_row(**{field: value}))
    assert errors and all(e.startswith(field) for e in errors)


def test_load_rows_json_ignores_unknown_keys(tmp_path):
    import json
    from dataclasses import asdict

    from pilot0.rows import load_rows_json

    item = asdict(make_row()) | {"Notes": "ignored"}
    path = tmp_path / "rows.json"
    path.write_text(json.dumps([item]))
    assert load_rows_json(path) == [make_row()]


def _bare_retraction(**kw):
    fields = dict(intake_id="pilot0-004-row-001", claim_key="veyract.memory.access.mediated",
                  canonical_claim="", stance="", producer="", provider="", model="", condition="",
                  provenance="", disposition=None, source_ref="", primary_source="", artifact_id="",
                  artifact_revision="v4", observed_at="", derivation_method="", paraphrase="",
                  retracts="pilot0-001-row-001", retraction_reason="obsolete", approval="approved")
    fields.update(kw)
    return ProposalRow(**fields)


def test_retraction_row_needs_only_retraction_fields():
    # Review finding 2: the scribe fills Retracts, reason and revision; nothing else applies.
    assert validate(_bare_retraction()) == []


def test_owner_retraction_is_valid():
    row = _bare_retraction(producer="owner", provider="human", provenance="human-confirmed")
    assert validate(row) == []


def test_retraction_still_checks_its_own_fields():
    errors = validate(_bare_retraction(retraction_reason="", artifact_revision="", retracts="row-1"))
    assert {e.split(":")[0] for e in errors} == {"retracts", "retraction_reason", "artifact_revision"}


def test_evidence_row_requires_primary_source():
    # Re-graded minor: an empty primary source would count as its own independent group.
    assert validate(make_row(primary_source="")) == ["primary_source: required"]
