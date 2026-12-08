"""`pilot0` command line: intake, writeback, neighbours, query, context, audit."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from pilot0.audit import ack_orphan, ack_rejection, audit
from pilot0.intake import IntakeHalted, Receipt, ReceiptLog, ingest
from pilot0.metadata import PRODUCERS
from pilot0.notion import AckLog, NotionClient, retry_writebacks
from pilot0.query import append_snapshot, format_report, report
from pilot0.rows import load_rows_json
from pilot0.store import PilotStore

# Tests replace this with a factory returning a deterministic embedder; None means the
# real local sentence-transformers model.
_EMBEDDER_FACTORY: Callable[[], object | None] = lambda: None  # noqa: E731

DIAGNOSTIC_BANNER = "DIAGNOSTIC — not reviewer context"
EXIT_REJECTED, EXIT_NO_TOKEN, EXIT_HALTED, EXIT_GATE = 1, 2, 3, 4


@dataclass
class State:
    dir: Path

    @property
    def receipts(self) -> ReceiptLog:
        return ReceiptLog(self.dir / "receipts.jsonl")

    @property
    def acks(self) -> AckLog:
        return AckLog(self.dir / "acks.jsonl")

    @property
    def snapshots(self) -> Path:
        return self.dir / "snapshots.jsonl"

    @property
    def orphan_acks(self) -> Path:
        return self.dir / "orphan-acks.jsonl"

    @property
    def rejection_acks(self) -> Path:
        return self.dir / "rejection-acks.jsonl"

    @property
    def context_dir(self) -> Path:
        return self.dir / "context"


def _store(args) -> PilotStore:
    return PilotStore(args.db, _EMBEDDER_FACTORY())


def _notion() -> NotionClient | None:
    token = os.environ.get("NOTION_TOKEN")
    if not token:
        print("NOTION_TOKEN is not set", file=sys.stderr)
        return None
    return NotionClient(token)


def _line(r: Receipt) -> str:
    return f"{r.intake_id} {r.outcome} {r.truth_state or '-'} {r.detail}".rstrip()


# --- commands -----------------------------------------------------------------------


def cmd_intake(args, state: State) -> int:
    client = None
    if args.data_source:
        client = _notion()
        if client is None:
            return EXIT_NO_TOKEN
        rows = client.query_rows(args.data_source)
    else:
        rows = load_rows_json(Path(args.rows))
    write = client is not None and not args.no_writeback
    acks = state.acks

    def on_receipt(r: Receipt) -> None:
        print(_line(r))
        if write and r.row_page_id:
            client.write_receipt(r)  # a failure leaves it pending for `pilot0 writeback`
            acks.ack(r)

    with _store(args) as store:
        try:
            receipts = ingest(store, rows, state.receipts, writeback=on_receipt)
        except IntakeHalted as halted:
            print(f"HALTED: {_line(halted.receipt)}")
            return EXIT_HALTED
    return EXIT_REJECTED if any(r.outcome == "rejected-invalid" for r in receipts) else 0


def cmd_writeback(args, state: State) -> int:
    client = _notion()
    if client is None:
        return EXIT_NO_TOKEN
    ok, failed = retry_writebacks(client, state.receipts, state.acks)
    print(f"ok={ok} failed={failed}")
    return 0 if failed == 0 else 1


def cmd_neighbours(args, state: State) -> int:
    client = _notion()
    if client is None:
        return EXIT_NO_TOKEN
    rows = client.query_pending_new_keys(args.data_source)
    with _store(args) as store:
        vectors = [store.embedder.embed(r.canonical_claim) for r in rows]
        for i, row in enumerate(rows):
            entries = [
                (sim, f"{', '.join(b.tags) or '?'} · {sim:.2f} · {b.claim}")
                for b, sim in store.nearest(row.canonical_claim, 3)
            ]
            # F15: equivalent NEW proposals in the same batch are shown next to each other.
            for j, other in enumerate(rows):
                if j == i:  # by position: a duplicated intake_id must not hide a peer
                    continue
                sim = store.embedder.similarity(vectors[i], vectors[j])
                if sim >= 0.3:
                    entries.append((sim, f"pending: {other.claim_key} · {sim:.2f} · {other.canonical_claim}"))
            entries.sort(key=lambda e: e[0], reverse=True)
            text = "\n".join(text for _, text in entries) or "no similar claims"
            client.write_neighbours(row.row_page_id, text)
            print(f"{row.intake_id}: {len(entries)} neighbours")
    return 0


def cmd_query(args, state: State) -> int:
    print(DIAGNOSTIC_BANNER)
    with _store(args) as store:
        for key in args.keys:
            r = report(store, key)
            if r is None:
                print(f"{key}: never created")
                continue
            print(format_report(r))
            if args.snapshot:
                append_snapshot(state.snapshots, r)
    return 0


def cmd_context(args, state: State) -> int:
    """The only way to produce reviewer context (F13 gate, F8 frozen packages)."""
    path = state.context_dir / f"{args.round}-{args.reviewer}-{args.condition}.json"
    if path.exists():
        print(f"{path} already exists: packages are frozen, never overwritten", file=sys.stderr)
        return 1
    if not args.reconciled:
        print("refused: pass --reconciled KEY... once the round's reconciliation, including retractions, is done",
              file=sys.stderr)
        return EXIT_GATE
    log = state.receipts
    if not log.last_run_complete():
        print("refused: the last intake run did not complete", file=sys.stderr)
        return EXIT_GATE
    with _store(args) as store:
        result = audit(store, log, state.snapshots, state.orphan_acks, state.rejection_acks)
        if not result.clean:
            print("refused: audit is not clean (run `pilot0 audit`)", file=sys.stderr)
            return EXIT_GATE
        reports = []
        for key in args.reconciled:
            r = report(store, key)
            if r is None:
                print(f"refused: {key} was never created", file=sys.stderr)
                return EXIT_GATE
            reports.append(r)
    text = "\n\n".join(format_report(r) for r in reports) + "\n"
    package = {
        "round": args.round,
        "reviewer": args.reviewer,
        "condition": args.condition,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "claim_keys": [r.claim_key for r in reports],
        "belief_ids": [r.belief_id for r in reports],
        "evidence_intake_ids": [m.intake_id for r in reports for m in r.support.items + r.attack.items],
        "text": text,
        "chars": len(text),
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:  # "x": never overwrite, even in a race
        json.dump(package, f, indent=1)
    for r in reports:
        append_snapshot(state.snapshots, r)
    print(f"wrote {path} ({package['chars']} chars, sha256 {package['sha256'][:12]})")
    return 0


def cmd_audit(args, state: State) -> int:
    for evidence_id in args.ack_orphan or []:
        ack_orphan(state.orphan_acks, evidence_id)
    if args.ack_rejected:
        try:
            ack_rejection(state.rejection_acks, state.receipts, args.ack_rejected, args.reason or "", args.page)
        except ValueError as exc:
            print(f"--ack-rejected: {exc}", file=sys.stderr)
            return 2
    with _store(args) as store:
        result = audit(store, state.receipts, state.snapshots, state.orphan_acks, state.rejection_acks)
    for name, value in vars(result).items():
        if value:
            print(f"{name}: {value}")
    if result.incorrect_merges:
        print(
            "incorrect committed merges are recorded for this store: the §11 criterion "
            "'zero incorrect committed claim merges' is violated, and retraction does not undo it. "
            "Stop and investigate (spec §11); the owner decides whether to restart the run on a fresh store."
        )
    print("audit: clean" if result.clean else "audit: NOT clean")
    return 0 if result.clean else 1


# --- parser -------------------------------------------------------------------------


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--db", required=True, help="local Kùzu store path (never the deployed service)")
    common.add_argument("--state-dir", default="./pilot0-state", help="receipts, acks, snapshots, context packages")

    parser = argparse.ArgumentParser(prog="pilot0", description="EXPERIMENTAL Pilot 0 tooling (disposable)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("intake", parents=[common], help="ingest approved rows")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--rows", help="JSON array of rows")
    source.add_argument("--data-source", help="Notion Scribe proposal data source id")
    p.add_argument("--no-writeback", action="store_true")
    p.set_defaults(func=cmd_intake)

    p = sub.add_parser("writeback", parents=[common], help="retry pending Notion writebacks from receipts")
    p.set_defaults(func=cmd_writeback)

    p = sub.add_parser("neighbours", parents=[common], help="write Nearest claims on pending NEW-key rows")
    p.add_argument("--data-source", required=True)
    p.set_defaults(func=cmd_neighbours)

    p = sub.add_parser("query", parents=[common], help="diagnostic report per claim key")
    p.add_argument("keys", nargs="+", metavar="KEY")
    p.add_argument("--snapshot", action="store_true")
    p.set_defaults(func=cmd_query)

    p = sub.add_parser("context", parents=[common], help="frozen reviewer context package (gated)")
    p.add_argument("--round", required=True)
    p.add_argument("--reviewer", required=True, choices=[k for k in PRODUCERS if k != "owner"])
    p.add_argument("--condition", required=True, choices=["C"])
    p.add_argument("--reconciled", nargs="+", metavar="KEY")
    p.set_defaults(func=cmd_context)

    p = sub.add_parser("audit", parents=[common], help="integrity audit")
    p.add_argument("--ack-orphan", action="append", metavar="EVIDENCE_ID")
    p.add_argument("--ack-rejected", metavar="INTAKE_ID",
                   help="owner resolved one rejected row outside intake (needs --reason)")
    p.add_argument("--reason", help="the owner's resolution reason for --ack-rejected")
    p.add_argument("--page", metavar="ROW_PAGE_ID",
                   help="the rejected row's Notion page, when several pages share the intake id")
    p.set_defaults(func=cmd_audit)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    return args.func(args, State(Path(args.state_dir)))


if __name__ == "__main__":
    sys.exit(main())
