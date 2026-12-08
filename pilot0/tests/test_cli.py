import hashlib
import json
from dataclasses import asdict

import pytest

from conftest import KeyedEmbedder, make_row
from pilot0 import cli

KEY = "veyract.memory.access.mediated"


@pytest.fixture
def env(tmp_path, monkeypatch):
    embedder = KeyedEmbedder()
    monkeypatch.setattr(cli, "_EMBEDDER_FACTORY", lambda: embedder)
    monkeypatch.delenv("NOTION_TOKEN", raising=False)
    state = tmp_path / "state"
    common = ["--db", str(tmp_path / "kuzu"), "--state-dir", str(state)]

    def run(command, *args):
        return cli.main([command, *common, *args])

    def rows_file(*rows, name="rows.json"):
        path = tmp_path / name
        path.write_text(json.dumps([asdict(r) for r in rows]))
        return str(path)

    return dict(run=run, rows_file=rows_file, state=state)


def test_intake_query_audit_roundtrip(env, capsys):
    run = env["run"]
    assert run("intake", "--rows", env["rows_file"](make_row()), "--no-writeback") == 0
    out = capsys.readouterr().out
    assert "pilot0-001-row-001 created true" in out
    assert run("query", KEY) == 0
    out = capsys.readouterr().out
    assert "state: true" in out and "independent groups: 1" in out
    assert run("audit") == 0


def test_halt_exit_code_3(env, capsys):
    run = env["run"]
    run("intake", "--rows", env["rows_file"](make_row()), "--no-writeback")
    # Same canonical text under a new key: the pre-write collision check stops intake.
    colliding = make_row(intake_id="pilot0-001-row-002", claim_key="k.copy")
    assert run("intake", "--rows", env["rows_file"](colliding, name="r2.json"), "--no-writeback") == 3
    assert "stopped-collision" in capsys.readouterr().out


def test_rejected_row_exit_1(env):
    laundering = make_row(provenance="human-confirmed", disposition="confirm-support")
    assert env["run"]("intake", "--rows", env["rows_file"](laundering), "--no-writeback") == 1


def test_missing_token_exit_2(env):
    assert env["run"]("intake", "--data-source", "ds-1") == 2
    assert env["run"]("writeback") == 2
    assert env["run"]("neighbours", "--data-source", "ds-1") == 2


def test_query_output_marked_diagnostic(env, capsys):
    env["run"]("query", "never.created")
    out = capsys.readouterr().out
    assert out.startswith("DIAGNOSTIC — not reviewer context")
    assert "never.created: never created" in out


def test_query_snapshot_appends(env):
    env["run"]("intake", "--rows", env["rows_file"](make_row()), "--no-writeback")
    env["run"]("query", KEY, "--snapshot")
    lines = (env["state"] / "snapshots.jsonl").read_text().splitlines()
    assert json.loads(lines[0])["state"] == "true"


def _context(env, *extra):
    return env["run"]("context", "--round", "002", "--reviewer", "reviewer-claude", "--condition", "C", *extra)


def test_context_refuses_incomplete_run_exit_4(env):
    env["run"]("intake", "--rows", env["rows_file"](make_row()), "--no-writeback")
    with (env["state"] / "receipts.jsonl").open("a") as f:
        f.write(json.dumps({"type": "run-start", "run_id": "crashed", "at": "2026-12-07T11:00:00+00:00"}) + "\n")
    assert _context(env, "--reconciled", KEY) == 4


def test_context_refuses_unclean_audit_exit_4(env):
    env["run"]("intake", "--rows", env["rows_file"](make_row()), "--no-writeback")
    with (env["state"] / "snapshots.jsonl").open("a") as f:
        for state, at in (("true", "2026-12-07T10:00:00+00:00"), ("neither", "2026-12-08T10:00:00+00:00")):
            f.write(json.dumps({"claim_key": KEY, "belief_id": "b-x", "state": state, "read_at": at,
                                "active_intake_ids": []}) + "\n")
    assert _context(env, "--reconciled", KEY) == 4


def test_context_requires_reconciled_flag(env):
    env["run"]("intake", "--rows", env["rows_file"](make_row()), "--no-writeback")
    assert _context(env) == 4


def test_context_package_frozen_with_hash_and_length(env):
    env["run"]("intake", "--rows", env["rows_file"](make_row()), "--no-writeback")
    assert _context(env, "--reconciled", KEY) == 0
    path = env["state"] / "context" / "002-reviewer-claude-C.json"
    package = json.loads(path.read_text())
    assert package["claim_keys"] == [KEY]
    assert package["evidence_intake_ids"] == ["pilot0-001-row-001"]
    assert len(package["belief_ids"]) == 1
    assert package["chars"] == len(package["text"])
    assert package["sha256"] == hashlib.sha256(package["text"].encode()).hexdigest()
    assert "DIAGNOSTIC" not in package["text"]
    before = path.read_bytes()
    assert _context(env, "--reconciled", KEY) != 0
    assert path.read_bytes() == before
    snapshots = (env["state"] / "snapshots.jsonl").read_text().splitlines()
    assert len(snapshots) == 1


def test_audit_ack_orphan(env, capsys):
    env["run"]("intake", "--rows", env["rows_file"](make_row()), "--no-writeback")
    assert env["run"]("audit", "--ack-orphan", "ev-123") == 0
    assert "ev-123" in (env["state"] / "orphan-acks.jsonl").read_text()


def test_neighbours_lists_store_and_pending_rows(env, monkeypatch):
    import httpx

    from pilot0.notion import NotionClient

    env["run"]("intake", "--rows", env["rows_file"](make_row()), "--no-writeback")
    page = json.loads((__import__("pathlib").Path(__file__).parent / "fixtures" / "notion_page.json").read_text())

    def pending_page(page_id, key, claim):
        props = json.loads(json.dumps(page["properties"]))
        props["Intake ID"]["title"][0]["plain_text"] = f"pilot0-002-row-00{page_id[-1]}"
        props["Claim key"]["rich_text"][0]["plain_text"] = key
        props["Canonical claim"]["rich_text"][0]["plain_text"] = claim
        props["Approval"]["select"] = {"name": "pending"}
        return {"object": "page", "id": page_id, "properties": props}

    # Two equivalent NEW proposals (same text) plus one that matches the stored claim.
    results = [
        pending_page("p1", "k.one", "A brand new claim."),
        pending_page("p2", "k.two", "A brand new claim."),
        pending_page("p3", "k.three", make_row().canonical_claim),
    ]
    written = {}

    def handler(request):
        if request.method == "POST":
            return httpx.Response(200, json={"results": results, "has_more": False, "next_cursor": None})
        written[request.url.path.rsplit("/", 1)[-1]] = json.loads(request.content)["properties"]["Nearest claims"]
        return httpx.Response(200, json={})

    monkeypatch.setenv("NOTION_TOKEN", "t")
    monkeypatch.setattr(cli, "NotionClient", lambda token: NotionClient(token, transport=httpx.MockTransport(handler)))
    assert env["run"]("neighbours", "--data-source", "ds-1") == 0
    text = {pid: props["rich_text"][0]["text"]["content"] for pid, props in written.items()}
    assert text["p1"].startswith("pending: k.two · 1.00")
    assert text["p3"].startswith(f"{KEY} · 1.00 · {make_row().canonical_claim}")


def test_audit_ack_rejected_clears_rejection(env):
    laundering = make_row(intake_id="pilot0-001-row-002", provenance="human-confirmed", disposition="confirm-support")
    env["run"]("intake", "--rows", env["rows_file"](make_row(), laundering), "--no-writeback")
    assert env["run"]("audit") == 1
    assert env["run"]("audit", "--ack-rejected", "pilot0-001-row-002") == 2  # a reason is required
    assert env["run"]("audit", "--ack-rejected", "pilot0-001-row-002", "--reason", "laundering row withdrawn") == 0
    acks = (env["state"] / "rejection-acks.jsonl").read_text()
    assert "laundering row withdrawn" in acks and "rejected_at" in acks


def test_audit_reports_incorrect_merge_as_criterion_violation(env, capsys):
    from pilot0.store import PilotStore
    from pilot0.rows import to_evidence_input

    env["run"]("intake", "--rows", env["rows_file"](make_row()), "--no-writeback")
    with PilotStore(str(env["state"].parent / "kuzu"), cli._EMBEDDER_FACTORY()) as store:
        store.create("Other claim.", "k.other",
                     to_evidence_input(make_row(intake_id="pilot0-001-row-002", claim_key="k.a")))
    capsys.readouterr()
    assert env["run"]("audit") == 1
    out = capsys.readouterr().out
    assert "incorrect_merges: ['pilot0-001-row-002']" in out
    assert "§11" in out
