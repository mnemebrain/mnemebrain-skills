# Finding and Resolving `truth_state: "both"` Conflicts in MnemeBrain (TypeScript)

## What Does `truth_state: "both"` Mean?

In MnemeBrain's four-valued truth model, a belief enters the `"both"` state when it has **both supporting and attacking evidence** that are strong enough to be significant. This means the system has received contradictory information about the same claim and cannot conclusively resolve it to `"true"` or `"false"`. Think of it as the system saying: "I have credible reasons to believe this AND credible reasons to disbelieve this."

## Step 1: Find All Conflicted Beliefs

Use `listBeliefs()` with the `truthState` filter to retrieve all beliefs in the `"both"` state:

```typescript
import {
  MnemeBrainClient,
  EvidenceInput,
  TruthState,
  Polarity,
  type BeliefListItem,
  type ExplanationResult,
  type BeliefResult,
} from "mnemebrain";

const client = new MnemeBrainClient("http://localhost:8000");

async function findConflictedBeliefs(): Promise<BeliefListItem[]> {
  const allConflicts: BeliefListItem[] = [];
  let offset = 0;
  const limit = 50;

  // Paginate through all beliefs with truth_state "both"
  while (true) {
    const response = await client.listBeliefs({
      truthState: "both",
      limit,
      offset,
    });

    allConflicts.push(...response.beliefs);

    if (allConflicts.length >= response.total) break;
    offset += limit;
  }

  console.log(`Found ${allConflicts.length} conflicted beliefs`);
  return allConflicts;
}
```

## Step 2: Inspect the Evidence on Each Side

For each conflicted belief, use `explain()` to see the supporting and attacking evidence that created the conflict:

```typescript
async function diagnoseConflict(claim: string): Promise<ExplanationResult | null> {
  const explanation = await client.explain(claim);
  if (!explanation) {
    console.log(`No belief found for claim: "${claim}"`);
    return null;
  }

  console.log(`\nClaim: "${explanation.claim}"`);
  console.log(`Truth State: ${explanation.truthState}`);
  console.log(`Confidence: ${explanation.confidence}`);

  console.log(`\nSupporting evidence (${explanation.supporting.length}):`);
  for (const ev of explanation.supporting) {
    console.log(`  - [${ev.sourceRef}] "${ev.content}" (weight=${ev.weight}, reliability=${ev.reliability})`);
  }

  console.log(`\nAttacking evidence (${explanation.attacking.length}):`);
  for (const ev of explanation.attacking) {
    console.log(`  - [${ev.sourceRef}] "${ev.content}" (weight=${ev.weight}, reliability=${ev.reliability})`);
  }

  if (explanation.expired.length > 0) {
    console.log(`\nExpired evidence (${explanation.expired.length}):`);
    for (const ev of explanation.expired) {
      console.log(`  - [${ev.sourceRef}] "${ev.content}"`);
    }
  }

  return explanation;
}
```

## Step 3: Resolve Conflicts Programmatically

There are three primary strategies to resolve a `"both"` conflict:

### Strategy A: Retract the Weaker Side

Remove the less credible evidence using `retract()`. This is the most common approach when one side of the conflict is clearly less trustworthy:

```typescript
async function resolveByRetraction(claim: string): Promise<BeliefResult[] | null> {
  const explanation = await client.explain(claim);
  if (!explanation || explanation.truthState !== "both") return null;

  // Calculate aggregate strength for each side
  const supportStrength = explanation.supporting.reduce(
    (sum, ev) => sum + ev.weight * ev.reliability, 0
  );
  const attackStrength = explanation.attacking.reduce(
    (sum, ev) => sum + ev.weight * ev.reliability, 0
  );

  // Retract the weaker side
  const toRetract = supportStrength >= attackStrength
    ? explanation.attacking
    : explanation.supporting;

  console.log(`Retracting ${toRetract.length} evidence items from the weaker side`);

  let results: BeliefResult[] = [];
  for (const ev of toRetract) {
    const retractResults = await client.retract(ev.id);
    results = retractResults;
  }

  // The last retract result reflects the final state of the belief
  if (results.length > 0) {
    console.log(`Belief "${claim}" resolved to truth_state: ${results[0].truthState}`);
  }
  return results;
}
```

### Strategy B: Add Stronger Evidence to Tip the Balance

Use `revise()` to add new, higher-weight evidence that decisively tips the belief to one side:

```typescript
async function resolveByRevision(
  beliefId: string,
  claim: string,
  shouldBeTrue: boolean,
): Promise<BeliefResult> {
  const newEvidence = new EvidenceInput({
    sourceRef: "conflict-resolution-agent",
    content: shouldBeTrue
      ? `Verified: "${claim}" is accurate based on authoritative source`
      : `Refuted: "${claim}" is inaccurate based on authoritative source`,
    polarity: shouldBeTrue ? Polarity.SUPPORTS : Polarity.ATTACKS,
    weight: 0.95,       // High weight to decisively tip the balance
    reliability: 0.95,  // High reliability for authoritative resolution
  });

  const result = await client.revise(beliefId, newEvidence);
  console.log(`Belief "${claim}" revised to truth_state: ${result.truthState}, conflict: ${result.conflict}`);
  return result;
}
```

### Strategy C: Use Working Memory Frames for Batch Resolution

When you have many conflicts to resolve at once, working memory frames let you load them all into context, reason about them, and commit resolutions in a batch:

```typescript
async function resolveConflictsWithFrame(query: string): Promise<void> {
  // Open a frame -- MnemeBrain automatically detects conflicts in the loaded beliefs
  const frame = await client.frameOpen(query);
  console.log(`Frame ${frame.frameId}: loaded ${frame.beliefsLoaded} beliefs, ${frame.conflicts} conflicts`);

  // Get the full context including the explicit conflicts list
  const context = await client.frameContext(frame.frameId);

  console.log(`\nConflicted beliefs in frame:`);
  for (const conflict of context.conflicts) {
    console.log(`  - [${conflict.beliefId}] "${conflict.claim}" (confidence=${conflict.confidence})`);
  }

  // Prepare resolutions: new beliefs to create, and revisions to existing ones
  const newBeliefs: Record<string, unknown>[] = [];
  const revisions: Record<string, unknown>[] = [];

  for (const conflict of context.conflicts) {
    // Your resolution logic here -- for example, investigate each conflict
    // and decide which side should win
    const explanation = await client.explain(conflict.claim);
    if (!explanation) continue;

    const supportStrength = explanation.supporting.reduce(
      (sum, ev) => sum + ev.weight * ev.reliability, 0
    );
    const attackStrength = explanation.attacking.reduce(
      (sum, ev) => sum + ev.weight * ev.reliability, 0
    );

    // Add decisive evidence via revision
    const shouldSupport = supportStrength >= attackStrength;
    revisions.push({
      belief_id: conflict.beliefId,
      evidence: {
        source_ref: "conflict-resolution-frame",
        content: `Resolved conflict for "${conflict.claim}" -- ${shouldSupport ? "supporting" : "attacking"} side stronger`,
        polarity: shouldSupport ? "supports" : "attacks",
        weight: 0.9,
        reliability: 0.9,
      },
    });

    // Optionally store a note in the frame scratchpad for audit
    await client.frameScratchpad(frame.frameId, `resolved:${conflict.beliefId}`, {
      resolution: shouldSupport ? "confirmed" : "refuted",
      supportStrength,
      attackStrength,
    });
  }

  // Commit all resolutions atomically
  const commitResult = await client.frameCommit(frame.frameId, newBeliefs, revisions);
  console.log(`\nCommitted: ${commitResult.beliefsCreated} created, ${commitResult.beliefsRevised} revised`);

  // Close the frame to release resources
  await client.frameClose(frame.frameId);
}
```

## Step 4: Filter Conflicts Out of Search Results

When querying beliefs, you can use the `conflictPolicy` parameter on `search()` to control whether `"both"` beliefs appear:

```typescript
// "surface" (default) -- include conflicted beliefs in results, ranked normally
const withConflicts = await client.search("your query", 10, 0.7, "surface");

// "conservative" -- exclude beliefs with truth_state "both" from results entirely
const withoutConflicts = await client.search("your query", 10, 0.7, "conservative");
```

Use `"conservative"` when you need high-reliability answers and cannot afford to surface contradictory information. Use `"surface"` (the default) when you want visibility into conflicts so you can resolve them.

## Full Example: Automated Conflict Sweep

Putting it all together into a single function that finds, diagnoses, and resolves all conflicts:

```typescript
async function sweepAndResolveConflicts(): Promise<void> {
  const conflicts = await findConflictedBeliefs();

  for (const belief of conflicts) {
    console.log(`\n${"=".repeat(60)}`);
    console.log(`Processing: "${belief.claim}" (id=${belief.id})`);

    const explanation = await diagnoseConflict(belief.claim);
    if (!explanation) continue;

    // Skip beliefs that somehow resolved themselves
    if (explanation.truthState !== "both") {
      console.log(`  Already resolved to: ${explanation.truthState}`);
      continue;
    }

    // Resolve by retracting the weaker side
    await resolveByRetraction(belief.claim);
  }

  // Verify no conflicts remain
  const remaining = await findConflictedBeliefs();
  console.log(`\nConflict sweep complete. Remaining conflicts: ${remaining.length}`);
}

sweepAndResolveConflicts().catch(console.error);
```

## Summary

| Approach | When to Use | SDK Method |
|---|---|---|
| **Filter** (`listBeliefs` with `truthState: "both"`) | Find all conflicted beliefs | `client.listBeliefs({ truthState: "both" })` |
| **Diagnose** (`explain`) | Inspect supporting vs. attacking evidence | `client.explain(claim)` |
| **Retract** weaker evidence | One side is clearly less credible | `client.retract(evidenceId)` |
| **Revise** with new evidence | You have authoritative info to tip the balance | `client.revise(beliefId, evidence)` |
| **Working Memory Frame** | Batch resolution of multiple related conflicts | `client.frameOpen()` / `frameCommit()` |
| **Search policy** (`conservative`) | Exclude conflicted beliefs from query results | `client.search(query, limit, alpha, "conservative")` |
