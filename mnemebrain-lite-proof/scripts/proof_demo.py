"""MnemeBrain Proof: Side-by-side comparison of belief memory vs flat dict memory.

Runs six scenarios demonstrating where flat key-value memory fails
and mnemebrain-lite handles things correctly.

No embeddings required — uses engine and models directly.

Usage:
    cd /path/to/mnemebrain-lite
    uv run python /path/to/this/script/proof_demo.py
"""

from __future__ import annotations

import math
import sys
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from mnemebrain_core.engine import compute_confidence, compute_truth_state, effective_weight
from mnemebrain_core.models import (
    Belief,
    BeliefType,
    Evidence,
    Polarity,
    TruthState,
)
from mnemebrain_core.working_memory import WorkingMemoryFrame, BeliefSnapshot, FrameContext, FrameStatus


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def header(title: str) -> None:
    print(f"\n{'=' * 70}")
    print(f"  {title}")
    print(f"{'=' * 70}")


def subheader(label: str) -> None:
    print(f"\n  --- {label} ---")


def compare(flat_label: str, flat_result: str, mb_label: str, mb_result: str) -> None:
    print(f"\n  {'Flat dict:':<16} {flat_label}")
    print(f"  {'  Result:':<16} {flat_result}")
    print(f"\n  {'MnemeBrain:':<16} {mb_label}")
    print(f"  {'  Result:':<16} {mb_result}")


def verdict(winner: str, why: str) -> None:
    print(f"\n  Winner: {winner}")
    print(f"  Why:    {why}")


# ---------------------------------------------------------------------------
# Scenario 1: Contradiction Detection
# ---------------------------------------------------------------------------

def scenario_contradiction() -> None:
    header("Scenario 1: Contradiction Detection")
    print("\n  Setup: Agent learns 'user is vegetarian' (msg 12),")
    print("         then 'user had steak last night' (msg 45).")

    # Flat dict approach
    flat_memory: dict[str, str] = {}
    flat_memory["diet"] = "vegetarian"  # msg 12
    flat_memory["diet"] = "eats meat"   # msg 45 — silently overwrites
    flat_has_conflict = False  # no way to know

    # MnemeBrain approach
    belief = Belief(claim="user is vegetarian", belief_type=BeliefType.PREFERENCE)
    ev_support = Evidence(
        belief_id=belief.id,
        source_ref="msg_12",
        content="They said no meat please",
        polarity=Polarity.SUPPORTS,
        weight=0.8,
        reliability=0.9,
    )
    ev_attack = Evidence(
        belief_id=belief.id,
        source_ref="msg_45",
        content="User had steak last night",
        polarity=Polarity.ATTACKS,
        weight=0.8,
        reliability=0.85,
    )
    belief.evidence = [ev_support, ev_attack]
    belief.truth_state = compute_truth_state(belief.evidence, belief.belief_type)
    belief.confidence = compute_confidence(belief.evidence, belief.belief_type)

    compare(
        flat_label=f"memory['diet'] = '{flat_memory['diet']}'",
        flat_result=f"Conflict detected? {flat_has_conflict}. Old value lost.",
        mb_label=f"truth_state = {belief.truth_state.value}, confidence = {belief.confidence:.3f}",
        mb_result=f"Conflict detected? {belief.truth_state == TruthState.BOTH}. Both pieces of evidence preserved.",
    )
    verdict(
        "MnemeBrain",
        "Detects contradiction explicitly. Flat dict silently overwrites.",
    )


# ---------------------------------------------------------------------------
# Scenario 2: Evidence Retraction
# ---------------------------------------------------------------------------

def scenario_retraction() -> None:
    header("Scenario 2: Evidence Retraction")
    print("\n  Setup: 'Meeting at 3pm' came from a calendar invite.")
    print("         The invite is cancelled. Retract that evidence.")

    # Flat dict approach
    flat_memory = {
        "meeting_time": "3pm",
        "meeting_room": "Room A",
        "meeting_prep": "Print slides for 3pm meeting",
    }
    # To retract, you have to manually find and remove all derived keys
    del flat_memory["meeting_time"]
    # But did you remember meeting_prep? It still references "3pm meeting"
    flat_stale_refs = [k for k, v in flat_memory.items() if "3pm" in v or "meeting" in v.lower()]

    # MnemeBrain approach
    belief = Belief(claim="meeting is at 3pm", belief_type=BeliefType.FACT)
    calendar_evidence = Evidence(
        belief_id=belief.id,
        source_ref="calendar_invite_123",
        content="Calendar invite: team sync at 3pm in Room A",
        polarity=Polarity.SUPPORTS,
        weight=0.9,
        reliability=0.95,
    )
    belief.evidence = [calendar_evidence]
    belief.truth_state = compute_truth_state(belief.evidence, belief.belief_type)
    belief.confidence = compute_confidence(belief.evidence, belief.belief_type)
    pre_retract = f"truth_state={belief.truth_state.value}, confidence={belief.confidence:.3f}"

    # Retract: mark evidence invalid, recompute
    calendar_evidence.valid = False
    belief.truth_state = compute_truth_state(belief.evidence, belief.belief_type)
    belief.confidence = compute_confidence(belief.evidence, belief.belief_type)
    post_retract = f"truth_state={belief.truth_state.value}, confidence={belief.confidence:.3f}"

    compare(
        flat_label="Manually deleted meeting_time key",
        flat_result=f"Stale references remain: {flat_stale_refs}",
        mb_label=f"Before retract: {pre_retract}",
        mb_result=f"After retract:  {post_retract}. Evidence still in ledger (valid=False) for audit.",
    )
    verdict(
        "MnemeBrain",
        "One retract call cascades. Flat dict leaves stale references.",
    )


# ---------------------------------------------------------------------------
# Scenario 3: Time Decay
# ---------------------------------------------------------------------------

def scenario_time_decay() -> None:
    header("Scenario 3: Time Decay")
    print("\n  Setup: Prediction 'stock will rise tomorrow' stored 10 days ago.")
    print("         How much weight does it still carry?")

    # Flat dict approach
    flat_memory = {"prediction": "stock will rise tomorrow"}
    flat_age_days = 10
    flat_weight = 1.0  # flat memory has no decay concept

    # MnemeBrain approach — create evidence dated 10 days ago
    belief = Belief(claim="stock will rise tomorrow", belief_type=BeliefType.PREDICTION)
    old_evidence = Evidence(
        belief_id=belief.id,
        source_ref="analyst_report",
        content="Technical analysis suggests upward trend",
        polarity=Polarity.SUPPORTS,
        weight=0.8,
        reliability=0.7,
        timestamp=datetime.now(timezone.utc) - timedelta(days=10),
    )
    belief.evidence = [old_evidence]

    decayed_weight = effective_weight(old_evidence, BeliefType.PREDICTION)
    original_weight = old_evidence.weight * old_evidence.reliability
    decay_pct = (decayed_weight / original_weight * 100) if original_weight > 0 else 0

    belief.truth_state = compute_truth_state(belief.evidence, belief.belief_type)
    belief.confidence = compute_confidence(belief.evidence, belief.belief_type)

    # Also show a FACT for comparison
    fact_evidence = Evidence(
        belief_id=uuid4(),
        source_ref="reference",
        content="same weight and reliability",
        polarity=Polarity.SUPPORTS,
        weight=0.8,
        reliability=0.7,
        timestamp=datetime.now(timezone.utc) - timedelta(days=10),
    )
    fact_weight = effective_weight(fact_evidence, BeliefType.FACT)
    fact_pct = (fact_weight / original_weight * 100) if original_weight > 0 else 0

    compare(
        flat_label=f"memory['prediction'] = '{flat_memory['prediction']}'",
        flat_result=f"Weight after {flat_age_days} days: {flat_weight:.1f} (100% — no decay)",
        mb_label=f"Prediction half-life: 3 days. Evidence age: 10 days.",
        mb_result=(
            f"Effective weight: {decayed_weight:.4f} ({decay_pct:.1f}% of original). "
            f"truth_state={belief.truth_state.value}, confidence={belief.confidence:.3f}.\n"
            f"  {'':>15} Compare: same evidence as FACT (365d half-life) retains {fact_pct:.1f}%."
        ),
    )
    verdict(
        "MnemeBrain",
        "Stale predictions fade automatically. Stable facts persist. Flat dict treats both the same.",
    )


# ---------------------------------------------------------------------------
# Scenario 4: Explainability
# ---------------------------------------------------------------------------

def scenario_explainability() -> None:
    header("Scenario 4: Explainability")
    print("\n  Setup: Someone asks 'Why does the agent think the user is vegetarian?'")

    # Flat dict approach
    flat_memory = {"diet": "vegetarian"}

    # MnemeBrain approach
    belief = Belief(claim="user is vegetarian", belief_type=BeliefType.PREFERENCE)
    ev1 = Evidence(
        belief_id=belief.id,
        source_ref="msg_12",
        content="They said 'no meat please'",
        polarity=Polarity.SUPPORTS,
        weight=0.8,
        reliability=0.9,
    )
    ev2 = Evidence(
        belief_id=belief.id,
        source_ref="msg_30",
        content="Ordered a veggie burger",
        polarity=Polarity.SUPPORTS,
        weight=0.6,
        reliability=0.7,
    )
    ev3 = Evidence(
        belief_id=belief.id,
        source_ref="msg_5",
        content="Mentioned liking BBQ ribs (old message)",
        polarity=Polarity.ATTACKS,
        weight=0.5,
        reliability=0.6,
    )
    # Mark ev3 as retracted
    ev3.valid = False

    belief.evidence = [ev1, ev2, ev3]
    belief.truth_state = compute_truth_state(belief.evidence, belief.belief_type)
    belief.confidence = compute_confidence(belief.evidence, belief.belief_type)

    supporting = [e for e in belief.evidence if e.valid and e.polarity == Polarity.SUPPORTS]
    attacking = [e for e in belief.evidence if e.valid and e.polarity == Polarity.ATTACKS]
    expired = [e for e in belief.evidence if not e.valid]

    subheader("Flat dict")
    print(f"  memory['diet'] = '{flat_memory['diet']}'")
    print("  That's it. No source. No confidence. No history.")

    subheader("MnemeBrain explain()")
    print(f"  Claim: {belief.claim}")
    print(f"  Truth state: {belief.truth_state.value}")
    print(f"  Confidence: {belief.confidence:.3f}")
    print(f"  Supporting evidence ({len(supporting)}):")
    for e in supporting:
        w = effective_weight(e, belief.belief_type)
        print(f"    - [{e.source_ref}] \"{e.content}\" (effective_weight={w:.3f})")
    print(f"  Attacking evidence ({len(attacking)}):")
    if not attacking:
        print("    (none active)")
    print(f"  Retracted evidence ({len(expired)}):")
    for e in expired:
        print(f"    - [{e.source_ref}] \"{e.content}\" (retracted, kept for audit)")

    verdict(
        "MnemeBrain",
        "Full justification chain. Flat dict has zero provenance.",
    )


# ---------------------------------------------------------------------------
# Scenario 5: Confidence Ranking
# ---------------------------------------------------------------------------

def scenario_confidence() -> None:
    header("Scenario 5: Confidence Ranking")
    print("\n  Setup: Two beliefs exist. Which should the agent trust more?")
    print("         Belief A: 3 pieces of high-reliability evidence")
    print("         Belief B: 1 piece of low-reliability evidence")

    # Flat dict approach
    flat_memory = {
        "belief_a": "the sky is blue",
        "belief_b": "it will rain tomorrow",
    }

    # MnemeBrain approach
    belief_a = Belief(claim="the sky is blue", belief_type=BeliefType.FACT)
    for i in range(3):
        belief_a.evidence.append(Evidence(
            belief_id=belief_a.id,
            source_ref=f"source_{i}",
            content=f"Observation {i+1} confirming blue sky",
            polarity=Polarity.SUPPORTS,
            weight=0.85,
            reliability=0.9,
        ))
    belief_a.truth_state = compute_truth_state(belief_a.evidence, belief_a.belief_type)
    belief_a.confidence = compute_confidence(belief_a.evidence, belief_a.belief_type)

    belief_b = Belief(claim="it will rain tomorrow", belief_type=BeliefType.PREDICTION)
    belief_b.evidence.append(Evidence(
        belief_id=belief_b.id,
        source_ref="rumor",
        content="Someone mentioned rain",
        polarity=Polarity.SUPPORTS,
        weight=0.4,
        reliability=0.3,
    ))
    belief_b.truth_state = compute_truth_state(belief_b.evidence, belief_b.belief_type)
    belief_b.confidence = compute_confidence(belief_b.evidence, belief_b.belief_type)

    subheader("Flat dict")
    print(f"  memory has 2 entries. Both are strings. No way to rank.")
    print(f"  'belief_a': '{flat_memory['belief_a']}'")
    print(f"  'belief_b': '{flat_memory['belief_b']}'")
    print(f"  Which does the agent trust more? Unknown.")

    subheader("MnemeBrain")
    print(f"  Belief A: \"{belief_a.claim}\"")
    print(f"    truth_state={belief_a.truth_state.value}, confidence={belief_a.confidence:.3f}")
    print(f"    evidence: {len(belief_a.evidence)} pieces, all high-reliability")
    print(f"  Belief B: \"{belief_b.claim}\"")
    print(f"    truth_state={belief_b.truth_state.value}, confidence={belief_b.confidence:.3f}")
    print(f"    evidence: {len(belief_b.evidence)} piece, low-reliability")
    print(f"\n  Ranking: Belief A ({belief_a.confidence:.3f}) >> Belief B ({belief_b.confidence:.3f})")

    verdict(
        "MnemeBrain",
        "Computed confidence from evidence. Flat dict treats all entries equally.",
    )


# ---------------------------------------------------------------------------
# Scenario 6: Working Memory Frames
# ---------------------------------------------------------------------------

def scenario_working_memory() -> None:
    header("Scenario 6: Working Memory for Multi-Step Reasoning")
    print("\n  Setup: Agent needs to reason over multiple beliefs to answer a")
    print("         complex question. It must load relevant context, reason,")
    print("         track intermediate steps, and commit conclusions.")

    # Flat dict approach
    subheader("Flat dict")
    print("  # You build this by hand every time:")
    print("  context = {}")
    print("  context['relevant'] = [memory[k] for k in memory if 'auth' in k]")
    print("  context['scratch'] = {}  # hope you clean this up later")
    print("  context['scratch']['step_1'] = 'JWT is standard'")
    print("  # No TTL. No conflict detection on loaded beliefs.")
    print("  # No way to commit conclusions back atomically.")
    print("  # No auto-loading of semantically relevant beliefs.")
    print("  # If you forget to clean up, stale context pollutes future reasoning.")

    # MnemeBrain approach — demonstrate the frame data structures
    subheader("MnemeBrain WorkingMemoryFrame")

    # Simulate a frame with loaded beliefs
    frame = WorkingMemoryFrame(
        query="should we refactor auth?",
        source_agent="planning-agent",
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=300),
    )

    # Simulate loaded belief snapshots
    snap_1 = BeliefSnapshot(
        belief_id=uuid4(),
        claim="auth uses JWT tokens",
        truth_state=TruthState.TRUE,
        confidence=0.85,
        belief_type=BeliefType.FACT,
        evidence_count=3,
        conflict=False,
        loaded_at=datetime.now(timezone.utc),
    )
    snap_2 = BeliefSnapshot(
        belief_id=uuid4(),
        claim="JWT tokens expire after 1 hour",
        truth_state=TruthState.TRUE,
        confidence=0.72,
        belief_type=BeliefType.FACT,
        evidence_count=2,
        conflict=False,
        loaded_at=datetime.now(timezone.utc),
    )
    snap_3 = BeliefSnapshot(
        belief_id=uuid4(),
        claim="auth system is reliable",
        truth_state=TruthState.BOTH,
        confidence=0.48,
        belief_type=BeliefType.INFERENCE,
        evidence_count=4,
        conflict=True,
        loaded_at=datetime.now(timezone.utc),
    )

    frame.active_beliefs = [snap_1.belief_id, snap_2.belief_id, snap_3.belief_id]
    frame.belief_snapshots = {
        snap_1.belief_id: snap_1,
        snap_2.belief_id: snap_2,
        snap_3.belief_id: snap_3,
    }
    frame.scratchpad = {
        "step_1": "JWT is well-established standard",
        "step_2": "But reliability evidence conflicts — needs investigation",
    }
    frame.step_count = 2

    beliefs = list(frame.belief_snapshots.values())
    conflicts = [s for s in beliefs if s.conflict]

    print(f"  Frame query: \"{frame.query}\"")
    print(f"  Status: {frame.status.value}")
    print(f"  TTL: 300 seconds (auto-expires)")
    print(f"  Loaded beliefs: {len(beliefs)}")
    for s in beliefs:
        conflict_tag = " ** CONFLICT **" if s.conflict else ""
        print(f"    - \"{s.claim}\" (confidence={s.confidence:.2f}, "
              f"truth_state={s.truth_state.value}){conflict_tag}")
    print(f"  Conflicts detected: {len(conflicts)}")
    if conflicts:
        for c in conflicts:
            print(f"    - \"{c.claim}\" has contradictory evidence ({c.evidence_count} pieces)")
    print(f"  Scratchpad steps: {frame.step_count}")
    for key, val in frame.scratchpad.items():
        print(f"    {key}: \"{val}\"")
    print(f"  Commit: new beliefs written back to graph atomically")
    print(f"  Abandon: frame discarded, no side effects")

    verdict(
        "MnemeBrain",
        "Structured reasoning episodes with auto-loaded context, conflict\n"
        "         detection, TTL expiry, and atomic commit. Flat dict has none of this.",
    )


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

def summary() -> None:
    header("Summary: What Flat Memory Can't Do")
    scenarios = [
        ("Contradiction detection", "Silently overwrites", "Explicit BOTH state"),
        ("Evidence retraction",     "Manual, error-prone", "One call, auto-cascade"),
        ("Time decay",              "None — stale forever", "Automatic per belief type"),
        ("Explainability",          "Zero provenance",     "Full justification chain"),
        ("Confidence ranking",      "All entries equal",   "Evidence-based scoring"),
        ("Working memory",          "Ad-hoc, no cleanup",  "Frames with TTL + commit"),
    ]
    print(f"\n  {'Scenario':<26} {'Flat dict':<24} {'MnemeBrain'}")
    print(f"  {'-'*26} {'-'*24} {'-'*28}")
    for name, flat, mb in scenarios:
        print(f"  {name:<26} {flat:<24} {mb}")
    print(f"\n  MnemeBrain wins all six. The advantages compound in production:")
    print(f"  agents that can explain themselves, detect conflicts, fade stale")
    print(f"  information, and reason in structured episodes are fundamentally")
    print(f"  more reliable than those that can't.\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    print("\n" + "=" * 70)
    print("  MNEMEBRAIN PROOF: Belief Memory vs Flat Dict Memory")
    print("  6 scenarios. Side-by-side. No embeddings required.")
    print("=" * 70)

    scenario_contradiction()
    scenario_retraction()
    scenario_time_decay()
    scenario_explainability()
    scenario_confidence()
    scenario_working_memory()
    summary()


if __name__ == "__main__":
    main()
