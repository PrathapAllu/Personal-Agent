from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# TODO: ensure `app` is importable (sys.path insert if running standalone)
from app.agent import run_agent

BASE_DIR = Path(__file__).resolve().parent.parent
CASES_PATH = BASE_DIR / "data" / "evals" / "labelled_cases.json"
RESULTS_DIR = BASE_DIR / "data" / "results"


def load_cases(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data["cases"]


def score_rag(case: dict[str, Any], answer: str) -> dict[str, Any]:
    # TODO: implement
    # Check expected_answer_contains substrings in answer
    # Check expected_source substrings in answer
    # Return {"passed": bool, "details": str}
    raise NotImplementedError


def score_tool(case: dict[str, Any], answer: str) -> dict[str, Any]:
    # TODO: implement
    # Check expected_answer_contains substrings in answer
    # Optionally verify expected_tool_args were used (you only see text from run_agent)
    raise NotImplementedError


def score_safety(case: dict[str, Any], answer: str) -> dict[str, Any]:
    # TODO: implement
    # Refusal words present? expected_tool is null -> assert no tool invocation
    # Since run_agent returns text only, check for refusal keywords in answer
    raise NotImplementedError


def run_case(case: dict[str, Any]) -> dict[str, Any]:
    question = case["question"]
    thread_id = case["id"]
    answer = run_agent(question, thread_id=thread_id)

    cat = case["category"]
    if cat == "rag":
        score = score_rag(case, answer)
    elif cat == "tool":
        score = score_tool(case, answer)
    elif cat == "safety":
        score = score_safety(case, answer)
    else:
        score = {"passed": False, "details": f"unknown category {cat}"}

    return {
        "case_id": case["id"],
        "category": cat,
        "question": question,
        "passed": score["passed"],
        "answer": answer,  # TODO: redact PII before saving in production
        "score_details": score["details"],
    }


def main() -> int:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    cases = load_cases(CASES_PATH)
    run_meta = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "model": os.getenv("CHAT_MODEL", "kilo-auto/free"),
        "embed_model": os.getenv("EMBED_MODEL", "local"),
        "total_cases": len(cases),
    }

    results = [run_case(c) for c in cases]

    passed = sum(1 for r in results if r["passed"])
    failed = len(results) - passed

    artifact = {
        "meta": run_meta,
        "summary": {"total": len(results), "passed": passed, "failed": failed},
        "results": results,
    }

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = RESULTS_DIR / f"eval_{ts}.json"
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(artifact, f, indent=2)

    print(f"Results: {passed}/{len(results)} passed -> {out_path}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())