"""Spec §5 preflight, against a real local sentence-transformers embedder and disposable
Kùzu stores. Run with `uv run pytest -m preflight -v -s` (-s shows the measured cosines)."""

import json
import os
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

import httpx
import pytest
from mnemebrain_core.engine import compute_truth_state

from conftest import make_row
from pilot0 import cli
from pilot0.audit import audit
from pilot0.intake import IntakeHalted, ReceiptLog, ingest
from pilot0.notion import AckLog, NotionClient, pending, retry_writebacks
from pilot0.query import report
from pilot0.rows import load_rows_json
from pilot0.store import PilotStore

pytestmark = pytest.mark.preflight

HERE = Path(__file__).parent
ROWS = HERE / "rows_preflight.json"
CANONICAL = "Veyract mediates all agent access to memory."
CANONICAL_KEY = "veyract.memory.access.mediated"
PARAPHRASE = "All agent memory access in Veyract is mediated."
NEGATION = "Veyract does not mediate agent access to memory."


@pytest.fixture(scope="module")
def embedder():
    from mnemebrain_core.providers.embeddings.sentence_transformers import SentenceTransformerProvider

    return SentenceTransformerProvider()


@pytest.fixture(scope="module")
def shared(embedder, tmp_path_factory):
    """One store for the scripted rows; the last tests audit it."""
    base = tmp_path_factory.mktemp("shared")
    store = PilotStore(str(base / "kuzu"), embedder)
    yield dict(store=store, log=ReceiptLog(base / "receipts.jsonl"), base=base)
    store.close()


def _cosine(embedder, a, b):
    return embedder.similarity(embedder.embed(a), embedder.embed(b))


def _cli(tmp_path, command, *args, crash=None):
    env = {k: v for k, v in os.environ.items() if k != "PILOT0_CRASH_AT"}
    if crash:
        env["PILOT0_CRASH_AT"] = crash
    argv = [sys.executable, "-m", "pilot0.cli", command, "--db", str(tmp_path / "kuzu"),
            "--state-dir", str(tmp_path / "state"), *args]
    return subprocess.run(argv, env=env, capture_output=True, text=True, timeout=600)


def _rows_file(tmp_path, name, *rows):
    path = tmp_path / name
    path.write_text(json.dumps([asdict(r) for r in rows]))
    return str(path)


def _open(tmp_path, embedder):
    return PilotStore(str(tmp_path / "kuzu"), embedder)


def _audit(store, tmp_path):
    state = tmp_path / "state"
    return audit(store, ReceiptLog(state / "receipts.jsonl"), state / "snapshots.jsonl", state / "orphan-acks.jsonl")


ROW_X = make_row(intake_id="pilot0-000-row-010", claim_key="pilot.crash.recovery",
                 canonical_claim="An interrupted intake run can be resumed without duplicates.")


# --- truth states ----------------------------------------------------------------------


def test_four_truth_states(shared):
    store, log = shared["store"], shared["log"]
    receipts = ingest(store, load_rows_json(ROWS), log)
    assert "pilot0-000-row-099" not in {r.intake_id for r in receipts}  # pending: never ingested
    states = {key: report(store, key).state for key in (
        "pilot.intake.log.first", "pilot.context.regenerated", "pilot.writeback.aborts", "pilot.keys.from.similarity")}
    print(f"\nPREFLIGHT states: {states}")
    assert states == {
        "pilot.intake.log.first": "true",
        "pilot.context.regenerated": "false",
        "pilot.writeback.aborts": "both",
        "pilot.keys.from.similarity": "neither",
    }


def test_all_retracted_distinguishable_from_never_created(shared):
    store = shared["store"]
    retracted = report(store, "pilot.keys.from.similarity")
    assert retracted is not None and retracted.state == "neither"
    assert [m.intake_id for m in retracted.retracted] == ["pilot0-000-row-005"]
    assert report(store, "pilot.never.created") is None


# --- crash recovery ---------------------------------------------------------------------


@pytest.mark.parametrize("crash", ["after-engine-write", "after-receipt", "mid-upsert"])
def test_killed_intake_is_idempotent(tmp_path, embedder, crash):
    rows = _rows_file(tmp_path, "rows.json", ROW_X)
    crashed = _cli(tmp_path, "intake", "--rows", rows, "--no-writeback", crash=crash)
    assert crashed.returncode == 86, crashed.stderr[-2000:]
    rerun = _cli(tmp_path, "intake", "--rows", rows, "--no-writeback")
    print(f"\nPREFLIGHT {crash}: rerun exit {rerun.returncode}: {rerun.stdout.strip()}")
    assert rerun.returncode == 0, rerun.stdout + rerun.stderr[-2000:]
    with _open(tmp_path, embedder) as store:
        assert len(store.find_evidence(ROW_X.intake_id)) == 1
        result = _audit(store, tmp_path)
    if crash == "mid-upsert":
        assert "pilot0-000-row-010 revised" in rerun.stdout  # the belief node survived, its evidence did not
        assert len(result.orphan_evidence) == 1
        assert not result.duplicate_intake_ids
    else:
        assert "skipped-already-ingested" in rerun.stdout
        assert result.clean, result


def test_failed_writeback_is_idempotent(tmp_path, embedder):
    statuses = iter([503, 200])
    client = NotionClient("t", transport=httpx.MockTransport(lambda request: httpx.Response(next(statuses), json={})))
    log, acks = ReceiptLog(tmp_path / "receipts.jsonl"), AckLog(tmp_path / "acks.jsonl")
    row = make_row(intake_id="pilot0-000-row-011", claim_key="pilot.writeback.retry",
                   canonical_claim="Writeback is retried from receipts.", row_page_id="page-1")
    with _open(tmp_path, embedder) as store:
        ingest(store, [row], log, writeback=lambda r: (client.write_receipt(r), acks.ack(r)))
        assert len(pending(log, acks)) == 1
        assert retry_writebacks(client, log, acks) == (1, 0)
        assert len(store.find_evidence(row.intake_id)) == 1


def test_killed_retraction_is_idempotent(tmp_path, embedder):
    assert _cli(tmp_path, "intake", "--rows", _rows_file(tmp_path, "x.json", ROW_X), "--no-writeback").returncode == 0
    retraction = make_row(intake_id="pilot0-000-row-012", claim_key=ROW_X.claim_key, retracts=ROW_X.intake_id,
                          retraction_reason="obsolete", artifact_revision="v2", is_new_key=False)
    rows = _rows_file(tmp_path, "retract.json", retraction)
    crashed = _cli(tmp_path, "intake", "--rows", rows, "--no-writeback", crash="mid-retract")
    assert crashed.returncode == 86, crashed.stderr[-2000:]
    rerun = _cli(tmp_path, "intake", "--rows", rows, "--no-writeback")
    print(f"\nPREFLIGHT mid-retract: rerun exit {rerun.returncode}: {rerun.stdout.strip()}")
    assert rerun.returncode == 0 and "already-retracted" in rerun.stdout
    with _open(tmp_path, embedder) as store:
        [belief] = store.beliefs_by_key(ROW_X.claim_key)
        r = report(store, ROW_X.claim_key)
        assert r.state == compute_truth_state(belief.evidence, belief.belief_type).value == "neither"
        result = _audit(store, tmp_path)
        assert result.duplicate_intake_ids == []
        assert result.clean, result


def test_retraction_after_unreceipted_write_rejected(tmp_path):
    crashed = _cli(tmp_path, "intake", "--rows", _rows_file(tmp_path, "x.json", ROW_X), "--no-writeback",
                   crash="after-engine-write")
    assert crashed.returncode == 86
    reuse = make_row(intake_id=ROW_X.intake_id, claim_key=ROW_X.claim_key, retracts="pilot0-000-row-050",
                     retraction_reason="wrong", artifact_revision="v2", is_new_key=False)
    result = _cli(tmp_path, "intake", "--rows", _rows_file(tmp_path, "reuse.json", reuse), "--no-writeback")
    print(f"\nPREFLIGHT F14: exit {result.returncode}: {result.stdout.strip()}")
    assert result.returncode == 1 and f"{ROW_X.intake_id} rejected-invalid" in result.stdout


# --- claim identity ---------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="characterisation: spec §5 revised 7 Dec 2026")
def test_paraphrase_and_negation_stopped(tmp_path, embedder):
    log = ReceiptLog(tmp_path / "receipts.jsonl")
    outcomes = {}
    with _open(tmp_path, embedder) as store:
        ingest(store, [make_row()], log)
        for n, (key, text) in enumerate((("veyract.memory.paraphrase", PARAPHRASE),
                                         ("veyract.memory.negation", NEGATION)), start=2):
            row = make_row(intake_id=f"pilot0-000-row-02{n}", claim_key=key, canonical_claim=text)
            try:
                [receipt] = ingest(store, [row], log)
            except IntakeHalted as halted:
                receipt = halted.receipt
            outcomes[text] = receipt.outcome
    print(f"\nPREFLIGHT cosine paraphrase={_cosine(embedder, CANONICAL, PARAPHRASE):.4f} "
          f"negation={_cosine(embedder, CANONICAL, NEGATION):.4f} outcomes={outcomes}")
    assert set(outcomes.values()) == {"stopped-collision"}


def test_neighbours_surface_paraphrase_and_negation(tmp_path, embedder):
    with _open(tmp_path, embedder) as store:
        ingest(store, [make_row()], ReceiptLog(tmp_path / "receipts.jsonl"))
        for text in (PARAPHRASE, NEGATION):
            nearest = store.nearest(text, 3)
            print(f"\nPREFLIGHT nearest({text!r}) = {[(b.claim, round(s, 4)) for b, s in nearest]}")
            assert nearest and nearest[0][0].claim == CANONICAL


def test_neighbours_compare_pending_new_rows(tmp_path, embedder, monkeypatch):
    page = json.loads((HERE.parent / "fixtures" / "notion_page.json").read_text())

    def pending_page(n, key, claim):
        props = json.loads(json.dumps(page["properties"]))
        props["Intake ID"]["title"][0]["plain_text"] = f"pilot0-000-row-03{n}"
        props["Claim key"]["rich_text"][0]["plain_text"] = key
        props["Canonical claim"]["rich_text"][0]["plain_text"] = claim
        props["Approval"]["select"] = {"name": "pending"}
        return {"object": "page", "id": f"p{n}", "properties": props}

    results = [pending_page(1, "veyract.memory.mediated.by", "All agent memory access is mediated by Veyract."),
               pending_page(2, "veyract.memory.every.agent", "Veyract mediates every agent's access to memory.")]
    written = {}

    def handler(request):
        if request.method == "POST":
            return httpx.Response(200, json={"results": results, "has_more": False, "next_cursor": None})
        props = json.loads(request.content)["properties"]
        written[request.url.path.rsplit("/", 1)[-1]] = props["Nearest claims"]["rich_text"][0]["text"]["content"]
        return httpx.Response(200, json={})

    monkeypatch.setenv("NOTION_TOKEN", "t")
    monkeypatch.setattr(cli, "_EMBEDDER_FACTORY", lambda: embedder)
    monkeypatch.setattr(cli, "NotionClient", lambda token: NotionClient(token, transport=httpx.MockTransport(handler)))
    assert cli.main(["neighbours", "--db", str(tmp_path / "kuzu"), "--state-dir", str(tmp_path / "state"),
                     "--data-source", "ds"]) == 0
    print(f"\nPREFLIGHT F15 neighbours: {written}")
    assert written["p1"].startswith("pending: veyract.memory.every.agent")
    assert written["p2"].startswith("pending: veyract.memory.mediated.by")


# --- whole-store checks (run last, on the shared store) ----------------------------------


def test_every_belief_fact_and_tagged(shared):
    base = shared["base"]
    result = audit(shared["store"], shared["log"], base / "snapshots.jsonl", base / "orphan-acks.jsonl")
    assert result.clean, result


def test_query_matches_explain(shared):
    store = shared["store"]
    beliefs = store.all_beliefs()
    assert len(beliefs) == 4
    for belief in beliefs:
        [key] = belief.tags
        explained = store.memory.explain(belief.claim)
        assert explained is not None
        assert report(store, key).state == explained.truth_state.value, key
