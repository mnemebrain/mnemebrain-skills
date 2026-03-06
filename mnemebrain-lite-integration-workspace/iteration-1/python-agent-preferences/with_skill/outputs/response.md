# Storing and Retrieving User Preferences with MnemeBrain

MnemeBrain is a belief memory system designed for exactly this kind of use case. It stores beliefs backed by an evidence ledger, computes truth states using four-valued (Belnap) logic, and supports semantic search for retrieval. Here is how to wire it into a Python agent.

## Install the SDK

```bash
pip install mnemebrain
```

Requires Python 3.10+ and a running MnemeBrain backend (default: `http://localhost:8000`).

## Quick Start with the Brain API

The `Brain` class is the simplest way to get started. It wraps the full client in a high-level interface with just two main methods: `believe` (store) and `ask` (retrieve).

```python
from mnemebrain import Brain

brain = Brain(agent_id="preference-agent", base_url="http://localhost:8000")


def handle_message(user_id: str, message: str, extracted_preferences: list[str]):
    """
    Call this after your LLM extracts preference claims from a user message.
    Each preference is a plain-English claim like "user prefers dark mode".
    """
    for pref in extracted_preferences:
        brain.believe(
            claim=pref,
            evidence=[f"msg_{user_id}_{message[:20]}"],
            confidence=0.85,
        )


def answer_with_context(question: str) -> list[str]:
    """Retrieve beliefs relevant to the user's question."""
    result = brain.ask(question)
    return [
        f"{b.claim} (confidence={b.confidence:.2f})"
        for b in result.retrieved_beliefs
    ]
```

This is enough for a basic agent. The `believe` call stores each preference as a belief with supporting evidence, and `ask` performs a semantic search to find relevant beliefs later.

## Full Control with MnemeBrainClient

For production agents, use `MnemeBrainClient` directly. It gives you control over evidence weight, reliability, belief types, tags, and conflict handling.

### Storing preferences from conversation

```python
from mnemebrain import MnemeBrainClient, EvidenceInput


def store_preference(
    client: MnemeBrainClient,
    claim: str,
    raw_quote: str,
    source_msg_id: str,
    confidence: float = 0.85,
):
    """
    Store a user preference as a belief with full evidence metadata.

    Args:
        claim: The preference stated as a belief, e.g. "user prefers dark mode"
        raw_quote: The exact text the user said
        source_msg_id: An identifier for the source message
        confidence: How confident we are in this interpretation (0-1)
    """
    result = client.believe(
        claim=claim,
        evidence=[
            EvidenceInput(
                source_ref=source_msg_id,
                content=raw_quote,
                polarity="supports",
                weight=confidence,
                reliability=0.9,
            )
        ],
        belief_type="preference",  # 90-day half-life, appropriate for preferences
        tags=["user-preference"],
    )
    return result
    # result.id         — unique belief ID
    # result.truth_state — "true", "false", "both", or "neither"
    # result.confidence  — computed confidence score
    # result.conflict    — True if contradictory evidence exists
```

### Retrieving preferences

```python
def get_relevant_preferences(client: MnemeBrainClient, query: str, limit: int = 5):
    """
    Semantic search for preferences related to a query.

    The alpha parameter controls ranking:
      alpha=1.0 — pure semantic similarity
      alpha=0.0 — pure confidence
      alpha=0.7 — default blend (recommended)
    """
    results = client.search(query=query, limit=limit)
    return [
        {
            "claim": hit.claim,
            "similarity": hit.similarity,
        }
        for hit in results.results
    ]
```

### Handling preference changes

Users change their minds. MnemeBrain handles this through evidence, not deletion. When a user contradicts an earlier preference, add attacking evidence via `revise`:

```python
def update_preference(
    client: MnemeBrainClient,
    belief_id: str,
    new_quote: str,
    source_msg_id: str,
):
    """
    When a user changes a preference, revise the belief with
    new evidence rather than deleting and re-creating it.
    """
    client.revise(
        belief_id=belief_id,
        evidence=EvidenceInput(
            source_ref=source_msg_id,
            content=new_quote,
            polarity="attacks",
            weight=0.9,
            reliability=0.95,
        ),
    )
```

After revision, the belief's `truth_state` will update automatically. If both supporting and attacking evidence are strong, it becomes `"both"` (conflict), signaling that the agent should ask the user for clarification.

### Inspecting conflicting preferences

```python
def check_for_conflicts(client: MnemeBrainClient, claim: str):
    """
    Explain a belief to see all supporting and attacking evidence.
    Useful when truth_state is 'both' (conflict).
    """
    explanation = client.explain(claim)
    if explanation is None:
        return None

    return {
        "supporting": [
            {"source": e.source_ref, "content": e.content}
            for e in explanation.supporting
        ],
        "attacking": [
            {"source": e.source_ref, "content": e.content}
            for e in explanation.attacking
        ],
    }
```

## Putting It All Together

Here is a complete agent loop that extracts preferences from conversation, stores them, and uses them to personalize responses.

```python
from mnemebrain import MnemeBrainClient, EvidenceInput


def run_agent():
    with MnemeBrainClient(base_url="http://localhost:8000") as client:
        while True:
            user_input = input("You: ")
            if user_input.lower() in ("quit", "exit"):
                break

            # Step 1: Retrieve relevant beliefs to include in LLM context
            relevant = client.search(query=user_input, limit=5)
            belief_context = "\n".join(
                f"- {hit.claim} (confidence={hit.similarity:.2f})"
                for hit in relevant.results
            )

            # Step 2: Call your LLM with the belief context
            # (Replace this with your actual LLM call)
            llm_response, extracted_prefs = call_your_llm(
                user_input=user_input,
                belief_context=belief_context,
            )

            # Step 3: Store any new preferences the LLM extracted
            for pref in extracted_prefs:
                client.believe(
                    claim=pref["claim"],
                    evidence=[
                        EvidenceInput(
                            source_ref=f"conversation_{pref['turn_id']}",
                            content=pref["quote"],
                            polarity="supports",
                            weight=0.85,
                            reliability=0.9,
                        )
                    ],
                    belief_type="preference",
                    tags=["user-preference"],
                )

            print(f"Agent: {llm_response}")


def call_your_llm(user_input: str, belief_context: str):
    """
    Placeholder for your LLM call. Your prompt should include:

    1. The belief_context string so the model knows stored preferences
    2. Instructions to extract any new preferences from the user message

    Return the response text and a list of extracted preferences, e.g.:
    [{"claim": "user prefers dark mode", "quote": "I like dark mode", "turn_id": "42"}]
    """
    # Replace with your actual LLM integration
    return "OK!", []
```

## Key Concepts to Keep in Mind

**Belief types and decay.** Use `belief_type="preference"` for user preferences. These have a 90-day half-life, meaning confidence decays slowly over time. Other types are available for different use cases:

| Type         | Half-life | Use for                    |
|--------------|-----------|----------------------------|
| `fact`       | 365 days  | Stable knowledge           |
| `preference` | 90 days   | User preferences           |
| `inference`  | 30 days   | Derived conclusions        |
| `prediction` | 3 days    | Time-sensitive predictions |

**Truth states are not booleans.** MnemeBrain uses Belnap's four-valued logic: `true`, `false`, `both` (conflicting evidence), and `neither` (insufficient evidence). When you see `truth_state="both"`, the user has expressed contradictory preferences and you should ask for clarification.

**Evidence is append-only.** Evidence is never deleted, only invalidated via `client.retract()`. This gives you a full audit trail of how preferences evolved over time.

**Semantic search, not exact match.** When you call `client.search("food preferences")`, it finds beliefs like "user is vegetarian" and "user dislikes spicy food" through embedding similarity, not keyword matching.
