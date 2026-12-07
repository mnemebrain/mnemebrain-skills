import json

import pytest
from mnemebrain_core.engine import compute_truth_state

from conftest import make_row
from pilot0.intake import ReceiptLog, ingest
from pilot0.query import append_snapshot, format_report, independent_groups, report
from pilot0.rows import to_meta

KEY = "veyract.memory.access.mediated"


@pytest.fixture
def log(tmp_path):
    return ReceiptLog(tmp_path / "receipts.jsonl")


def _meta(n, source="artifact-1", parents=(), method="document-interpretation", producer="reviewer-claude"):
    provider = {"reviewer-claude": "anthropic", "reviewer-chatgpt": "openai", "reviewer-codex": "openai", "owner": "human"}
    return to_meta(
        make_row(
            intake_id=f"pilot0-001-row-{n:03d}",
            primary_source=source,
            parent_refs=list(parents),
            derivation_method=method,
            producer=producer,
            provider=provider[producer],
        )
    )


def _groups(*metas):
    index = {m.intake_id: m for m in metas}
    return independent_groups(list(metas), index)


def test_unknown_key_returns_none(store):
    assert report(store, "never.created") is None


def test_all_retracted_is_neither_with_history(store, log):
    ingest(store, [make_row()], log)
    retraction = make_row(
        intake_id="pilot0-002-row-001", retracts="pilot0-001-row-001", retraction_reason="wrong",
        artifact_revision="v2", is_new_key=False,
    )
    ingest(store, [retraction], log)
    r = report(store, KEY)
    assert r.state == "neither"
    assert len(r.retracted) == 1
    assert r.support.count == 0


def test_two_producers_same_primary_source_one_group():
    a = _meta(1, "artifact-1")
    b = _meta(2, "artifact-1", producer="reviewer-chatgpt")
    assert _groups(a, b)[:2] == (1, 0)


def test_distinct_sources_two_groups():
    assert _groups(_meta(1, "artifact-1"), _meta(2, "artifact-2"))[:2] == (2, 0)


def test_context_derived_joins_parent_group():
    a = _meta(1, "artifact-1")
    b = _meta(2, "artifact-9", parents=[a.intake_id], method="context-derived")
    assert _groups(a, b)[:2] == (1, 0)


def test_cycle_is_unknown_provenance():
    a = _meta(1, parents=["pilot0-001-row-002"], method="repeated-assertion")
    b = _meta(2, parents=["pilot0-001-row-001"], method="repeated-assertion")
    groups, unknown, issues = _groups(a, b)
    assert (groups, unknown) == (0, 2)
    assert sum(i.startswith("cycle:") for i in issues) == 2


def test_missing_parent_is_unknown_provenance():
    a = _meta(1, parents=["pilot0-009-row-001"], method="repeated-assertion")
    groups, unknown, issues = _groups(a)
    assert (groups, unknown) == (0, 1)
    assert issues == ["missing-parent:pilot0-009-row-001"]


def test_unlinked_repeat_is_unknown_provenance():
    groups, unknown, issues = _groups(_meta(1, method="repeated-assertion"))
    assert (groups, unknown, issues) == (0, 1, ["unlinked-repeat:pilot0-001-row-001"])


def test_feedback_loop_table(store, log):
    # Review F9: Claude raises it (S1); ChatGPT repeats Claude; Codex agrees after being
    # given ChatGPT's evidence as context; the owner verifies against another source (S2).
    rows = [
        make_row(intake_id="pilot0-001-row-001", primary_source="S1"),
        make_row(intake_id="pilot0-001-row-002", primary_source="S1", producer="reviewer-chatgpt", provider="openai",
                 derivation_method="repeated-assertion", parent_refs=["pilot0-001-row-001"], is_new_key=False),
        make_row(intake_id="pilot0-001-row-003", primary_source="codex-session", producer="reviewer-codex",
                 provider="openai", derivation_method="context-derived", parent_refs=["pilot0-001-row-002"],
                 condition="C", is_new_key=False),
        make_row(intake_id="pilot0-001-row-004", primary_source="S2", producer="owner", provider="human",
                 provenance="human-confirmed", disposition="confirm-support", condition="",
                 derivation_method="primary-source-research", is_new_key=False),
    ]
    ingest(store, rows, log)
    r = report(store, KEY)
    assert r.support.count == 4
    assert r.support.independent_groups == 2
    assert r.support.unknown_provenance == 0
    text = format_report(r)
    assert "independent groups: 2" in text and "raw: 4" in text


def test_state_recomputed_not_stored(store, log):
    ingest(store, [make_row()], log)
    r = report(store, KEY)
    [belief] = store.beliefs_by_key(KEY)
    assert r.state == compute_truth_state(belief.evidence, belief.belief_type).value
    assert r.read_at
    assert r.support.effective_weight == pytest.approx(0.36, abs=1e-3)


def test_snapshot_appends_jsonl(store, log, tmp_path):
    ingest(store, [make_row()], log)
    path = tmp_path / "snapshots.jsonl"
    r = report(store, KEY)
    append_snapshot(path, r)
    append_snapshot(path, r)
    lines = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(lines) == 2
    assert lines[0] == {
        "claim_key": KEY,
        "belief_id": r.belief_id,
        "state": "true",
        "read_at": r.read_at,
        "active_intake_ids": ["pilot0-001-row-001"],
    }


def test_duplicate_key_raises(store, log):
    from pilot0.rows import to_evidence_input

    store.create("First wording.", KEY, to_evidence_input(make_row()))
    store.create("Second wording.", KEY, to_evidence_input(make_row(intake_id="pilot0-001-row-002")))
    with pytest.raises(ValueError):
        report(store, KEY)
