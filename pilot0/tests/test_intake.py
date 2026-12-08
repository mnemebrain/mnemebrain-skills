import json

import pytest

from conftest import KeyedEmbedder, make_row
from pilot0.intake import IntakeHalted, Receipt, ReceiptLog, ingest, ingest_row
from pilot0.rows import to_evidence_input
from pilot0.store import PilotStore

CHATGPT = dict(producer="reviewer-chatgpt", provider="openai")


@pytest.fixture
def log(tmp_path):
    return ReceiptLog(tmp_path / "receipts.jsonl")


def _evidence_count(store, intake_id):
    return len(store.find_evidence(intake_id))


def test_new_key_created(store, log):
    [r] = ingest(store, [make_row()], log)
    assert r.outcome == "created"
    assert r.truth_state == "true"  # one support at 0.36 >= 0.3
    assert r.belief_id and r.read_at
    on_disk = [json.loads(line) for line in log.path.read_text().splitlines()]
    assert any(d.get("type") == "receipt" and d["intake_id"] == r.intake_id for d in on_disk)


def test_existing_key_revised_to_both(store, log):
    rows = [
        make_row(),
        make_row(intake_id="pilot0-001-row-002", stance="attack", is_new_key=False, **CHATGPT),
    ]
    first, second = ingest(store, rows, log)
    assert (first.outcome, second.outcome) == ("created", "revised")
    assert second.truth_state == "both"
    assert first.belief_id == second.belief_id


def test_rerun_is_idempotent(store, log):
    rows = [make_row(), make_row(intake_id="pilot0-001-row-002", stance="attack", **CHATGPT)]
    ingest(store, rows, log)
    again = ingest(store, rows, log)
    assert [r.outcome for r in again] == ["skipped-already-ingested"] * 2
    assert all(_evidence_count(store, r.intake_id) == 1 for r in again)


def test_intake_id_under_other_key_not_duplicated(store, log):
    row = make_row(claim_key="k.a")
    # An earlier silent merge put this intake_id under another key.
    store.create("Other claim.", "k.other", to_evidence_input(row))
    # PR review F2: the skip path re-runs read-back, so a past merge halts (spec §7.5).
    with pytest.raises(IntakeHalted) as halted:
        ingest(store, [row], log)
    assert halted.value.receipt.outcome == "stopped-readback"
    assert "lacks tag k.a" in halted.value.receipt.detail
    assert _evidence_count(store, row.intake_id) == 1


def test_skip_path_reruns_readback(store, log):
    # PR review F2: a crash after the receipt but before read-back leaves an unverified write;
    # the rerun must verify it, not just skip it. Here the belief is not a FACT.
    row = make_row()
    store.memory.believe(row.canonical_claim, [to_evidence_input(row)], tags=[row.claim_key])
    with pytest.raises(IntakeHalted) as halted:
        ingest(store, [row], log)
    assert halted.value.receipt.outcome == "stopped-readback"
    assert "belief_type" in halted.value.receipt.detail
    assert _evidence_count(store, row.intake_id) == 1


def test_skip_of_retracted_evidence_is_not_halted(store, log):
    # Retracting a misplaced item clears the read-back halt (operational recovery); the audit
    # still records the incorrect merge (test_audit::test_misplaced_evidence_recovery_procedure).
    row = make_row(claim_key="k.a")
    store.create("Other claim.", "k.other", to_evidence_input(row))
    [(_, ev)] = store.find_evidence(row.intake_id)
    store.retract(ev.id)
    [r] = ingest(store, [row], log)
    assert r.outcome == "skipped-already-ingested"
    assert "tag-mismatch" in r.detail


def test_duplicate_intake_id_in_batch_and_corrected_content(store, log):
    rows = [make_row(), make_row(paraphrase="A corrected paraphrase of the same statement.")]
    first, second = ingest(store, rows, log)
    assert first.outcome == "created"
    assert second.outcome == "skipped-already-ingested"
    assert second.detail == "content-differs"
    assert _evidence_count(store, rows[0].intake_id) == 1


def test_collision_stops(tmp_path, log):
    s = PilotStore(str(tmp_path / "kuzu"), KeyedEmbedder(aliases={"Canon B": "Canon A"}))
    ingest(s, [make_row(claim_key="k.a", canonical_claim="Canon A")], log)
    row = make_row(intake_id="pilot0-001-row-002", claim_key="k.b", canonical_claim="Canon B")
    with pytest.raises(IntakeHalted) as exc:
        ingest(s, [row], log)
    assert exc.value.receipt.outcome == "stopped-collision"
    assert "k.a" in exc.value.receipt.detail
    assert s.beliefs_by_key("k.b") == []


def test_invalid_row_rejected_not_halting(store, log):
    laundering = make_row(provenance="human-confirmed", disposition="confirm-support")
    valid = make_row(intake_id="pilot0-001-row-002")
    receipts = ingest(store, [laundering, valid], log)
    assert [r.outcome for r in receipts] == ["rejected-invalid", "created"]
    assert receipts[0].detail.startswith("provenance")


def test_unapproved_rows_ignored(store, log):
    rows = [make_row(approval="pending"), make_row(intake_id="pilot0-001-row-002", approval="rejected")]
    assert ingest(store, rows, log) == []
    assert log.all() == []


def test_readback_failure_halts(store, log, monkeypatch):
    real_get = store.get

    def untagged(belief_id):
        belief = real_get(belief_id)
        belief.tags = []
        return belief

    monkeypatch.setattr(store, "get", untagged)
    with pytest.raises(IntakeHalted) as exc:
        ingest(store, [make_row()], log)
    assert exc.value.receipt.outcome == "stopped-readback"
    assert log.all()[-1].outcome == "stopped-readback"


def test_writeback_error_does_not_stop_intake(store, log):
    calls = []

    def failing(receipt):
        calls.append(receipt.intake_id)
        raise ConnectionError("notion down")

    rows = [make_row(), make_row(intake_id="pilot0-001-row-002")]
    receipts = ingest(store, rows, log, writeback=failing)
    assert [r.outcome for r in receipts] == ["created", "revised"]
    assert calls == ["pilot0-001-row-001", "pilot0-001-row-002"]


def test_unknown_key_not_marked_new_rejected(store, log):
    [r] = ingest(store, [make_row(is_new_key=False)], log)
    assert r.outcome == "rejected-invalid"
    assert r.detail.startswith("claim_key")
    assert store.all_beliefs() == []


def test_created_receipt_lists_nearest(store, log):
    [r] = ingest(store, [make_row()], log)
    assert r.detail.startswith("nearest:")


def test_intake_id_reuse_across_kinds_rejected(store, log):
    # A retraction receipt already holds this intake_id.
    log.append(
        Receipt(
            intake_id="pilot0-001-row-005",
            outcome="retracted",
            at="2026-12-07T10:00:00+00:00",
            retracts="pilot0-001-row-001",
            retraction_reason="obsolete",
            artifact_revision="v2",
        )
    )
    [r] = ingest(store, [make_row(intake_id="pilot0-001-row-005")], log)
    assert r.outcome == "rejected-invalid"
    assert _evidence_count(store, "pilot0-001-row-005") == 0


def test_run_markers(store, log, tmp_path):
    ingest(store, [make_row()], log)
    assert log.last_run_complete() is True
    halted = ReceiptLog(tmp_path / "halted.jsonl")
    with pytest.raises(IntakeHalted):
        ingest(store, [make_row(intake_id="pilot0-001-row-009", claim_key="k.x", canonical_claim=make_row().canonical_claim)], halted)
    assert halted.last_run_complete() is False


def _retraction(intake_id, retracts, **kw):
    return make_row(
        intake_id=intake_id, retracts=retracts, retraction_reason="obsolete", artifact_revision="v2", **kw
    )


def test_retraction_id_found_in_engine_rejected(store, log):
    # Evidence carrying intake_id X exists in the engine without any receipt (crash window).
    store.create("Claim A.", "veyract.memory.access.mediated", to_evidence_input(make_row(intake_id="pilot0-001-row-007")))
    r = ingest_row(store, _retraction("pilot0-001-row-007", "pilot0-001-row-001"), log)
    assert r.outcome == "rejected-invalid"


def test_intent_written_before_mutation(store, log, monkeypatch):
    ingest(store, [make_row()], log)

    def boom(*_args, **_kwargs):
        raise RuntimeError("engine crashed")

    monkeypatch.setattr(store, "add", boom)
    with pytest.raises(RuntimeError):
        ingest(store, [make_row(intake_id="pilot0-001-row-002")], log)
    last = json.loads(log.path.read_text().splitlines()[-1])
    assert last["type"] == "intent"
    assert last["intake_id"] == "pilot0-001-row-002"
    assert last["kind"] == "evidence"


def test_intent_mismatch_rejected(store, log):
    log.intent(_retraction("pilot0-001-row-008", "pilot0-001-row-001"), kind="retraction")
    r = ingest_row(store, _retraction("pilot0-001-row-008", "pilot0-001-row-002"), log)
    assert r.outcome == "rejected-invalid"


def test_canonical_mismatch_on_existing_key_rejected(store, log):
    ingest(store, [make_row(canonical_claim="Canon A")], log)
    row = make_row(intake_id="pilot0-001-row-002", canonical_claim="Canon A2", is_new_key=False)
    [r] = ingest(store, [row], log)
    assert r.outcome == "rejected-invalid"
    assert r.detail.startswith("canonical_claim")
