# Remembering User Preferences with MnemeBrain

MnemeBrain gives your agent a structured belief memory -- instead of stuffing raw conversation text into a vector store, you store **beliefs** backed by evidence, each with a confidence score and a type. When a user says "I prefer dark mode," that becomes a `preference` belief your agent can retrieve later by semantic search.

Below is a complete working example.

## Prerequisites

1. Install the MnemeBrain Python SDK:

```bash
pip install mnemebrain
```

2. Start the MnemeBrain backend server (default: `http://localhost:8000`). See the MnemeBrain backend README for setup instructions.

## Core Concepts

- **`Brain`** -- the high-level SDK class. You give it an `agent_id` and it handles HTTP calls to the MnemeBrain API.
- **`believe()`** -- stores a belief (claim + evidence + confidence). The `belief_type` parameter distinguishes facts, preferences, inferences, and predictions.
- **`ask()`** -- retrieves beliefs by semantic similarity to a question. Returns ranked results with confidence and similarity scores.
- **`explain()`** (on the low-level `MnemeBrainClient`) -- shows full evidence chains for a belief, useful for debugging why a preference is held.

## Example: A Preference-Aware Chat Agent

```python
"""
preference_agent.py

A conversational agent that detects user preferences, stores them
in MnemeBrain, and retrieves them to personalize responses.
"""

from mnemebrain import Brain


# --- Preference detection (simplified) ---

PREFERENCE_KEYWORDS = [
    "i like", "i prefer", "i love", "i hate", "i don't like",
    "i always", "i never", "my favorite", "i want", "i enjoy",
]


def detect_preference(user_message: str) -> str | None:
    """Return a normalized preference claim if the message contains one."""
    lower = user_message.lower()
    for keyword in PREFERENCE_KEYWORDS:
        if keyword in lower:
            # Use the original message as the claim -- MnemeBrain
            # will handle semantic matching on retrieval.
            return user_message.strip()
    return None


# --- Agent class ---

class PreferenceAgent:
    """A simple agent that remembers user preferences via MnemeBrain."""

    def __init__(
        self,
        user_id: str,
        mnemebrain_url: str = "http://localhost:8000",
    ):
        self.user_id = user_id
        # Each user gets their own agent_id so beliefs are scoped
        self.brain = Brain(
            agent_id=f"user-{user_id}",
            base_url=mnemebrain_url,
        )

    def store_preference(self, user_message: str) -> bool:
        """Detect and store a preference from a user message.

        Returns True if a preference was stored.
        """
        claim = detect_preference(user_message)
        if claim is None:
            return False

        result = self.brain.believe(
            claim=claim,
            evidence=[f"conversation-{self.user_id}"],
            confidence=0.85,
            belief_type="preference",
        )
        print(
            f"  [memory] Stored preference: {claim!r} "
            f"(id={result.id}, confidence={result.confidence})"
        )
        return True

    def recall_preferences(self, question: str, limit: int = 5) -> list[str]:
        """Retrieve preferences relevant to a question."""
        result = self.brain.ask(question=question, limit=limit)
        preferences = []
        for belief in result.retrieved_beliefs:
            # Only surface results above a reasonable similarity threshold
            if belief.similarity >= 0.3:
                preferences.append(belief.claim)
                print(
                    f"  [memory] Recalled: {belief.claim!r} "
                    f"(confidence={belief.confidence:.2f}, "
                    f"similarity={belief.similarity:.2f})"
                )
        return preferences

    def handle_message(self, user_message: str) -> str:
        """Process a user message: store any preferences, then respond."""
        # Step 1: Check if the message contains a preference and store it
        self.store_preference(user_message)

        # Step 2: Retrieve any relevant stored preferences
        preferences = self.recall_preferences(user_message)

        # Step 3: Build a response (in a real agent, you would pass
        # these preferences as context to your LLM)
        if preferences:
            context = "\n".join(f"  - {p}" for p in preferences)
            return (
                f"I remember these relevant preferences:\n{context}\n\n"
                f"(I'll use these to personalize my response.)"
            )
        return "Got it! I don't have any stored preferences related to that yet."

    def close(self):
        self.brain.close()


# --- Demo usage ---

def main():
    agent = PreferenceAgent(user_id="alice")

    try:
        # Conversation turn 1: user states preferences
        print("User: I prefer dark mode for all my applications")
        response = agent.handle_message(
            "I prefer dark mode for all my applications"
        )
        print(f"Agent: {response}\n")

        # Conversation turn 2: another preference
        print("User: I like Python more than JavaScript")
        response = agent.handle_message("I like Python more than JavaScript")
        print(f"Agent: {response}\n")

        # Conversation turn 3: user states a food preference
        print("User: My favorite cuisine is Japanese")
        response = agent.handle_message("My favorite cuisine is Japanese")
        print(f"Agent: {response}\n")

        # Conversation turn 4: ask something that should recall preferences
        print("User: Can you recommend a code editor setup for me?")
        response = agent.handle_message(
            "Can you recommend a code editor setup for me?"
        )
        print(f"Agent: {response}\n")

        # Conversation turn 5: ask about food
        print("User: Where should I eat tonight?")
        response = agent.handle_message("Where should I eat tonight?")
        print(f"Agent: {response}\n")
    finally:
        agent.close()


if __name__ == "__main__":
    main()
```

## Expected Output

When you run this against a live MnemeBrain backend, the output looks like:

```
User: I prefer dark mode for all my applications
  [memory] Stored preference: 'I prefer dark mode for all my applications' (id=abc123, confidence=0.85)
Agent: Got it! I don't have any stored preferences related to that yet.

User: I like Python more than JavaScript
  [memory] Stored preference: 'I like Python more than JavaScript' (id=def456, confidence=0.85)
  [memory] Recalled: 'I like Python more than JavaScript' (confidence=0.85, similarity=0.99)
Agent: I remember these relevant preferences:
  - I like Python more than JavaScript

(I'll use these to personalize my response.)

User: Can you recommend a code editor setup for me?
  [memory] Recalled: 'I prefer dark mode for all my applications' (confidence=0.85, similarity=0.62)
  [memory] Recalled: 'I like Python more than JavaScript' (confidence=0.85, similarity=0.48)
Agent: I remember these relevant preferences:
  - I prefer dark mode for all my applications
  - I like Python more than JavaScript

(I'll use these to personalize my response.)
```

The agent retrieves "dark mode" and "Python" preferences when asked about code editor setup because MnemeBrain performs semantic search -- it understands the conceptual relevance, not just keyword overlap.

## Updating Preferences (Belief Revision)

When a user changes their mind, MnemeBrain handles this through belief revision. You can either store a conflicting belief (which MnemeBrain will flag) or explicitly revise an existing one:

```python
from mnemebrain import MnemeBrainClient, EvidenceInput


def update_preference(client: MnemeBrainClient, old_belief_id: str, new_claim: str):
    """Revise an existing preference with new evidence."""
    new_evidence = EvidenceInput(
        source_ref="conversation-update",
        content=new_claim,
        polarity="supports",
        weight=0.9,
        reliability=0.9,
    )
    result = client.revise(belief_id=old_belief_id, evidence=new_evidence)
    print(f"Revised belief {result.id}: truth_state={result.truth_state}, "
          f"confidence={result.confidence}, conflict={result.conflict}")
```

If the user says "Actually, I prefer light mode now," you can:

1. **Store the new preference directly** -- MnemeBrain will detect the conflict between "I prefer dark mode" and "I prefer light mode" and surface both with a `conflict=True` flag so your agent can reason about which is more recent.
2. **Retract the old evidence** and store new evidence using `client.retract()` followed by a new `believe()` call.

## Listing All Stored Preferences

Use `list_beliefs` with a `belief_type` filter to see everything your agent remembers:

```python
from mnemebrain import MnemeBrainClient


def show_all_preferences(client: MnemeBrainClient):
    """List all stored preference beliefs."""
    response = client.list_beliefs(belief_type="preference", limit=100)
    print(f"Total preferences stored: {response.total}\n")
    for b in response.beliefs:
        print(f"  [{b.truth_state}] {b.claim}")
        print(f"    confidence={b.confidence}, evidence_count={b.evidence_count}")
        print(f"    created={b.created_at}, last_revised={b.last_revised}\n")
```

## Using Working Memory Frames for Multi-Step Reasoning

For more complex scenarios where your agent needs to reason over several preferences at once (e.g., planning a trip based on food, budget, and activity preferences), use working memory frames:

```python
from mnemebrain import Brain, MnemeBrainClient


def plan_with_preferences(client: MnemeBrainClient):
    """Open a working memory frame to reason over multiple preferences."""
    # Open a frame -- this loads relevant beliefs from the graph
    frame = client.frame_open(
        query="Plan a weekend trip for the user",
        preload_claims=[
            "I prefer Japanese cuisine",
            "I like outdoor activities",
            "I prefer budget-friendly options",
        ],
        ttl_seconds=120,
        source_agent="trip-planner",
    )
    print(f"Frame {frame.frame_id}: loaded {frame.beliefs_loaded} beliefs, "
          f"{frame.conflicts} conflicts")

    # Use the scratchpad for intermediate reasoning
    client.frame_scratchpad(frame.frame_id, "step", "gathering preferences")

    # Get full context for LLM prompting
    context = client.frame_context(frame.frame_id)
    preference_summary = "\n".join(
        f"- {b.claim} (confidence: {b.confidence})"
        for b in context.beliefs
    )
    print(f"Preferences in frame:\n{preference_summary}")

    # After your LLM reasons over this, commit any new beliefs
    client.frame_commit(
        frame.frame_id,
        new_beliefs=[{
            "claim": "User would enjoy a weekend in Kyoto",
            "belief_type": "inference",
            "evidence": [{
                "source_ref": "trip-planner-reasoning",
                "content": "Based on preference for Japanese cuisine and outdoor activities",
                "polarity": "supports",
                "weight": 0.7,
                "reliability": 0.8,
            }],
        }],
    )
```

## Key Takeaways

1. **Use `belief_type="preference"`** to distinguish user preferences from facts and inferences. This lets you filter and query preferences separately.
2. **Semantic retrieval via `ask()`** means you do not need exact keyword matches. The agent can recall "I prefer dark mode" when discussing editor themes.
3. **Confidence scores** let your agent weigh how strongly a user expressed a preference. Casual mentions might get 0.6; explicit statements get 0.9.
4. **Conflict detection** is built in. When preferences contradict each other, MnemeBrain flags it so your agent can ask the user to clarify.
5. **Working memory frames** enable multi-step reasoning over groups of preferences without polluting the main belief graph until you are ready to commit.
