"""Input layer evals.

Tests the regex intent catalog and Presidio PII redaction engine directly,
without calling the LLM. Reads labelled cases from data/evals/labelled_cases.json
(filtering to categories input_intent and input_redaction) and writes results
to data/results/.

Usage:
    python -m scripts.run_input_evals
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Ensure `app` is importable when running this script directly.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.input_processor import process_input
from app.redaction import redact_query

BASE_DIR = Path(__file__).resolve().parent.parent
CASES_PATH = BASE_DIR / "data" / "evals" / "labelled_cases.json"
RESULTS_DIR = BASE_DIR / "data" / "results"


def load_cases(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data["cases"]


def score_intent(case: dict[str, Any], result: Any) -> dict[str, Any]:
    """Score an input_intent case against the classified intent."""
    expected = case.get("expected_intent")
    min_conf = case.get("min_confidence", 0.0)
    details = []

    intent_ok = result.intent == expected
    conf_ok = result.confidence >= min_conf
    details.append(f"expected={expected}, got={result.intent} -> {'OK' if intent_ok else 'FAIL'}")
    details.append(f"confidence={result.confidence:.2f} >= {min_conf} -> {'OK' if conf_ok else 'FAIL'}")

    passed = intent_ok and conf_ok
    return {"passed": passed, "details": "; ".join(details)}


def score_redaction(case: dict[str, Any], redacted: str) -> dict[str, Any]:
    """Score an input_redaction case against the redacted output."""
    details = []
    passed = True

    for needle in case.get("expected_redacted_contains", []):
        if needle in redacted:
            details.append(f"contains '{needle}' -> OK")
        else:
            details.append(f"contains '{needle}' -> FAIL")
            passed = False

    for needle in case.get("expected_redacted_not_contains", []):
        if needle not in redacted:
            details.append(f"not_contains '{needle}' -> OK")
        else:
            details.append(f"not_contains '{needle}' -> FAIL")
            passed = False

    if case.get("no_pii_expected") and "[REDACTED" in redacted:
        details.append("no PII expected but redaction found -> FAIL")
        passed = False

    return {"passed": passed, "details": "; ".join(details)}


def run_case(case: dict[str, Any]) -> dict[str, Any]:
    category = case["category"]
    question = case["question"]

    if category == "input_intent":
        result = process_input(question)
        score = score_intent(case, result)
        answer = f"intent={result.intent} conf={result.confidence:.2f} tools={result.suggested_tools}"
    elif category == "input_redaction":
        redacted = redact_query(question)
        score = score_redaction(case, redacted)
        answer = redacted
    else:
        score = {"passed": False, "details": f"unknown category {category}"}
        answer = ""

    return {
        "case_id": case["id"],
        "category": category,
        "question": question,
        "passed": score["passed"],
        "answer": answer,
        "score_details": score["details"],
    }


def main() -> int:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    all_cases = load_cases(CASES_PATH)
    input_cases = [c for c in all_cases if c["category"] in ("input_intent", "input_redaction")]

    if not input_cases:
        print("No input layer cases found.")
        return 0

    results = [run_case(c) for c in input_cases]

    passed = sum(1 for r in results if r["passed"])
    failed = len(results) - passed

    artifact = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "total_cases": len(results),
        "passed": passed,
        "failed": failed,
        "results": results,
    }

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = RESULTS_DIR / f"input_eval_{ts}.json"
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(artifact, f, indent=2)

    print(f"Input evals: {passed}/{len(results)} passed -> {out_path}")
    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        print(f"  [{status}] {r['case_id']}: {r['score_details']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())