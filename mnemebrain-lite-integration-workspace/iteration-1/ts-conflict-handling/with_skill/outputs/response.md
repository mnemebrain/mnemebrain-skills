# Resolving `both` Truth-State Conflicts in MnemeBrain (TypeScript)

A truth state of `"both"` means MnemeBrain has found sufficient evidence **supporting** and **attacking** the same belief. This is Belnap's four-valued logic at work -- it surfaces contradictions rather than hiding them. Below is a complete workflow for finding and resolving these conflicts programmatically.

---

## 1. Find conflicting beliefs

There are two ways to discover `"both"` beliefs: listing with a filter, or searching with a conflict policy.

### Option A -- List all conflicting beliefs directly

Use `listBeliefs` with the `truthState` filter set to `"both"`:

```typescript
import { MnemeBrainClient } from "mnemebrain";

const client = new MnemeBrainClient("http://localhost:8000");

// Fetch all beliefs currently in a conflicted state
const page = await client.listBeliefs({
  truthState: "both",
  limit: 50,
});

console.log(`Found ${page.total} conflicting beliefs`);
for (const belief of page.beliefs) {
  console.log(`  [${belief.id}] "${belief.claim}" (confidence=${belief.confidence})`);
}
```

### Option B -- Surface conflicts during search

When you search, set `conflict_policy` to `"surface"` (the default). This includes `"both"` beliefs in the results and flags them, so you can handle them inline:

```typescript
const searchResults = await client.search("dietary preferences", 10);

const conflicts = searchResults.results.filter(r => r.truthState === "both");
console.log(`${conflicts.length} conflicting beliefs found in search results`);
```

The three conflict policies control how search handles `"both"` beliefs:

| Policy         | Behavior                                          |
|----------------|---------------------------------------------------|
| `"surface"`    | Include `"both"` beliefs, flag them (default)     |
| `"conservative"` | Exclude `"both"` beliefs from results           |
| `"optimistic"` | Include `"both"` beliefs, treat them as `"true"` |

---

## 2. Inspect the evidence on each side

For every conflicting belief, call `explain()` to get the full evidence breakdown -- supporting evidence, attacking evidence, and any expired evidence:

```typescript
import { MnemeBrainClient, ExplanationResult, EvidenceDetail } from "mnemebrain";

const client = new MnemeBrainClient("http://localhost:8000");

async function inspectConflict(claim: string): Promise<ExplanationResult | null> {
  const explanation = await client.explain(claim);
  if (!explanation) {
    console.log(`No belief found matching: "${claim}"`);
    return null;
  }

  console.log(`\nBelief: "${explanation.claim}"`);
  console.log(`Truth state: ${explanation.truthState}, Confidence: ${explanation.confidence}`);

  console.log(`\nSupporting evidence (${explanation.supporting.length}):`);
  for (const ev of explanation.supporting) {
    console.log(`  [${ev.id}] "${ev.content}" (weight=${ev.weight}, reliability=${ev.reliability})`);
  }

  console.log(`\nAttacking evidence (${explanation.attacking.length}):`);
  for (const ev of explanation.attacking) {
    console.log(`  [${ev.id}] "${ev.content}" (weight=${ev.weight}, reliability=${ev.reliability})`);
  }

  if (explanation.expired.length > 0) {
    console.log(`\nExpired evidence (${explanation.expired.length}) -- no longer contributing`);
  }

  return explanation;
}
```

---

## 3. Resolve the conflict

You have two strategies: **retract** the weaker side, or **revise** with new decisive evidence.

### Strategy A -- Retract evidence to remove the losing side

If you can determine which evidence is wrong (e.g., outdated or from an unreliable source), retract it. This removes its influence and MnemeBrain recomputes the truth state:

```typescript
async function resolveByRetraction(
  client: MnemeBrainClient,
  explanation: ExplanationResult,
  side: "supporting" | "attacking",
) {
  // Retract all evidence on the chosen side
  const evidenceToRetract = explanation[side];
  for (const ev of evidenceToRetract) {
    console.log(`Retracting evidence ${ev.id}: "${ev.content}"`);
    await client.retract(ev.id);
  }
  console.log(`Retracted ${evidenceToRetract.length} pieces of ${side} evidence.`);
}
```

### Strategy B -- Revise with new, stronger evidence to tip the balance

If neither side is outright wrong but you have new information, add it via `revise()`. The new evidence will shift the truth state:

```typescript
import { EvidenceInput } from "mnemebrain";

async function resolveByRevision(
  client: MnemeBrainClient,
  beliefId: string,
  resolution: { content: string; sourceRef: string; polarity: "supports" | "attacks" },
) {
  const result = await client.revise(
    beliefId,
    new EvidenceInput({
      sourceRef: resolution.sourceRef,
      content: resolution.content,
      polarity: resolution.polarity,
      weight: 0.95,       // high weight to be decisive
      reliability: 0.95,  // high reliability to outweigh existing evidence
    }),
  );

  console.log(`Revised belief ${beliefId} -> truthState: ${result.truthState}, conflict: ${result.conflict}`);
  return result;
}
```

---

## 4. Putting it all together

Here is a complete conflict resolution pipeline that finds all `"both"` beliefs, inspects them, and resolves them with a callback:

```typescript
import {
  MnemeBrainClient,
  EvidenceInput,
  ExplanationResult,
  EvidenceDetail,
  BeliefResult,
} from "mnemebrain";

interface Resolution {
  beliefId: string;
  action: "retract" | "revise";
  // For "retract": which side to remove
  retractSide?: "supporting" | "attacking";
  // For "revise": new evidence to add
  newEvidence?: {
    content: string;
    sourceRef: string;
    polarity: "supports" | "attacks";
  };
}

// The decision function you provide -- could be rule-based, LLM-powered, or interactive
type ConflictDecider = (
  explanation: ExplanationResult,
  beliefId: string,
) => Promise<Resolution>;

async function resolveAllConflicts(
  baseUrl: string,
  decide: ConflictDecider,
): Promise<BeliefResult[]> {
  const client = new MnemeBrainClient(baseUrl);
  const resolved: BeliefResult[] = [];

  // Step 1: Find all conflicting beliefs
  const page = await client.listBeliefs({ truthState: "both", limit: 100 });
  console.log(`Found ${page.total} conflicting beliefs to resolve.\n`);

  for (const belief of page.beliefs) {
    // Step 2: Get full evidence breakdown
    const explanation = await client.explain(belief.claim);
    if (!explanation || explanation.truthState !== "both") continue;

    // Step 3: Decide how to resolve
    const resolution = await decide(explanation, belief.id);

    // Step 4: Execute the resolution
    if (resolution.action === "retract" && resolution.retractSide) {
      const evidenceToRetract = explanation[resolution.retractSide];
      for (const ev of evidenceToRetract) {
        await client.retract(ev.id);
      }
      // Re-check the belief after retraction
      const updated = await client.explain(belief.claim);
      if (updated) {
        console.log(`"${belief.claim}" resolved to ${updated.truthState}`);
      }
    } else if (resolution.action === "revise" && resolution.newEvidence) {
      const result = await client.revise(
        belief.id,
        new EvidenceInput({
          sourceRef: resolution.newEvidence.sourceRef,
          content: resolution.newEvidence.content,
          polarity: resolution.newEvidence.polarity,
          weight: 0.95,
          reliability: 0.95,
        }),
      );
      console.log(`"${belief.claim}" resolved to ${result.truthState}`);
      resolved.push(result);
    }
  }

  return resolved;
}
```

### Example: rule-based decider

```typescript
// Simple heuristic: if supporting evidence outweighs attacking, retract attackers
const heuristicDecider: ConflictDecider = async (explanation, beliefId) => {
  const supportWeight = explanation.supporting.reduce(
    (sum: number, ev: EvidenceDetail) => sum + ev.weight * ev.reliability, 0,
  );
  const attackWeight = explanation.attacking.reduce(
    (sum: number, ev: EvidenceDetail) => sum + ev.weight * ev.reliability, 0,
  );

  if (supportWeight >= attackWeight) {
    return { beliefId, action: "retract", retractSide: "attacking" };
  } else {
    return { beliefId, action: "retract", retractSide: "supporting" };
  }
};

// Run it
await resolveAllConflicts("http://localhost:8000", heuristicDecider);
```

### Example: LLM-powered decider

```typescript
// Use an LLM to evaluate the evidence and decide
const llmDecider: ConflictDecider = async (explanation, beliefId) => {
  const prompt = `
Belief: "${explanation.claim}"

Supporting evidence:
${explanation.supporting.map(e => `- "${e.content}" (weight=${e.weight}, reliability=${e.reliability})`).join("\n")}

Attacking evidence:
${explanation.attacking.map(e => `- "${e.content}" (weight=${e.weight}, reliability=${e.reliability})`).join("\n")}

Which side is correct? Respond with JSON: {"side": "supporting" | "attacking", "reason": "..."}
`;

  // Call your LLM of choice here, then parse the response
  const llmResult = await callLLM(prompt); // your LLM wrapper
  const parsed = JSON.parse(llmResult);
  const sideToRetract = parsed.side === "supporting" ? "attacking" : "supporting";

  return { beliefId, action: "retract", retractSide: sideToRetract };
};
```

---

## 5. Using WorkingMemoryFrame for contextual conflict resolution

If the conflict needs multi-step reasoning, use a WorkingMemoryFrame. When you open a frame, MnemeBrain automatically loads relevant beliefs and reports how many conflicts exist:

```typescript
const client = new MnemeBrainClient("http://localhost:8000");

// Open a frame -- conflicts are detected automatically on load
const frame = await client.frameOpen(
  "resolve dietary preference conflicts",
  ["user is vegetarian", "user eats meat"],
  600, // TTL in seconds
);

console.log(`Loaded ${frame.beliefsLoaded} beliefs, ${frame.conflicts} conflicts`);

// Get full context including the conflict list
const ctx = await client.frameContext(frame.frameId);
console.log("Conflicting beliefs:", ctx.conflicts);

// Use scratchpad to record reasoning steps
await client.frameScratchpad(frame.frameId, "analysis", {
  conflictCount: ctx.conflicts.length,
  strategy: "retract older evidence",
});

// After resolving, commit any new conclusions
await client.frameCommit(frame.frameId, [
  {
    claim: "user is vegetarian based on latest messages",
    evidence: [],
    belief_type: "preference",
  },
]);
```

---

## Key points

- **`"both"` is a feature, not a bug.** Belnap logic deliberately surfaces contradictions so you can handle them explicitly rather than silently picking a winner.
- **`explain()` is the diagnostic tool.** It gives you the full evidence chain split into supporting, attacking, and expired lists.
- **`retract()` removes evidence; `revise()` adds it.** Use retract to eliminate bad evidence, revise to add decisive new evidence. Both trigger a truth-state recomputation.
- **Evidence is append-only.** `retract()` marks evidence as invalidated but never deletes it -- the audit trail is preserved.
- **Conflict policies on search** let you control whether `"both"` beliefs appear in retrieval results at all (`conservative`), appear flagged (`surface`), or are treated optimistically as true (`optimistic`).
