import pytest

from conftest import make_row
from pilot0.intake import IntakeHalted, ReceiptLog, ingest

CHATGPT = dict(producer="reviewer-chatgpt", provider="openai")


@pytest.fixture
def log(tmp_path):
    return ReceiptLog(tmp_path / "receipts.jsonl")


def _retraction(intake_id, retracts, reason="obsolete", revision="rev2", **kw):
    return make_row(
        intake_id=intake_id,
        retracts=retracts,
        retraction_reason=reason,
        artifact_revision=revision,
        is_new_key=False,
        **kw,
    )


def _state(store, key="veyract.memory.access.mediated"):
    [belief] = store.beliefs_by_key(key)
    return store.recompute(belief)[0].value


SUPPORT = make_row()
ATTACK = make_row(intake_id="pilot0-001-row-002", stance="attack", is_new_key=False, **CHATGPT)


def test_retract_obsolete_attack_resolves(store, log):
    ingest(store, [SUPPORT, ATTACK], log)
    assert _state(store) == "both"
    [r] = ingest(store, [_retraction("pilot0-002-row-001", "pilot0-001-row-002")], log)
    assert r.outcome == "retracted"
    assert r.truth_state == "true"
    assert (r.retraction_reason, r.artifact_revision, r.retracts) == ("obsolete", "rev2", "pilot0-001-row-002")
    assert log.latest("pilot0-002-row-001").retraction_reason == "obsolete"


def test_retract_wrong_support(store, log):
    ingest(store, [SUPPORT], log)
    assert _state(store) == "true"
    [r] = ingest(store, [_retraction("pilot0-002-row-001", "pilot0-001-row-001", reason="wrong")], log)
    assert r.outcome == "retracted"
    assert _state(store) == "neither"


def test_retracting_one_keeps_current_evidence(store, log):
    second_support = make_row(intake_id="pilot0-001-row-002", is_new_key=False, **CHATGPT)
    ingest(store, [SUPPORT, second_support], log)
    ingest(store, [_retraction("pilot0-002-row-001", "pilot0-001-row-001")], log)
    [(_, kept)] = store.find_evidence("pilot0-001-row-002")
    [(_, gone)] = store.find_evidence("pilot0-001-row-001")
    assert kept.valid is True and gone.valid is False
    assert _state(store) == "true"


def test_retraction_rerun(store, log):
    ingest(store, [SUPPORT], log)
    row = _retraction("pilot0-002-row-001", "pilot0-001-row-001")
    ingest(store, [row], log)
    [r] = ingest(store, [row], log)
    assert r.outcome == "already-retracted"


def test_missing_target_halts(store, log):
    ingest(store, [SUPPORT], log)
    with pytest.raises(IntakeHalted) as exc:
        ingest(store, [_retraction("pilot0-002-row-001", "pilot0-001-row-099")], log)
    assert exc.value.receipt.outcome == "stopped-missing-target"


def test_key_mismatch_halts(store, log):
    ingest(store, [SUPPORT], log)
    row = _retraction("pilot0-002-row-001", "pilot0-001-row-001", claim_key="k.other")
    with pytest.raises(IntakeHalted) as exc:
        ingest(store, [row], log)
    assert exc.value.receipt.outcome == "stopped-readback"
    assert exc.value.receipt.detail == "retract-key-mismatch"
    [(_, ev)] = store.find_evidence("pilot0-001-row-001")
    assert ev.valid is True


def test_retractions_run_after_evidence_rows(store, log):
    batch = [_retraction("pilot0-001-row-003", "pilot0-001-row-002"), SUPPORT, ATTACK]
    receipts = ingest(store, batch, log)
    assert [r.outcome for r in receipts] == ["created", "revised", "retracted"]
    assert _state(store) == "true"


def test_retraction_of_stored_evidence_runs_before_evidence_rows(store, log):
    # PR follow-up R2: a corrective retraction must not wait behind an evidence row that halts.
    ingest(store, [SUPPORT], log)
    batch = [ATTACK, _retraction("pilot0-001-row-003", "pilot0-001-row-001")]
    receipts = ingest(store, batch, log)
    assert [r.outcome for r in receipts] == ["retracted", "revised"]
    assert _state(store) == "false"


def test_retraction_after_partial_engine_retract(store, log):
    ingest(store, [SUPPORT, ATTACK], log)
    # lite's retract is two steps: update the evidence node, then upsert the belief.
    # Simulate a crash between them: only the first step happened.
    [(_, ev)] = store.find_evidence("pilot0-001-row-002")
    ev.valid = False
    store.memory._store.update_evidence(ev)
    [r] = ingest(store, [_retraction("pilot0-002-row-001", "pilot0-001-row-002")], log)
    assert r.outcome == "already-retracted"
    assert _state(store) == "true"  # recomputed state ignores the retracted attack
