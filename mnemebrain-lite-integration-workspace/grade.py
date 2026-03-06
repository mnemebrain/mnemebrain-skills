"""Grade eval outputs against assertions."""
import json
import re
from pathlib import Path

WORKSPACE = Path(__file__).parent / "iteration-1"

def check(text: str, patterns: list[str]) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)

EVALS = {
    "python-agent-preferences": {
        "assertions": [
            {
                "text": "uses-sdk-import",
                "patterns": [r"from mnemebrain import", r"import mnemebrain"],
                "negative": [r"import httpx", r"import requests", r"curl "],
            },
            {
                "text": "correct-believe-call",
                "patterns": [r"\.believe\(", r"brain\.believe\(", r"client\.believe\("],
            },
            {
                "text": "correct-search-call",
                "patterns": [r"\.search\(", r"\.ask\(", r"brain\.ask\(", r"client\.search\("],
            },
            {
                "text": "preference-belief-type",
                "patterns": [r'belief_type\s*=\s*["\']preference["\']', r'belief_type="preference"'],
            },
            {
                "text": "evidence-input-used",
                "patterns": [r"EvidenceInput\("],
            },
        ],
    },
    "ts-conflict-handling": {
        "assertions": [
            {
                "text": "uses-ts-sdk",
                "patterns": [r'from "mnemebrain"', r"from 'mnemebrain'", r'import.*from.*mnemebrain'],
            },
            {
                "text": "conflict-policy-surface",
                "patterns": [r'surface', r'conflict.?policy'],
            },
            {
                "text": "checks-both-state",
                "patterns": [r'truthState.*===.*"both"', r"TruthState\.BOTH", r'truth_state.*both', r"truthState.*both"],
            },
            {
                "text": "uses-explain",
                "patterns": [r"\.explain\("],
            },
            {
                "text": "uses-revise-or-retract",
                "patterns": [r"\.revise\(", r"\.retract\("],
            },
        ],
    },
    "working-memory-reasoning": {
        "assertions": [
            {
                "text": "uses-sdk-import",
                "patterns": [r"from mnemebrain import", r"import mnemebrain"],
            },
            {
                "text": "frame-open",
                "patterns": [r"frame_open\(", r"frameOpen\("],
            },
            {
                "text": "frame-scratchpad",
                "patterns": [r"frame_scratchpad\(", r"frameScratchpad\("],
            },
            {
                "text": "frame-context",
                "patterns": [r"frame_context\(", r"frameContext\("],
            },
            {
                "text": "frame-commit",
                "patterns": [r"frame_commit\(", r"frameCommit\("],
            },
        ],
    },
}

results = {}

for eval_name, config in EVALS.items():
    for variant in ["with_skill", "without_skill"]:
        path = WORKSPACE / eval_name / variant / "outputs" / "response.md"
        text = path.read_text()

        expectations = []
        for a in config["assertions"]:
            passed = check(text, a["patterns"])
            # Check negative patterns if present
            if passed and "negative" in a:
                if check(text, a["negative"]):
                    passed = False  # SDK should be primary, not raw HTTP

            expectations.append({
                "text": a["text"],
                "passed": passed,
                "evidence": f"Pattern {'found' if passed else 'not found'} in response",
            })

        grading_path = WORKSPACE / eval_name / variant / "grading.json"
        grading = {"expectations": expectations}
        grading_path.write_text(json.dumps(grading, indent=2))

        passed_count = sum(1 for e in expectations if e["passed"])
        total = len(expectations)
        results[f"{eval_name}/{variant}"] = {
            "passed": passed_count,
            "total": total,
            "pass_rate": passed_count / total,
        }

# Print summary
print("\n=== GRADING RESULTS ===\n")
for key, r in results.items():
    status = "PASS" if r["pass_rate"] == 1.0 else "PARTIAL" if r["pass_rate"] > 0 else "FAIL"
    print(f"  {status} {key}: {r['passed']}/{r['total']} ({r['pass_rate']:.0%})")

print("\n=== TIMING COMPARISON ===\n")
for eval_name in EVALS:
    for variant in ["with_skill", "without_skill"]:
        timing_path = WORKSPACE / eval_name / variant / "timing.json"
        timing = json.loads(timing_path.read_text())
        label = "WITH" if variant == "with_skill" else "WITHOUT"
        print(f"  {eval_name} ({label}): {timing['total_tokens']} tokens, {timing['total_duration_seconds']:.0f}s")
