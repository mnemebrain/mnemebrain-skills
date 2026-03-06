# Multi-Step Reasoning with MnemeBrain's WorkingMemoryFrame (Python)

MnemeBrain's `WorkingMemoryFrame` is purpose-built for exactly this pattern: open a reasoning context, gather beliefs, think step by step using a scratchpad, and commit your conclusions back into the belief graph. Here is how to wire it up in Python.

## Overview of the Flow

1. **Open a frame** -- seed it with a question and any claims you already know are relevant.
2. **Gather context** -- search the belief graph for additional evidence and add it to the frame.
3. **Reason step by step** -- use the frame's scratchpad to record intermediate reasoning steps.
4. **Commit conclusions** -- persist your final inferences as new beliefs in the graph.

## Full Working Example

```python
"""
multi_step_reasoning.py

Demonstrates an agent that uses MnemeBrain's WorkingMemoryFrame
to gather context, reason step by step, and commit conclusions.
"""

from mnemebrain import MnemeBrainClient, EvidenceInput


def run_reasoning_agent(question: str, base_url: str = "http://localhost:8000"):
    """
    Execute a multi-step reasoning flow against MnemeBrain.

    Args:
        question: The question the agent needs to reason about.
        base_url: URL of the running MnemeBrain backend.
    """

    with MnemeBrainClient(base_url=base_url) as client:

        # ---------------------------------------------------------------
        # Step 1: Open a WorkingMemoryFrame
        # ---------------------------------------------------------------
        # The frame is a short-lived reasoning context. You seed it with
        # the question and any claims you already know are relevant.
        # preload_claims are looked up by semantic similarity and pulled
        # into the frame automatically. ttl_seconds controls how long the
        # frame stays alive if the agent stalls.

        frame = client.frame_open(
            query=question,
            preload_claims=[
                "the auth service uses JWT tokens",
                "session tokens are stored in Redis",
            ],
            ttl_seconds=300,  # 5-minute timeout
        )

        print(f"Opened frame {frame.frame_id}")
        print(f"Pre-loaded {len(frame.beliefs)} beliefs into the frame")

        # ---------------------------------------------------------------
        # Step 2: Gather additional context from the belief graph
        # ---------------------------------------------------------------
        # Search for beliefs related to the question that were not
        # pre-loaded. Use alpha to control the ranking blend between
        # semantic similarity (1.0) and confidence (0.0).

        search_results = client.search(
            query="token expiration and refresh strategy",
            limit=5,
        )

        for hit in search_results.results:
            # Add each relevant belief into the working frame
            client.frame_add(frame.frame_id, hit.claim)
            print(f"  Added to frame: {hit.claim} "
                  f"(confidence={hit.confidence:.2f}, "
                  f"truth={hit.truth_state})")

        # ---------------------------------------------------------------
        # Step 3: Reason step by step using the scratchpad
        # ---------------------------------------------------------------
        # The scratchpad stores keyed notes attached to the frame.
        # Use it to record intermediate reasoning so the chain of
        # thought is preserved and inspectable.

        # Get the full context to see everything in the frame
        ctx = client.frame_context(frame.frame_id)
        print(f"\nFrame now holds {len(ctx.beliefs)} beliefs, "
              f"{ctx.step_count} scratchpad steps")

        # Record reasoning steps
        client.frame_scratchpad(
            frame.frame_id,
            "step_1_observations",
            "JWT tokens are used for auth. Redis stores sessions. "
            "Need to determine if the refresh strategy is sound.",
        )

        client.frame_scratchpad(
            frame.frame_id,
            "step_2_analysis",
            "JWT has a 1-hour expiry. Redis sessions have a 24-hour TTL. "
            "There is a gap: if the JWT expires and the Redis session is "
            "still alive, the client gets a 401 but thinks it has a session.",
        )

        client.frame_scratchpad(
            frame.frame_id,
            "step_3_conclusion",
            "The refresh endpoint should issue a new JWT if the Redis "
            "session is still valid. This closes the gap without forcing "
            "a full re-login.",
        )

        # ---------------------------------------------------------------
        # Step 4: Commit conclusions back to the belief graph
        # ---------------------------------------------------------------
        # frame_commit persists new beliefs derived from this reasoning
        # session. Use belief_type="inference" for derived conclusions
        # so they get the appropriate 30-day decay half-life.

        client.frame_commit(
            frame.frame_id,
            new_beliefs=[
                {
                    "claim": "JWT refresh should be tied to Redis session validity",
                    "evidence": [
                        {
                            "source_ref": f"reasoning_frame:{frame.frame_id}",
                            "content": (
                                "Analysis shows a gap between JWT expiry (1h) "
                                "and Redis session TTL (24h). Tying refresh to "
                                "session validity closes this gap."
                            ),
                            "polarity": "supports",
                            "weight": 0.85,
                            "reliability": 0.8,
                        }
                    ],
                    "belief_type": "inference",
                },
                {
                    "claim": "Current auth flow has a token-session desync risk",
                    "evidence": [
                        {
                            "source_ref": f"reasoning_frame:{frame.frame_id}",
                            "content": (
                                "JWT expires after 1 hour but Redis session "
                                "lives for 24 hours, creating a window where "
                                "the client receives 401 despite having a "
                                "valid session."
                            ),
                            "polarity": "supports",
                            "weight": 0.9,
                            "reliability": 0.85,
                        }
                    ],
                    "belief_type": "inference",
                },
            ],
        )

        print("\nCommitted 2 new beliefs from reasoning session.")

        # ---------------------------------------------------------------
        # Verify: retrieve the newly committed beliefs
        # ---------------------------------------------------------------
        verification = client.search(query="JWT refresh Redis session", limit=3)
        print("\nVerification search results:")
        for hit in verification.results:
            print(f"  [{hit.truth_state}] {hit.claim} "
                  f"(confidence={hit.confidence:.2f})")


if __name__ == "__main__":
    run_reasoning_agent("Should we change the auth token refresh strategy?")
```

## Key API Methods Used

| Method | Purpose |
|---|---|
| `client.frame_open(query, preload_claims, ttl_seconds)` | Create a reasoning frame. Pre-loads beliefs matching the query and explicit claims. |
| `client.search(query, limit)` | Find additional relevant beliefs in the graph to pull into the frame. |
| `client.frame_add(frame_id, claim)` | Add a belief (by claim text) into the working frame mid-reasoning. |
| `client.frame_context(frame_id)` | Retrieve the full frame state: all beliefs, scratchpad steps, metadata. |
| `client.frame_scratchpad(frame_id, key, value)` | Record a named intermediate reasoning step. |
| `client.frame_commit(frame_id, new_beliefs)` | Persist conclusions as new beliefs in the graph and close the frame. |
| `client.frame_close(frame_id)` | Abandon the frame without committing (use when reasoning is inconclusive). |

## Design Considerations

**Belief type matters.** Use `"inference"` for conclusions derived from reasoning. Inferences have a 30-day decay half-life, which means they naturally lose confidence over time and will be re-evaluated in future reasoning sessions. If you are recording a hard fact discovered during reasoning, use `"fact"` (365-day half-life) instead.

**Evidence traceability.** The `source_ref` field in each evidence entry links the conclusion back to the reasoning frame that produced it. This makes it possible to audit why a belief exists and which reasoning session created it.

**Frame TTL.** Set `ttl_seconds` to a reasonable bound for your agent's reasoning time. If the agent crashes or stalls, the frame will expire and its resources will be reclaimed. For interactive agents, 300-600 seconds is typical. For batch pipelines, you may want longer.

**Scratchpad vs. beliefs.** The scratchpad is ephemeral -- it lives only as long as the frame. Use it for intermediate thoughts that do not need to persist. Only promote conclusions to beliefs via `frame_commit()`.

**Conflict awareness.** After committing, if a new belief conflicts with an existing one, MnemeBrain will set its truth state to `"both"`. You can detect this by checking `truth_state` on search results and use `client.explain()` to surface the conflicting evidence for resolution.

## Integrating with an LLM Agent Loop

In practice, the reasoning steps would be driven by your LLM rather than hardcoded. Here is a sketch of how to wire the frame into an agent loop:

```python
from mnemebrain import MnemeBrainClient


def agent_reasoning_loop(question: str, llm_call, base_url: str = "http://localhost:8000"):
    """
    Agent loop that uses MnemeBrain frames for grounded reasoning.

    Args:
        question: The question to reason about.
        llm_call: A callable that takes a prompt string and returns a response string.
        base_url: MnemeBrain backend URL.
    """

    with MnemeBrainClient(base_url=base_url) as client:
        # Open frame and gather context
        frame = client.frame_open(query=question, preload_claims=[], ttl_seconds=600)
        ctx = client.frame_context(frame.frame_id)

        # Build the initial prompt with belief context
        belief_text = "\n".join(
            f"- [{b.truth_state}] {b.claim} (confidence={b.confidence:.2f})"
            for b in ctx.beliefs
        )

        step = 0
        done = False

        while not done and step < 10:
            step += 1

            prompt = (
                f"Question: {question}\n\n"
                f"Known beliefs:\n{belief_text}\n\n"
                f"Step {step}: Think about this step by step. "
                f"If you have reached a conclusion, start your response with CONCLUSION: "
                f"Otherwise, state your next observation or reasoning step."
            )

            response = llm_call(prompt)

            if response.startswith("CONCLUSION:"):
                conclusion = response[len("CONCLUSION:"):].strip()

                # Commit the conclusion as a new belief
                client.frame_commit(
                    frame.frame_id,
                    new_beliefs=[{
                        "claim": conclusion,
                        "evidence": [{
                            "source_ref": f"agent_reasoning:{frame.frame_id}",
                            "content": f"Derived in {step} steps from question: {question}",
                            "polarity": "supports",
                            "weight": 0.8,
                            "reliability": 0.75,
                        }],
                        "belief_type": "inference",
                    }],
                )
                done = True
            else:
                # Record intermediate step and continue
                client.frame_scratchpad(frame.frame_id, f"step_{step}", response)

        if not done:
            # Ran out of steps without a conclusion -- abandon the frame
            client.frame_close(frame.frame_id)
```

This pattern keeps your agent's reasoning grounded in the belief graph, records the chain of thought for auditability, and ensures conclusions are persisted with proper evidence linkage.
