# Multi-Step Reasoning with MnemeBrain Working Memory Frames

MnemeBrain's Working Memory Frame API gives your agent an ephemeral workspace for
multi-step reasoning. The flow is:

1. **Open a frame** -- loads relevant beliefs from the graph into active context.
2. **Reason in steps** -- read context, call tools/LLMs, write intermediate results to the scratchpad.
3. **Commit conclusions** -- persist new beliefs or revisions back to the belief graph.

The frame is short-lived (default TTL: 5 minutes). The belief graph remains the
durable source of truth; the frame is just a cognitive workspace.

---

## Prerequisites

```bash
pip install mnemebrain httpx openai
```

You need a running MnemeBrain backend (default: `http://localhost:8000`).

---

## Complete Example: Architecture Decision Agent

This agent receives a question, gathers beliefs from MnemeBrain, reasons through
the problem across multiple steps using an LLM, and commits its conclusion back
as a new belief.

```python
"""
Multi-step reasoning agent using MnemeBrain Working Memory Frames.

Flow:
  1. Open a frame (auto-loads relevant beliefs via semantic search)
  2. Inspect loaded context for conflicts and gaps
  3. Run LLM reasoning steps, storing intermediates in the scratchpad
  4. Commit the final conclusion back to the belief graph
"""

from __future__ import annotations

import json
from openai import OpenAI
from mnemebrain import MnemeBrainClient, EvidenceInput


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

MNEMEBRAIN_URL = "http://localhost:8000"
AGENT_ID = "architecture-reasoning-agent"
LLM_MODEL = "gpt-4o"


# ---------------------------------------------------------------------------
# Helper: call the LLM with the current frame context
# ---------------------------------------------------------------------------

def call_llm(openai: OpenAI, system_prompt: str, user_prompt: str) -> str:
    """Send a prompt to the LLM and return the response text."""
    response = openai.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
    )
    return response.choices[0].message.content


def format_beliefs_for_prompt(beliefs) -> str:
    """Format belief snapshots into a readable block for prompt injection."""
    if not beliefs:
        return "(no beliefs loaded)"
    lines = []
    for b in beliefs:
        conflict_marker = " [CONFLICT]" if b.conflict else ""
        lines.append(
            f"- [{b.truth_state}, confidence={b.confidence:.2f}] "
            f"{b.claim}{conflict_marker}"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main reasoning flow
# ---------------------------------------------------------------------------

def run_reasoning(question: str) -> dict:
    """
    Execute a multi-step reasoning episode against MnemeBrain.

    Returns a dict with the frame_id, reasoning steps, and commit result.
    """
    llm = OpenAI()
    client = MnemeBrainClient(base_url=MNEMEBRAIN_URL)

    # ------------------------------------------------------------------
    # Step 1: Open a working memory frame
    # ------------------------------------------------------------------
    # This performs semantic search against the belief graph and loads
    # the top matching beliefs into an ephemeral workspace.

    frame = client.frame_open(
        query=question,
        preload_claims=[
            # Optionally force-load specific beliefs you know are relevant
            # "Auth module uses JWT with 15-min expiry",
        ],
        ttl_seconds=300,
        source_agent=AGENT_ID,
    )

    print(f"Frame opened: {frame.frame_id}")
    print(f"  Beliefs loaded: {frame.beliefs_loaded}")
    print(f"  Conflicts detected: {frame.conflicts}")

    # ------------------------------------------------------------------
    # Step 2: Get the full context and inspect it
    # ------------------------------------------------------------------
    context = client.frame_context(frame.frame_id)

    beliefs_text = format_beliefs_for_prompt(context.beliefs)
    conflicts_text = format_beliefs_for_prompt(context.conflicts)

    print(f"\nActive beliefs:\n{beliefs_text}")
    if context.conflicts:
        print(f"\nConflicts:\n{conflicts_text}")

    # ------------------------------------------------------------------
    # Step 3a: First reasoning step -- analyze existing beliefs
    # ------------------------------------------------------------------
    system_prompt = (
        "You are an architecture reasoning agent. You have access to "
        "a belief graph containing the team's accumulated knowledge. "
        "Analyze the beliefs provided and identify what is known, what "
        "conflicts exist, and what information is missing."
    )

    analysis_prompt = f"""Question: {question}

Known beliefs from the belief graph:
{beliefs_text}

Detected conflicts:
{conflicts_text}

Analyze these beliefs. For each one, note whether it supports or opposes
an answer to the question. Identify any gaps in knowledge that would need
to be filled before reaching a conclusion."""

    step1_result = call_llm(llm, system_prompt, analysis_prompt)

    # Store intermediate result in the frame's scratchpad
    client.frame_scratchpad(
        frame.frame_id,
        key="step1_belief_analysis",
        value=step1_result,
    )
    print(f"\n--- Step 1: Belief Analysis ---\n{step1_result}")

    # ------------------------------------------------------------------
    # Step 3b: Optionally load additional beliefs discovered mid-reasoning
    # ------------------------------------------------------------------
    # If step 1 identified a gap, we can pull in more beliefs.
    # For example, if the analysis mentions "payment module" but we
    # didn't load those beliefs initially:

    try:
        extra = client.frame_add(
            frame.frame_id,
            claim="payment module session handling",
        )
        print(f"\nAdded extra belief: {extra.claim} (confidence={extra.confidence})")
    except Exception:
        # Belief may not exist -- that's fine, continue without it
        print("\nNo additional belief found for 'payment module session handling'")

    # Refresh context after adding beliefs
    context = client.frame_context(frame.frame_id)

    # ------------------------------------------------------------------
    # Step 3c: Second reasoning step -- synthesize a conclusion
    # ------------------------------------------------------------------
    system_prompt_2 = (
        "You are an architecture reasoning agent completing a multi-step "
        "analysis. Based on the belief analysis from the previous step and "
        "all available context, produce a clear, justified conclusion."
    )

    synthesis_prompt = f"""Question: {question}

Previous analysis:
{context.scratchpad.get('step1_belief_analysis', '(none)')}

All active beliefs (updated):
{format_beliefs_for_prompt(context.beliefs)}

Now synthesize a conclusion. State:
1. Your recommendation (with reasoning)
2. Confidence level (0.0 to 1.0) and why
3. Any caveats or conditions"""

    step2_result = call_llm(llm, system_prompt_2, synthesis_prompt)

    client.frame_scratchpad(
        frame.frame_id,
        key="step2_synthesis",
        value=step2_result,
    )
    print(f"\n--- Step 2: Synthesis ---\n{step2_result}")

    # ------------------------------------------------------------------
    # Step 4: Commit the conclusion back to the belief graph
    # ------------------------------------------------------------------
    # The conclusion becomes a new belief with evidence tracing back to
    # the reasoning frame.

    commit_result = client.frame_commit(
        frame.frame_id,
        new_beliefs=[
            {
                "claim": f"Regarding '{question}': {step2_result[:200]}",
                "evidence": [
                    {
                        "source_ref": f"reasoning_frame:{frame.frame_id}",
                        "content": (
                            f"Multi-step analysis over {frame.beliefs_loaded} beliefs. "
                            f"Steps: belief analysis -> synthesis. "
                            f"Conflicts considered: {frame.conflicts}."
                        ),
                        "polarity": "supports",
                        "weight": 0.80,
                        "reliability": 0.75,
                    }
                ],
                "belief_type": "inference",
                "tags": ["agent-reasoning", "multi-step"],
            }
        ],
    )

    print(f"\nCommitted: {commit_result.beliefs_created} new belief(s)")
    print(f"Frame {commit_result.frame_id} is now closed.")

    return {
        "frame_id": frame.frame_id,
        "beliefs_loaded": frame.beliefs_loaded,
        "conflicts": frame.conflicts,
        "steps": {
            "step1_analysis": step1_result,
            "step2_synthesis": step2_result,
        },
        "commit": {
            "beliefs_created": commit_result.beliefs_created,
            "beliefs_revised": commit_result.beliefs_revised,
        },
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    result = run_reasoning(
        "Should we migrate our auth module from JWT to session-based tokens?"
    )
    print("\n=== Final Result ===")
    print(json.dumps(result, indent=2, default=str))
```

---

## How It Works, Step by Step

### 1. `frame_open()` -- Load Context Once

```python
frame = client.frame_open(
    query="Should we migrate auth from JWT to sessions?",
    ttl_seconds=300,
    source_agent="my-agent",
)
```

This does a semantic search against the belief graph and loads matching beliefs
into an ephemeral frame. The beliefs are **snapshotted** -- even if another
process updates them during your reasoning episode, your frame sees stable values.

The response tells you how many beliefs were loaded and how many are in a
conflicted (`BOTH`) truth state.

### 2. `frame_context()` -- Read What the Frame Knows

```python
context = client.frame_context(frame.frame_id)
# context.beliefs    -- list of BeliefSnapshot
# context.conflicts  -- subset with conflict=True
# context.scratchpad -- dict of intermediate results you have written
# context.step_count -- how many scratchpad writes so far
```

Use this to build LLM prompts. The beliefs and scratchpad contents give the LLM
all the context it needs without re-querying the graph.

### 3. `frame_scratchpad()` -- Store Intermediate Results

```python
client.frame_scratchpad(frame.frame_id, "analysis_step_1", llm_response)
```

The scratchpad is a key-value store on the frame. Use it to pass results between
reasoning steps. Each write increments `step_count`.

### 4. `frame_add()` -- Pull in More Beliefs Mid-Reasoning

```python
snapshot = client.frame_add(frame.frame_id, "payment module NullPointerException")
```

If step N reveals you need a belief that was not loaded initially, add it to the
frame on the fly.

### 5. `frame_commit()` -- Persist Conclusions

```python
result = client.frame_commit(
    frame.frame_id,
    new_beliefs=[{
        "claim": "Migrating auth to sessions is blocked by ADR-004",
        "evidence": [{
            "source_ref": f"reasoning_frame:{frame.frame_id}",
            "content": "Multi-step analysis considering JWT, legacy, and scaling",
            "polarity": "supports",
            "weight": 0.85,
            "reliability": 0.80,
        }],
        "belief_type": "inference",
        "tags": ["auth", "blocked"],
    }],
)
```

This writes new beliefs (or revisions to existing ones) back to the durable
belief graph, then marks the frame as `COMMITTED`. The frame is no longer active
after this call.

### 6. `frame_close()` -- Abandon Without Committing

```python
client.frame_close(frame.frame_id)
```

If reasoning fails or the agent decides to discard its work, close the frame
without committing. Nothing is written to the graph.

---

## Minimal Version (No LLM, Pure Logic)

If you want the reasoning flow without an LLM -- for example, a rule-based agent
that inspects beliefs programmatically:

```python
from mnemebrain import MnemeBrainClient, EvidenceInput

client = MnemeBrainClient(base_url="http://localhost:8000")

# Open frame
frame = client.frame_open(
    query="database connection pool sizing",
    source_agent="rule-engine",
)

# Get context
ctx = client.frame_context(frame.frame_id)

# Programmatic reasoning
high_confidence = [b for b in ctx.beliefs if b.confidence > 0.8]
conflicts = ctx.conflicts

if conflicts:
    # Flag for human review instead of committing
    client.frame_scratchpad(frame.frame_id, "needs_review", True)
    client.frame_scratchpad(
        frame.frame_id,
        "conflict_summary",
        [c.claim for c in conflicts],
    )
    client.frame_close(frame.frame_id)
    print("Conflicts detected -- frame closed without committing.")
else:
    # No conflicts, commit a summary belief
    summary = "; ".join(b.claim for b in high_confidence[:3])
    client.frame_commit(
        frame.frame_id,
        new_beliefs=[{
            "claim": f"Connection pool consensus: {summary}",
            "evidence": [{
                "source_ref": f"rule_engine:{frame.frame_id}",
                "content": f"Derived from {len(high_confidence)} high-confidence beliefs",
                "polarity": "supports",
                "weight": 0.9,
                "reliability": 0.85,
            }],
            "belief_type": "inference",
            "tags": ["connection-pool", "automated"],
        }],
    )
    print("Conclusion committed.")

client.close()
```

---

## Key Design Points

- **Frames are ephemeral.** They live in server memory with a TTL. If the server
  restarts, active frames are lost, but the belief graph (the source of truth) is
  intact.

- **Snapshots prevent drift.** Beliefs loaded into a frame are frozen at load
  time. This gives your multi-step reasoning a stable foundation -- no mid-episode
  surprises from concurrent writers.

- **Scratchpad is free-form.** Store anything JSON-serializable: strings, dicts,
  lists. It is not persisted to the graph; it exists only for the duration of the
  frame.

- **Commit is atomic.** All new beliefs and revisions in a single `frame_commit`
  call are applied together. If you need partial commits, make multiple calls
  (each creates its own beliefs independently).

- **Evidence provenance.** When committing, use `source_ref` to link back to the
  frame ID. This creates an audit trail: future `explain()` calls on the committed
  belief will show it was derived from a reasoning frame.
