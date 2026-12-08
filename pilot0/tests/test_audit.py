import json
import uuid

import pytest
from mnemebrain_core.models import BeliefType
from mnemebrain_core.providers.base import EvidenceInput

from conftest import make_row
from pilot0.audit import ack_orphan, ack_rejection, audit
from pilot0.intake import IntakeHalted, Receipt, ReceiptLog, ingest
from pilot0.rows import to_evidence_input


@pytest.fixture
def state(tmp_path):
    return dict(
        log=ReceiptLog(tmp_path / "receipts.jsonl"),
        snapshots=tmp_path / "snapshots.jsonl",
        acks=tmp_path / "orphan-acks.jsonl",
        rejection_acks=tmp_path / "rejection-acks.jsonl",
    )


def _audit(store, state):
    return audit(store, state["log"], state["snapshots"], state["acks"], state["rejection_acks"])


def _ids(entries):
    return [e.split()[0] for e in entries]


def _snapshot(path, belief_id, state_value, read_at):
    with path.open("a") as f:
        f.write(json.dumps({"claim_key": "k", "belief_id": belief_id, "state": state_value,
                            "read_at": read_at, "active_intake_ids": []}) + "\n")


def test_clean_store(store, state):
    ingest(store, [make_row()], state["log"])
    result = _audit(store, state)
    assert result.clean, result


def test_detects_tag_mismatch(store, state):
    store.create("Other claim.", "k.other", to_evidence_input(make_row(claim_key="k.a")))
    result = _audit(store, state)
    assert result.tag_mismatches == ["pilot0-001-row-001"]
    assert result.incorrect_merges == ["pilot0-001-row-001"]
    assert not result.clean


def test_retracted_misplaced_evidence_stays_an_incorrect_merge(store, state):
    # PR follow-up R2: retraction repairs the belief, not the record. The §11 criterion
    # (zero incorrect committed merges) stays violated, so the audit stays NOT clean.
    store.create("Other claim.", "k.other", to_evidence_input(make_row(claim_key="k.a")))
    [(_, ev)] = store.find_evidence("pilot0-001-row-001")
    store.retract(ev.id)
    result = _audit(store, state)
    assert result.tag_mismatches == []  # operational recovery
    assert result.incorrect_merges == ["pilot0-001-row-001"]  # historical integrity
    assert not result.clean


def test_misplaced_evidence_recovery_procedure(store, state):
    # PR follow-up R2: the full documented procedure, with the misplaced row still approved.
    log = state["log"]
    row = make_row(claim_key="k.a")
    store.create("Other claim.", "k.other", to_evidence_input(row))  # an incorrect committed merge
    with pytest.raises(IntakeHalted) as halted:
        ingest(store, [row], log)
    assert halted.value.receipt.outcome == "stopped-readback"
    assert "lacks tag k.a" in halted.value.receipt.detail

    fix = make_row(intake_id="pilot0-001-row-090", claim_key="k.a", retracts=row.intake_id,
                   retraction_reason="wrong", artifact_revision="v1", is_new_key=False)
    receipts = ingest(store, [row, fix], log)
    assert [r.outcome for r in receipts] == ["retracted", "skipped-already-ingested"]
    assert "tag-mismatch" in receipts[1].detail
    assert log.last_run_complete()
    [other] = store.beliefs_by_key("k.other")
    assert store.recompute(other)[0].value == "neither"  # the misplaced item no longer counts

    result = _audit(store, state)
    assert result.tag_mismatches == []
    assert result.incorrect_merges == [row.intake_id]
    assert not result.clean  # reviewer context stays refused for this store


def test_detects_duplicate_intake_ids(store, state):
    ev = to_evidence_input(make_row())
    store.create("Claim one.", "veyract.memory.access.mediated", ev)
    store.create("Claim two.", "veyract.memory.access.other", ev)
    assert _audit(store, state).duplicate_intake_ids == ["pilot0-001-row-001"]


def test_detects_non_fact(store, state):
    store.memory.believe("An inference.", [to_evidence_input(make_row())], tags=["veyract.memory.access.mediated"])
    result = _audit(store, state)
    assert len(result.non_fact_beliefs) == 1


def test_detects_untagged(store, state):
    store.memory.believe("No tag.", [EvidenceInput(source_ref="x", content="c", polarity="supports")])
    assert len(_audit(store, state).untagged_beliefs) == 1


def test_decay_change_flagged_without_receipt(store, state):
    _snapshot(state["snapshots"], "b1", "true", "2026-12-07T10:00:00+00:00")
    _snapshot(state["snapshots"], "b1", "neither", "2026-12-20T10:00:00+00:00")
    assert _audit(store, state).decay_changes == ["b1: true -> neither between 2026-12-07T10:00:00+00:00 and 2026-12-20T10:00:00+00:00"]


def test_state_change_with_receipt_not_flagged(store, state):
    _snapshot(state["snapshots"], "b1", "true", "2026-12-07T10:00:00+00:00")
    state["log"].append(Receipt(intake_id="pilot0-002-row-001", outcome="revised", at="2026-12-10T10:00:00+00:00", belief_id="b1"))
    _snapshot(state["snapshots"], "b1", "both", "2026-12-20T10:00:00+00:00")
    assert _audit(store, state).decay_changes == []


def test_retraction_receipt_on_target_belief_not_flagged(store, state):
    ingest(store, [make_row()], state["log"])
    [(belief, _)] = store.find_evidence("pilot0-001-row-001")
    bid = str(belief.id)
    _snapshot(state["snapshots"], bid, "true", "2026-12-07T10:00:00+00:00")
    # A retraction receipt that does not name the belief, only the retracted intake_id.
    state["log"].append(Receipt(intake_id="pilot0-002-row-001", outcome="retracted", at="2026-12-10T10:00:00+00:00",
                                retracts="pilot0-001-row-001", retraction_reason="wrong", artifact_revision="v2"))
    _snapshot(state["snapshots"], bid, "neither", "2026-12-20T10:00:00+00:00")
    assert _audit(store, state).decay_changes == []


def _orphan(store) -> str:
    oid = str(uuid.uuid4())
    store.memory._store._conn.execute(
        "CREATE (e:EvidenceNode {id: $id, belief_id: $bid, data: $data})",
        parameters={"id": oid, "bid": str(uuid.uuid4()), "data": "{}"},
    )
    return oid


def test_detects_orphan_evidence_node(store, state):
    ingest(store, [make_row()], state["log"])
    oid = _orphan(store)
    result = _audit(store, state)
    assert result.orphan_evidence == [oid]
    assert not result.clean


def test_incomplete_run_flagged(store, state):
    state["log"].run_marker("run-start", "r1")
    result = _audit(store, state)
    assert result.incomplete_run is True
    assert not result.clean


def test_acknowledged_orphan_is_clean(store, state):
    ingest(store, [make_row()], state["log"])
    oid = _orphan(store)
    ack_orphan(state["acks"], oid)
    result = _audit(store, state)
    assert result.orphan_evidence == []
    assert result.clean


def test_skipped_receipt_does_not_explain_state_change(store, state):
    # Review finding 3: a rerun's skipped receipts changed nothing, so a flip next to them is decay.
    ingest(store, [make_row()], state["log"])
    [(belief, _)] = store.find_evidence("pilot0-001-row-001")
    bid = str(belief.id)
    _snapshot(state["snapshots"], bid, "true", "2099-01-01T10:00:00+00:00")
    state["log"].append(Receipt(intake_id="pilot0-001-row-001", outcome="skipped-already-ingested",
                                at="2099-01-02T10:00:00+00:00", belief_id=bid))
    _snapshot(state["snapshots"], bid, "neither", "2099-01-03T10:00:00+00:00")
    assert len(_audit(store, state).decay_changes) == 1


def test_intent_without_receipt_explains_state_change(store, state):
    # A crash after the engine write leaves only the intent line; that write did change state.
    ingest(store, [make_row()], state["log"])
    [(belief, _)] = store.find_evidence("pilot0-001-row-001")
    bid = str(belief.id)
    with state["log"].path.open("a") as f:
        f.write(json.dumps({"type": "intent", "intake_id": "pilot0-001-row-001", "kind": "evidence",
                            "claim_key": "veyract.memory.access.mediated", "retracts": None,
                            "at": "2099-01-02T10:00:00+00:00"}) + "\n")
    _snapshot(state["snapshots"], bid, "neither", "2099-01-01T10:00:00+00:00")
    _snapshot(state["snapshots"], bid, "true", "2099-01-03T10:00:00+00:00")
    assert _audit(store, state).decay_changes == []


def test_unresolved_rejection_makes_audit_unclean(store, state):
    # PR review F1: a rejected row (e.g. a needed retraction) must block reviewer context.
    ingest(store, [make_row(), make_row(intake_id="pilot0-001-row-002", retracts="bad", retraction_reason="obsolete",
                                         artifact_revision="v2", is_new_key=False)], state["log"])
    result = _audit(store, state)
    assert _ids(result.unresolved_rejections) == ["pilot0-001-row-002"]
    assert not result.clean


BAD = dict(intake_id="pilot0-001-row-002", primary_source="", claim_key="k.b", canonical_claim="Another claim entirely.")


def test_acknowledged_or_later_accepted_rejection_is_resolved(store, state):
    ingest(store, [make_row(), make_row(**BAD)], state["log"])
    [acked] = ack_rejection(state["rejection_acks"], state["log"], "pilot0-001-row-002", "row withdrawn by owner")
    assert acked["reason"] == "row withdrawn by owner"
    assert _audit(store, state).clean
    # A corrected row with the same id and page that is later accepted also resolves it.
    ingest(store, [make_row(**{**BAD, "primary_source": "artifact:spec-v1"})], state["log"])
    assert _audit(store, state).unresolved_rejections == []


def test_ack_does_not_resolve_a_later_rejection(store, state):
    # PR follow-up R1: an acknowledgement is bound to one rejection occurrence.
    ingest(store, [make_row(), make_row(**BAD)], state["log"])
    ack_rejection(state["rejection_acks"], state["log"], "pilot0-001-row-002", "inspected")
    assert _audit(store, state).clean
    ingest(store, [make_row(**BAD)], state["log"])  # resubmitted and rejected again
    result = _audit(store, state)
    assert _ids(result.unresolved_rejections) == ["pilot0-001-row-002"]
    assert not result.clean


def test_accepted_page_does_not_conceal_rejected_page_with_same_id(store, state):
    # PR follow-up R1: two Notion pages with one intake_id are separate obligations.
    ingest(store, [make_row(**BAD, row_page_id="page-b")], state["log"])
    ingest(store, [make_row(intake_id="pilot0-001-row-002", row_page_id="page-a")], state["log"])
    result = _audit(store, state)
    assert len(result.unresolved_rejections) == 1
    assert "page-b" in result.unresolved_rejections[0]
    assert not result.clean


def test_ack_requires_reason_and_an_open_rejection(store, state):
    ingest(store, [make_row(**BAD, row_page_id="page-a"), make_row(**BAD, row_page_id="page-b")], state["log"])
    path, log = state["rejection_acks"], state["log"]
    with pytest.raises(ValueError, match="reason"):
        ack_rejection(path, log, "pilot0-001-row-002", "  ")
    with pytest.raises(ValueError, match="page"):
        ack_rejection(path, log, "pilot0-001-row-002", "inspected")  # two open pages: name one
    with pytest.raises(ValueError, match="no unresolved rejection"):
        ack_rejection(path, log, "pilot0-001-row-404", "inspected")
    ack_rejection(path, log, "pilot0-001-row-002", "inspected", row_page_id="page-a")
    result = _audit(store, state)
    assert len(result.unresolved_rejections) == 1 and "page-b" in result.unresolved_rejections[0]


def test_detects_ambiguous_and_multi_key_beliefs(store, state):
    # PR review F4.
    store.create("First wording.", "k.shared", to_evidence_input(make_row(claim_key="k.shared")))
    store.create("Second wording.", "k.shared",
                 to_evidence_input(make_row(intake_id="pilot0-001-row-002", claim_key="k.shared")))
    store.memory.believe("Two keys.", [EvidenceInput(source_ref="x", content="c", polarity="supports")],
                         belief_type=BeliefType.FACT, tags=["k.one", "k.two"])
    result = _audit(store, state)
    assert result.ambiguous_claim_keys == ["k.shared"]
    assert len(result.multi_key_beliefs) == 1
    assert not result.clean
