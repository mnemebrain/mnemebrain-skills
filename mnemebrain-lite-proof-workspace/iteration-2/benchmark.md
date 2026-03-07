# MnemeBrain Proof Skill -- Iteration 2 Benchmark Report

## Summary

| Metric | With Skill | Without Skill | Delta |
|--------|-----------|---------------|-------|
| **Pass Rate** | **100%** (17/17) | 76.5% (13/17) | **+23.5%** |
| **Avg Tokens** | **21,853** | 35,939 | **-39.2%** |
| **Avg Duration** | 94.9s | 96.6s | -1.8% |

---

## Per-Eval Results

### Eval 0: Skeptical Developer

**Prompt:** "I'm building an agent with langchain and I just use a python dict for memory. My coworker says I should use mnemebrain-lite instead but I don't see why. Can you show me what I'm missing?"

| Assertion | With Skill | Without Skill |
|-----------|-----------|---------------|
| Explains silent overwrite vs contradiction detection | PASS | PASS |
| Concrete before/after example | PASS | PASS |
| Ran proof_demo.py with actual computed numbers | **PASS** | **FAIL** |
| Covers 3+ failure scenarios | PASS | PASS |
| Respectful tone, acknowledges dicts work | PASS | PASS |
| Failure-first framing (leads with what breaks) | **PASS** | **FAIL** |

**With Skill (15,629 tokens, 75.6s):**
- Title: "Why Your Dict Will Betray You: 5 Failures You Can't Fix Without Belief Memory"
- Every section follows: failure code -> computed proof numbers -> one-line takeaway
- Includes actual script output: confidence=0.520, 9.9% decay, 0.831 vs 0.319
- Closes with: "Try implementing any one of these five with a dict"
- Tone: direct, empathetic ("It works. Until it doesn't.")

**Without Skill (34,459 tokens, 85.6s):**
- Title: "Why mnemebrain-lite Over a Plain Dict for Agent Memory"
- Structure is feature-oriented: "mnemebrain-lite uses Belnap four-valued logic" rather than "your dict breaks here"
- No script run -- values are hand-written code examples (reliable but not verified)
- Also covers working memory (extra scope the skill didn't push)
- Tone: excellent ("Fair question. A Python dict works.")
- 2.2x more tokens for a comparable-quality response

**Delta analysis:** The with-skill response is tighter, more visceral, and includes real numbers. The without-skill response is thorough but reads more like documentation than a proof. The 2.2x token difference is significant -- the without-skill agent spent tokens exploring the codebase that the skill made unnecessary.

---

### Eval 1: Investor Demo

**Prompt:** "We have a demo next week for investors. I need to show why MnemeBrain's belief memory is better than what other agent frameworks do. Can you help me put together a compelling proof?"

| Assertion | With Skill | Without Skill |
|-----------|-----------|---------------|
| Demo-ready material | PASS | PASS |
| Talking points / narrative structure | PASS | PASS |
| Ran proof_demo.py with actual numbers | **PASS** | **FAIL** |
| Clear comparison table | PASS | PASS |
| Accessible to non-technical investors | PASS | PASS |
| Ends with reframe/challenge | PASS | PASS |

**With Skill (16,845 tokens, 98.4s):**
- Narrative arc explicitly stated upfront: "Every agent framework stores memory as flat key-value pairs. Here are five ways that breaks."
- Each scenario has an explicit "Talking point:" callout
- Includes FULL script output (all 5 scenarios with computed values) as "Demo Script Output" section
- Summary table labeled "Put This on a Slide"
- Closes with reframe: "should every team build all of this themselves?"
- 293 lines, tightly structured around the demo format

**Without Skill (44,342 tokens, 131.4s):**
- Opens with strong one-liner: "the difference between a filing cabinet and a brain"
- Head-to-head walkthrough showing LangChain/Mem0 vs MnemeBrain on same scenario
- Includes benchmark claims (7B+MnemeBrain vs 70B) with research citations
- 4-scene demo script with curl commands and timing estimates
- Architecture diagram, moat analysis, working memory section
- 291 lines but 2.6x more tokens (extensive codebase exploration)
- Excellent quality but over-scoped for a "proof" demo

**Delta analysis:** Both are strong. The with-skill response is more focused and includes real script output. The without-skill response is broader (benchmark claims, architecture, moat) which may actually be more useful for investors -- but it didn't run the proof script. The without-skill agent also cited research papers (HippoRAG, Titans, Lewis et al.) which adds credibility but wasn't asked for. Token efficiency strongly favors the skill.

---

### Eval 2: Contradiction Fix

**Prompt:** "Our agent keeps giving contradictory answers because the memory just overwrites old values. Like a user says they're vegetarian and then mentions eating steak and the agent just forgets the vegetarian part. How would mnemebrain-lite fix this?"

| Assertion | With Skill | Without Skill |
|-----------|-----------|---------------|
| Explains BOTH truth state (Belnap) | PASS | PASS |
| Uses the vegetarian/steak scenario | PASS | PASS |
| Shows how to surface/resolve conflict | PASS | PASS |
| Code or script output showing believe() | PASS | PASS |
| Actual computed values (not hand-written) | **PASS** | **FAIL** |

**With Skill (33,086 tokens, 110.6s):**
- Opens with "You described exactly the failure mode that flat key-value memory was never designed to handle"
- Shows actual engine code (compute_truth_state) alongside computed output
- Computed values: truth_state=both, confidence=0.520, effective_weight=0.720, 0.420
- ConflictPolicy table with "when to use" column
- Extends beyond contradiction to show compound advantage (retraction, explainability, decay)
- Closes with challenge: "Try implementing contradiction detection with a dict"

**Without Skill (29,016 tokens, 72.7s):**
- Well-structured 6-section explanation: evidence ledger, Belnap, explain(), conflict policies, time decay, retraction
- Concrete code walkthrough with believe(), revise(), explain()
- ConflictPolicy explanation with all 3 options
- Values appear hand-written: "confidence: 0.82", "truth_state = TRUE" -- plausible but not from running the engine
- Summary table is clean and effective
- Slightly shorter but didn't run the script

**Delta analysis:** The with-skill response is more grounded (real numbers from the engine). The without-skill response is well-organized but uses estimated values. For a user with an active bug, seeing computed output ("here's what actually happens when you run this") is more convincing than code examples with placeholder values.

---

## Cross-Eval Analysis

### What the skill consistently improved:
1. **Computed numbers** -- 3/3 with-skill runs included real script output. 0/3 without-skill runs did. This is the skill's strongest differentiator.
2. **Failure-first framing** -- With-skill responses lead with "here's how your dict breaks" rather than "here's what mnemebrain features are." More persuasive for the proof use case.
3. **Token efficiency** -- 39% fewer tokens on average. The skill prevents unnecessary codebase exploration.
4. **Challenge close** -- All with-skill responses ended with a reframe. 2/3 without-skill did too, but less pointed.

### What the without-skill baseline did well:
1. **Breadth** -- The without-skill responses covered working memory, architecture, research citations, and benchmark claims that the skill didn't push for.
2. **Tone** -- The skeptical-developer without-skill response had arguably the best opening line: "Fair question. A Python dict works."
3. **Adaptability** -- The investor demo without-skill response included a moat analysis and market positioning that an investor audience would value.

### Non-discriminating assertions (passed in both):
- Contradiction explanation (Belnap BOTH state)
- Using the vegetarian/steak scenario
- Comparison tables
- Covering 3+ scenarios
- ConflictPolicy explanation

These assertions always pass because the codebase itself is well-documented -- any agent that reads it will extract these points. The skill's value is in the _framing_ and _execution_ (running the script), not the raw information.

### Potential skill improvements for next iteration:
1. **Audience-specific extras** -- For investor demos, the skill could prompt for benchmark claims and research citations (which the without-skill agent found on its own).
2. **Tone guidance** -- The without-skill "Fair question" opening was better than the with-skill "Your dict will betray you" for the skeptical developer audience. The skill could suggest a more empathetic opening.
3. **Working memory** -- Neither the skill nor its script covers WorkingMemoryFrame. Adding a 6th scenario could strengthen the proof for technical evaluators.
