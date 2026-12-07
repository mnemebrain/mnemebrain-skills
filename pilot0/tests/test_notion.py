import json
from pathlib import Path

import httpx
import pytest

from conftest import make_row
from pilot0.intake import Receipt, ReceiptLog, ingest
from pilot0.notion import AckLog, NotionClient, pending, retry_writebacks, row_from_page

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "notion_page.json").read_text())


def _client(handler):
    return NotionClient("secret-token", transport=httpx.MockTransport(handler))


def test_row_from_page_maps_all_fields():
    row = row_from_page(FIXTURE)
    assert row.intake_id == "pilot0-003-row-007"
    assert row.claim_key == "veyract.memory.access.mediated"
    assert row.is_new_key is True
    assert row.canonical_claim == "Veyract mediates all agent access to memory."
    assert (row.stance, row.producer, row.provider, row.model) == ("attack", "reviewer-chatgpt", "openai", "gpt-5.2")
    assert (row.condition, row.provenance, row.disposition) == ("C", "agent-asserted", None)
    assert (row.source_ref, row.primary_source) == ("notion:block-42", "artifact:spec-v3")
    assert (row.artifact_id, row.artifact_revision) == ("notion:artifact-3", "v3")
    assert row.observed_at == "2026-12-07T10:00:00+00:00"
    assert row.derivation_method == "context-derived"
    assert row.parent_refs == ["pilot0-002-row-001", "pilot0-002-row-004"]
    assert row.context_belief_refs == ["b-1", "b-2"]
    assert row.paraphrase == "ChatGPT says agents can reach memory without Veyract."
    assert (row.retracts, row.retraction_reason) == (None, None)
    assert row.approval == "approved"
    assert row.row_page_id == "page-0001"


def test_query_paginates_and_filters():
    requests = []

    def handler(request):
        requests.append(request)
        body = json.loads(request.content)
        if "start_cursor" not in body:
            return httpx.Response(200, json={"results": [FIXTURE], "has_more": True, "next_cursor": "cur-2"})
        return httpx.Response(200, json={"results": [FIXTURE | {"id": "page-0002"}], "has_more": False, "next_cursor": None})

    rows = _client(handler).query_rows("ds-123")
    assert [r.row_page_id for r in rows] == ["page-0001", "page-0002"]
    assert len(requests) == 2
    first, second = (json.loads(r.content) for r in requests)
    assert requests[0].url.path == "/v1/data_sources/ds-123/query"
    assert second["start_cursor"] == "cur-2"
    assert first["filter"] == {
        "or": [
            {"property": "Approval", "select": {"equals": "approved"}},
            {"property": "Approval", "select": {"equals": "corrected"}},
        ]
    }
    assert requests[0].headers["Notion-Version"] == "2025-09-03"
    assert requests[0].headers["Authorization"] == "Bearer secret-token"


def test_neighbours_patch_body():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={})

    _client(handler).write_neighbours("page-0001", "k.a · 0.87 · Canon A")
    [req] = seen
    assert req.method == "PATCH" and req.url.path == "/v1/pages/page-0001"
    props = json.loads(req.content)["properties"]
    assert list(props) == ["Nearest claims"]
    assert props["Nearest claims"]["rich_text"][0]["text"]["content"] == "k.a · 0.87 · Canon A"


def test_write_receipt_patch_body():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={})

    receipt = Receipt(intake_id="pilot0-001-row-001", outcome="created", at="2026-12-07T10:00:00+00:00",
                      belief_id="b-1", truth_state="true", read_at="2026-12-07T10:00:01+00:00",
                      row_page_id="page-0001", detail="nearest: none")
    _client(handler).write_receipt(receipt)
    props = json.loads(seen[0].content)["properties"]
    assert set(props) == {"Belief ID", "Truth state", "Read at", "Intake outcome", "Intake detail"}
    assert props["Truth state"] == {"select": {"name": "true"}}
    assert props["Intake outcome"] == {"select": {"name": "created"}}
    assert props["Read at"] == {"date": {"start": "2026-12-07T10:00:01+00:00"}}
    assert props["Belief ID"]["rich_text"][0]["text"]["content"] == "b-1"


def test_write_receipt_raises_on_error():
    client = _client(lambda request: httpx.Response(409, json={"message": "conflict"}))
    with pytest.raises(httpx.HTTPStatusError):
        client.write_receipt(Receipt(intake_id="x", outcome="created", at="t", row_page_id="page-0001"))


def test_failed_writeback_stays_pending_then_retries(store, tmp_path):
    statuses = iter([503, 200])
    client = _client(lambda request: httpx.Response(next(statuses), json={}))
    log = ReceiptLog(tmp_path / "receipts.jsonl")
    acks = AckLog(tmp_path / "acks.jsonl")

    def writeback(receipt):
        client.write_receipt(receipt)
        acks.ack(receipt)

    [r] = ingest(store, [make_row(row_page_id="page-0001")], log, writeback=writeback)
    assert r.outcome == "created"
    assert [p.intake_id for p in pending(log, acks)] == ["pilot0-001-row-001"]
    assert retry_writebacks(client, log, acks) == (1, 0)
    assert pending(log, acks) == []
    assert len(store.find_evidence("pilot0-001-row-001")) == 1


def test_pending_keeps_each_page_for_a_shared_intake_id(tmp_path):
    # PR review F3: two Notion pages carrying the same intake_id are two writeback obligations.
    log, acks = ReceiptLog(tmp_path / "receipts.jsonl"), AckLog(tmp_path / "acks.jsonl")
    a = Receipt(intake_id="pilot0-001-row-001", outcome="created", at="2026-12-07T10:00:00+00:00", row_page_id="page-A")
    b = Receipt(intake_id="pilot0-001-row-001", outcome="skipped-already-ingested", at="2026-12-07T10:00:01+00:00",
                row_page_id="page-B")
    log.append(a)
    log.append(b)
    acks.ack(b)
    assert [(r.row_page_id, r.outcome) for r in pending(log, acks)] == [("page-A", "created")]


def test_long_rich_text_is_split_not_truncated():
    # PR review F5: Notion caps each text object at 2000 chars, not the property.
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={})

    text = "x" * 4500
    _client(handler).write_neighbours("page-1", text)
    parts = seen[0]["properties"]["Nearest claims"]["rich_text"]
    assert [len(p["text"]["content"]) for p in parts] == [2000, 2000, 500]
    assert "".join(p["text"]["content"] for p in parts) == text
