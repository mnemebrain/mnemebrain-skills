"""PilotStore: claim-key- and intake-id-addressed access to an embedded BeliefMemory.

Public BeliefMemory API only, except `get` (see there). Claim identity comes from the
claim_key tag, never from text similarity (spec §6).
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from uuid import UUID

from mnemebrain_core.engine import compute_truth_state
from mnemebrain_core.memory import BeliefMemory
from mnemebrain_core.models import Belief, BeliefType, Evidence, TruthState
from mnemebrain_core.providers.base import EmbeddingProvider, EvidenceInput

from pilot0.metadata import EvidenceMeta

# list_beliefs defaults to limit=50; every internal listing must see the whole store.
_ALL = 1_000_000
COLLISION_THRESHOLD = 0.92  # spec §7: do not tune


class _CrashingConnection:
    """Delegates to a Kùzu connection; exits on the first evidence edge written after an
    evidence node, i.e. inside lite's non-atomic upsert (F10)."""

    def __init__(self, conn) -> None:
        self._conn = conn
        self._node_written = False

    def execute(self, statement, *args, **kwargs):
        if statement.startswith("MERGE (e:EvidenceNode"):
            self._node_written = True
        elif self._node_written and "MERGE (b)-[:HAS_EVIDENCE]" in statement:
            os._exit(86)
        return self._conn.execute(statement, *args, **kwargs)

    def __getattr__(self, name):
        return getattr(self._conn, name)


def _install_crash_hooks(memory: BeliefMemory, point: str | None) -> None:
    """Preflight-only fault injection (spec §5, F10). Inert unless PILOT0_CRASH_AT names a
    hook; these wrap lite's private store because the crash windows are inside lite."""
    store = memory._store
    if point == "mid-upsert":
        store._conn = _CrashingConnection(store._conn)
    elif point == "mid-retract":
        update_evidence = store.update_evidence

        def crash_after_update(evidence):
            update_evidence(evidence)
            os._exit(86)  # evidence marked invalid; the belief upsert never happens

        store.update_evidence = crash_after_update


class PilotStore:
    def __init__(
        self,
        db_path: str,
        embedder: EmbeddingProvider | None = None,
        *,
        max_db_size: int = 1 << 30,
    ) -> None:
        if embedder is None:
            try:
                from mnemebrain_core.providers.embeddings.sentence_transformers import (
                    SentenceTransformerProvider,
                )
            except ImportError as exc:
                # Without embeddings lite falls back to exact-text identity and the
                # pre-write collision check becomes meaningless: never run degraded.
                raise RuntimeError("no embedder: install mnemebrain-lite[embeddings]") from exc
            embedder = SentenceTransformerProvider()
        self.embedder = embedder
        self.memory = BeliefMemory(db_path, embedder, max_db_size=max_db_size)
        _install_crash_hooks(self.memory, os.environ.get("PILOT0_CRASH_AT"))

    def close(self) -> None:
        self.memory.close()

    def __enter__(self) -> PilotStore:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # --- lookups -------------------------------------------------------------

    def beliefs_by_key(self, claim_key: str) -> list[Belief]:
        beliefs, _ = self.memory.list_beliefs(tag=claim_key, limit=_ALL)
        return beliefs

    def all_beliefs(self) -> list[Belief]:
        beliefs, _ = self.memory.list_beliefs(limit=_ALL)
        return beliefs

    def find_evidence(self, intake_id: str) -> list[tuple[Belief, Evidence]]:
        """Every evidence item, valid or retracted, on any belief, carrying this intake_id."""
        found = []
        for belief in self.all_beliefs():
            for ev in belief.evidence:
                meta = EvidenceMeta.from_source_ref(ev.source_ref)
                if meta is not None and meta.intake_id == intake_id:
                    found.append((belief, ev))
        return found

    def _by_similarity(self, text: str) -> list[tuple[Belief, float]]:
        # lite ranks by 0.7*sim + 0.3*confidence and cuts at `limit` before we sort by
        # similarity alone: a low-confidence close match must never be cut (review finding 1).
        matches = [(b, sim) for b, sim, _, _ in self.memory.search(text, limit=_ALL)]
        matches.sort(key=lambda m: m[1], reverse=True)
        return matches

    def similar(self, text: str, threshold: float = COLLISION_THRESHOLD) -> list[tuple[Belief, float]]:
        return [(b, sim) for b, sim in self._by_similarity(text) if sim >= threshold]

    def nearest(self, text: str, k: int = 3) -> list[tuple[Belief, float]]:
        """The k most similar beliefs, highest first, with no threshold of our own.

        lite's `search` only returns matches with cosine >= 0.3, so fewer than k may come back.
        """
        return self._by_similarity(text)[:k]

    def get(self, belief_id: UUID) -> Belief | None:
        # Deliberate private access: lite has no public get-by-id.
        return self.memory._store.get(belief_id)

    # --- writes --------------------------------------------------------------

    def create(self, claim: str, claim_key: str, ev: EvidenceInput) -> UUID:
        result = self.memory.believe(
            claim,
            [ev],
            belief_type=BeliefType.FACT,
            tags=[claim_key],
            source_agent="pilot0-intake",
        )
        return result.id

    def add(self, belief_id: UUID, ev: EvidenceInput) -> None:
        self.memory.revise(belief_id, ev)

    def retract(self, evidence_id: UUID) -> None:
        self.memory.retract(evidence_id)

    # --- reads ---------------------------------------------------------------

    def recompute(self, belief: Belief) -> tuple[TruthState, datetime]:
        """Truth state recomputed now (list_beliefs returns the state stored at the last write)."""
        return compute_truth_state(belief.evidence, belief.belief_type), datetime.now(timezone.utc)
