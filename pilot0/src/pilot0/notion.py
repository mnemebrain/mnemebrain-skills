"""Notion row source and retryable writeback (spec §7 steps 5-6).

Rows come from the round's Scribe proposal data source. Writeback is fed from the receipt
log only: a failed writeback is retried from receipts, never by re-running intake.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from pilot0.intake import Receipt, ReceiptLog
from pilot0.rows import ProposalRow

NOTION_VERSION = "2025-09-03"
BASE_URL = "https://api.notion.com/v1"
_TEXT_LIMIT = 2000  # Notion's limit per rich_text content object

# Notion property name -> ProposalRow field (the Task 8 schema table; the scribe skill must agree)
TEXT_FIELDS = {
    "Claim key": "claim_key",
    "Canonical claim": "canonical_claim",
    "Model": "model",
    "Source ref": "source_ref",
    "Primary source": "primary_source",
    "Artifact ID": "artifact_id",
    "Artifact revision": "artifact_revision",
    "Paraphrase": "paraphrase",
    "Retracts": "retracts",
}
SELECT_FIELDS = {
    "Stance": "stance",
    "Producer": "producer",
    "Provider": "provider",
    "Condition": "condition",
    "Provenance": "provenance",
    "Disposition": "disposition",
    "Derivation method": "derivation_method",
    "Retraction reason": "retraction_reason",
    "Approval": "approval",
}
LIST_FIELDS = {"Parent refs": "parent_refs", "Context belief refs": "context_belief_refs"}
OPTIONAL_FIELDS = {"retracts", "retraction_reason", "disposition"}  # empty -> None
WRITEBACK_FIELDS = ("Nearest claims", "Belief ID", "Truth state", "Read at", "Intake outcome", "Intake detail")
# Every property of the Scribe proposal data source; docs are tested to list each one.
PROPERTIES: tuple[str, ...] = (
    "Intake ID",
    "NEW key",
    *TEXT_FIELDS,
    *SELECT_FIELDS,
    *LIST_FIELDS,
    "Observed at",
    *WRITEBACK_FIELDS,
)


def _plain(value: dict | None) -> str:
    if not value:
        return ""
    kind = value.get("type")
    if kind in ("title", "rich_text"):
        return "".join(part.get("plain_text", "") for part in value.get(kind) or [])
    if kind == "select":
        return (value.get("select") or {}).get("name", "")
    if kind == "date":
        return (value.get("date") or {}).get("start", "") or ""
    return ""


def row_from_page(page: dict) -> ProposalRow:
    props = page["properties"]
    values: dict = {"intake_id": _plain(props.get("Intake ID")), "row_page_id": page["id"]}
    for name, attr in {**TEXT_FIELDS, **SELECT_FIELDS}.items():
        text = _plain(props.get(name))
        values[attr] = (text or None) if attr in OPTIONAL_FIELDS else text
    for name, attr in LIST_FIELDS.items():
        values[attr] = [part.strip() for part in _plain(props.get(name)).split(",") if part.strip()]
    values["observed_at"] = _plain(props.get("Observed at"))
    values["is_new_key"] = bool((props.get("NEW key") or {}).get("checkbox"))
    return ProposalRow(**values)


def _rich_text(text: str) -> dict:
    # The 2000-character limit is per text object, so long text is split, never cut (PR review F5).
    parts = [text[i : i + _TEXT_LIMIT] for i in range(0, len(text), _TEXT_LIMIT)]
    return {"rich_text": [{"type": "text", "text": {"content": part}} for part in parts]}


def _select(name: str | None) -> dict:
    return {"select": {"name": name} if name else None}


def _date(start: str | None) -> dict:
    return {"date": {"start": start} if start else None}


class NotionClient:
    def __init__(self, token: str, *, transport: httpx.BaseTransport | None = None) -> None:
        self._http = httpx.Client(
            base_url=BASE_URL,
            headers={"Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION},
            transport=transport,
            timeout=30.0,
        )

    def _query(self, data_source_id: str, filter_: dict) -> list[dict]:
        pages: list[dict] = []
        body: dict = {"filter": filter_, "page_size": 100}
        while True:
            response = self._http.post(f"/data_sources/{data_source_id}/query", json=body)
            response.raise_for_status()
            data = response.json()
            pages.extend(p for p in data.get("results", []) if p.get("object", "page") == "page")
            if not data.get("has_more"):
                return pages
            body = {**body, "start_cursor": data["next_cursor"]}

    def query_rows(self, data_source_id: str) -> list[ProposalRow]:
        """Approved and corrected rows of a Scribe proposal data source."""
        filter_ = {
            "or": [
                {"property": "Approval", "select": {"equals": "approved"}},
                {"property": "Approval", "select": {"equals": "corrected"}},
            ]
        }
        return [row_from_page(p) for p in self._query(data_source_id, filter_)]

    def query_pending_new_keys(self, data_source_id: str) -> list[ProposalRow]:
        """Rows still awaiting approval that propose a NEW claim key (F7)."""
        filter_ = {
            "and": [
                {"property": "Approval", "select": {"equals": "pending"}},
                {"property": "NEW key", "checkbox": {"equals": True}},
            ]
        }
        return [row_from_page(p) for p in self._query(data_source_id, filter_)]

    def _patch(self, page_id: str, properties: dict) -> None:
        response = self._http.patch(f"/pages/{page_id}", json={"properties": properties})
        response.raise_for_status()

    def write_receipt(self, r: Receipt) -> None:
        if not r.row_page_id:
            raise ValueError(f"{r.intake_id}: receipt has no row_page_id")
        self._patch(
            r.row_page_id,
            {
                "Belief ID": _rich_text(r.belief_id or ""),
                "Truth state": _select(r.truth_state),
                "Read at": _date(r.read_at),
                "Intake outcome": _select(r.outcome),
                "Intake detail": _rich_text(r.detail),
            },
        )

    def write_neighbours(self, row_page_id: str, text: str) -> None:
        self._patch(row_page_id, {"Nearest claims": _rich_text(text)})


class AckLog:
    """Which receipts have been written back to Notion: JSONL lines {intake_id, at}."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def ack(self, r: Receipt) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            entry = {"intake_id": r.intake_id, "at": r.at, "acked_at": datetime.now(timezone.utc).isoformat()}
            f.write(json.dumps(entry) + "\n")

    def acked(self) -> set[tuple[str, str]]:
        if not self.path.exists():
            return set()
        lines = [json.loads(line) for line in self.path.read_text().splitlines() if line.strip()]
        return {(d["intake_id"], d["at"]) for d in lines}


def pending(log: ReceiptLog, acks: AckLog) -> list[Receipt]:
    """The latest receipt per (intake_id, Notion page) that has not been written back. Two pages
    carrying the same intake_id are two obligations (PR review F3)."""
    latest: dict[tuple[str, str | None], Receipt] = {}
    for r in log.all():
        latest[(r.intake_id, r.row_page_id)] = r
    done = acks.acked()
    return [r for r in latest.values() if r.row_page_id and (r.intake_id, r.at) not in done]


def retry_writebacks(client: NotionClient, log: ReceiptLog, acks: AckLog) -> tuple[int, int]:
    """Write back every pending receipt. Never touches the store. Returns (ok, failed)."""
    ok = failed = 0
    for r in pending(log, acks):
        try:
            client.write_receipt(r)
        except Exception:  # noqa: BLE001 - stays pending; reported in the count
            failed += 1
            continue
        acks.ack(r)
        ok += 1
    return ok, failed
