import math
from mnemebrain_core.providers.base import EvidenceInput
import sys
from datetime import timezone

import pytest
from mnemebrain_core.engine import compute_truth_state
from mnemebrain_core.models import BeliefType

from conftest import KeyedEmbedder, make_row
from pilot0.rows import to_evidence_input
from pilot0.store import PilotStore


def _ev(intake_id="pilot0-001-row-001", key="k.a", **kw):
    return to_evidence_input(make_row(intake_id=intake_id, claim_key=key, **kw))


def test_create_sets_fact_and_tag(store):
    bid = store.create("Claim A.", "k.a", _ev())
    belief = store.get(bid)
    assert belief.belief_type == BeliefType.FACT
    assert belief.tags == ["k.a"]


def _sixty(store):
    for i in range(60):
        store.create(f"Claim number {i}.", f"k.k{i}", _ev(intake_id=f"pilot0-001-row-{i:03d}", key=f"k.k{i}"))


def test_beliefs_by_key_beyond_50(store):
    _sixty(store)
    found = store.beliefs_by_key("k.k59")
    assert len(found) == 1 and found[0].claim == "Claim number 59."
    assert len(store.all_beliefs()) == 60


def test_find_evidence_beyond_50(store):
    _sixty(store)
    [(belief, ev)] = store.find_evidence("pilot0-001-row-059")
    assert belief.tags == ["k.k59"]
    assert ev.content == make_row().paraphrase


def test_find_evidence_includes_retracted(store):
    store.create("Claim A.", "k.a", _ev())
    [(_, ev)] = store.find_evidence("pilot0-001-row-001")
    store.retract(ev.id)
    [(_, ev2)] = store.find_evidence("pilot0-001-row-001")
    assert ev2.valid is False


def test_similar_threshold(tmp_path):
    s = PilotStore(str(tmp_path / "kuzu"), KeyedEmbedder(aliases={"para": "canon"}))
    bid = s.create("canon", "k.canon", _ev(key="k.canon"))
    [(belief, sim)] = s.similar("para")
    assert belief.id == bid and sim == pytest.approx(1.0)
    assert s.similar("other") == []


def test_refuses_degraded_mode(tmp_path, monkeypatch):
    # A None entry in sys.modules makes `import` raise ImportError.
    monkeypatch.setitem(sys.modules, "mnemebrain_core.providers.embeddings.sentence_transformers", None)
    with pytest.raises(RuntimeError, match="no embedder"):
        PilotStore(str(tmp_path / "kuzu"))


def test_recompute_matches_engine(store):
    bid = store.create("Claim A.", "k.a", _ev())
    store.add(bid, _ev(intake_id="pilot0-001-row-002", stance="attack"))
    belief = store.get(bid)
    state, read_at = store.recompute(belief)
    assert state == compute_truth_state(belief.evidence, belief.belief_type)
    assert read_at.tzinfo is not None and read_at.utcoffset() == timezone.utc.utcoffset(None)


class _ConeEmbedder:
    """3-D unit vectors: `query` on the z axis, each other text at (polar, azimuth) degrees.

    Cosine with the query = cos(polar). The azimuths spread the beliefs so that no two
    are >= 0.92 similar to each other (otherwise lite would merge them on creation).
    """

    def __init__(self, points: dict[str, tuple[float, float]]) -> None:
        self.points = points

    def embed(self, text: str) -> list[float]:
        polar, azimuth = (math.radians(x) for x in self.points.get(text, (0.0, 0.0)))
        return [math.sin(polar) * math.cos(azimuth), math.sin(polar) * math.sin(azimuth), math.cos(polar)]

    def similarity(self, a, b):
        return float(sum(x * y for x, y in zip(a, b, strict=True)))


def test_nearest_returns_top_k_sorted(tmp_path):
    points = {"c20": (20, 0), "c30": (30, 72), "c40": (40, 144), "c50": (50, 216), "c60": (60, 288)}
    s = PilotStore(str(tmp_path / "kuzu"), _ConeEmbedder(points))
    for i, text in enumerate(["c40", "c20", "c60", "c30", "c50"]):
        s.create(text, f"k.{text}", _ev(intake_id=f"pilot0-001-row-{i:03d}", key=f"k.{text}"))
    assert len(s.all_beliefs()) == 5  # nothing merged
    top = s.nearest("query", k=3)
    assert [b.claim for b, _ in top] == ["c20", "c30", "c40"]
    sims = [sim for _, sim in top]
    assert sims == sorted(sims, reverse=True)
    assert sims[0] == pytest.approx(math.cos(math.radians(20)))


class _OrthogonalEmbedder:
    """80-dim: `query` on axis 0; TARGET at cosine 0.95 to it; each D<i> at 0.80 to it on its
    own extra axis, so the distractors are only 0.64 similar to each other and never merge."""

    def embed(self, text):
        v = [0.0] * 80
        if text == "query":
            v[0] = 1.0
        elif text == "TARGET":
            v[0], v[1] = 0.95, math.sqrt(1 - 0.95**2)
        else:
            v[0], v[int(text[1:]) + 2] = 0.8, 0.6
        return v

    def similarity(self, a, b):
        return float(sum(x * y for x, y in zip(a, b, strict=True)))


def test_similar_and_nearest_not_truncated_by_rank(tmp_path):
    # Review finding 1: lite's search ranks by 0.7*sim + 0.3*confidence and cuts at the limit
    # before we filter by similarity. 55 confident beliefs at cosine 0.80 must not push a
    # low-confidence 0.95 match out of the collision check or the nearest list.
    s = PilotStore(str(tmp_path / "kuzu"), _OrthogonalEmbedder())
    weak = EvidenceInput(source_ref="x", content="c", polarity="supports", weight=0.6, reliability=0.6)
    strong = EvidenceInput(source_ref="x", content="c", polarity="supports", weight=0.9, reliability=0.9)
    target = s.create("TARGET", "k.target", weak)
    for _ in range(4):
        s.add(target, weak)
    for i in range(55):
        b = s.create(f"D{i}", f"k.d{i}", strong)
        s.add(b, strong)
    assert len(s.all_beliefs()) == 56
    assert [b.claim for b, _ in s.similar("query")] == ["TARGET"]
    assert s.nearest("query", 1)[0][0].claim == "TARGET"
