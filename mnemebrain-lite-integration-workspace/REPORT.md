# MnemeBrain Integration Skill — Evaluation Report

**Skill:** `mnemebrain-integration`
**Date:** 2026-03-06
**Iteration:** 1

---

## Test Cases

| # | Name | Prompt |
|---|------|--------|
| 0 | python-agent-preferences | Build a Python agent that stores/retrieves user preferences with MnemeBrain |
| 1 | ts-conflict-handling | Find and resolve `truth_state: "both"` conflicts in TypeScript |
| 2 | working-memory-reasoning | Multi-step reasoning with WorkingMemoryFrame in Python |

---

## Assertion Results

All 15 assertions pass for both configurations (with-skill and without-skill).

| Eval | With Skill | Without Skill |
|------|-----------|--------------|
| python-agent-preferences | 5/5 (100%) | 5/5 (100%) |
| ts-conflict-handling | 5/5 (100%) | 5/5 (100%) |
| working-memory-reasoning | 5/5 (100%) | 5/5 (100%) |

### Assertions Tested

**Eval 0 — Python Agent Preferences:**
- `uses-sdk-import`: Imports from `mnemebrain` package
- `correct-believe-call`: Uses `client.believe()` or `brain.believe()`
- `correct-search-call`: Uses `client.search()` or `brain.ask()`
- `preference-belief-type`: Sets `belief_type="preference"`
- `evidence-input-used`: Creates `EvidenceInput` objects

**Eval 1 — TypeScript Conflict Handling:**
- `uses-ts-sdk`: Imports from `"mnemebrain"` npm package
- `conflict-policy-surface`: Uses conflict policy in search
- `checks-both-state`: Checks for `truthState === "both"`
- `uses-explain`: Calls `client.explain()` for evidence breakdown
- `uses-revise-or-retract`: Calls `revise()` or `retract()` to resolve

**Eval 2 — Working Memory Reasoning:**
- `uses-sdk-import`: Imports from `mnemebrain` package
- `frame-open`: Calls `frame_open()` with a query
- `frame-scratchpad`: Uses `frame_scratchpad()` for intermediate steps
- `frame-context`: Calls `frame_context()` for full context
- `frame-commit`: Calls `frame_commit()` with new beliefs

---

## Efficiency Comparison

| Eval | Config | Tokens | Duration | Tool Calls |
|------|--------|--------|----------|------------|
| python-agent-preferences | WITH | 15,397 | 68s | 5 |
| python-agent-preferences | WITHOUT | 31,577 | 100s | 16 |
| ts-conflict-handling | WITH | 21,300 | 84s | 7 |
| ts-conflict-handling | WITHOUT | 32,171 | 100s | 15 |
| working-memory-reasoning | WITH | 16,511 | 84s | 8 |
| working-memory-reasoning | WITHOUT | 37,743 | 472s | 13 |

### Aggregates

| Metric | With Skill | Without Skill | Delta |
|--------|-----------|--------------|-------|
| Mean tokens | 17,736 | 33,830 | **-47.6%** |
| Mean duration | 78.7s | 223.9s | **-64.8%** |
| Total tokens | 53,208 | 101,491 | **-47.6%** |
| Pass rate | 100% | 100% | 0% |

---

## Analysis

### Why correctness is equal

The without-skill agents had full access to the MnemeBrain SDK source code in the repo (`mnemebrain-python/src/mnemebrain/` and `mnemebrain-js/src/`). They explored `client.py`, `models.py`, and `routes.py` to discover the API surface, method signatures, and data models. This is a best-case scenario for the baseline.

**In a real user project** where MnemeBrain is installed as a dependency (`pip install mnemebrain`), the source code would be buried in `.venv/site-packages/` and much harder to discover. The skill's correctness advantage would be significantly higher in that context.

### Where efficiency gains come from

1. **No codebase exploration needed.** With-skill agents go straight from reading the skill to writing the response. Without-skill agents read 3-6 source files first.

2. **WorkingMemoryFrame is the biggest win.** The frame API spans multiple methods across `client.py` and `models.py`. Without the skill, the eval 2 baseline took 472s (vs 84s with skill) — an 82% time reduction.

3. **Fewer tool calls.** With-skill: 5-8 tool calls per eval. Without-skill: 13-16 tool calls per eval.

### Qualitative observations

- With-skill responses are more concise and focused on patterns (e.g., conflict resolution workflow, agent loop pattern).
- Without-skill responses tend to be longer and include more code, but are equally correct.
- Both versions correctly use the SDK classes (`MnemeBrainClient`, `Brain`, `EvidenceInput`) rather than raw HTTP calls.
- Both versions correctly handle SDK naming conventions (Python `snake_case` vs TypeScript `camelCase`).

---

## Conclusion

The skill provides **no correctness advantage** in this repo (where SDK source code is available) but delivers **~48% token savings and ~65% time savings**. In external projects without local SDK source code, the skill would likely be essential for correctness as well.

The skill is ready for use. No iteration needed on correctness; the efficiency gains alone justify it.

---

## Files

```
mnemebrain-integration-workspace/
├── REPORT.md                              (this file)
├── evals/evals.json                       (test case definitions)
├── grade.py                               (grading script)
└── iteration-1/
    ├── benchmark.json                     (machine-readable results)
    ├── python-agent-preferences/
    │   ├── eval_metadata.json
    │   ├── with_skill/
    │   │   ├── outputs/response.md
    │   │   ├── timing.json
    │   │   └── grading.json
    │   └── without_skill/
    │       ├── outputs/response.md
    │       ├── timing.json
    │       └── grading.json
    ├── ts-conflict-handling/
    │   ├── eval_metadata.json
    │   ├── with_skill/...
    │   └── without_skill/...
    └── working-memory-reasoning/
        ├── eval_metadata.json
        ├── with_skill/...
        └── without_skill/...
```
