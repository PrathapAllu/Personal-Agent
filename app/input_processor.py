"""Input understanding layer: intent + redaction + routing hints.

Pipeline for every user query:

    raw query
        │
        ▼
    [1] PII redaction (Presidio)        -> redacted_query
        │
        ▼
    [2] Regex intent catalog match      -> intent_match (name, confidence, entities)
        │
        ▼
    [3] LLM routing hint assembly       -> {intent, confidence, entities, redacted_query}

The regex match is a *hint*, not a hard router: the LLM still decides which
tool to call, but now it receives the intent tag and extracted entities so it
can route faster, cheaper, and more accurately. Queries that don't match any
pattern fall through with ``intent="unknown"`` and low confidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.intent_catalog import IntentMatch, classify_intent, get_intent_tools
from app.redaction import redact_query


@dataclass
class ProcessedInput:
    """Result of processing a raw user query through the input layer."""

    original_query: str
    redacted_query: str
    intent: str
    confidence: float
    entities: dict[str, str]
    suggested_tools: tuple[str, ...]
    is_high_confidence: bool
    match_reason: str


def process_input(
    query: str,
    high_confidence_threshold: float = 0.80,
) -> ProcessedInput:
    """Run a raw user query through the full input understanding pipeline.

    Args:
        query: The raw user question.
        high_confidence_threshold: Confidence at or above which we treat the
            regex intent match as reliable enough to surface prominently to
            the LLM.

    Returns:
        A :class:`ProcessedInput` with redacted text, intent tag, confidence,
        extracted entities, and suggested tools.
    """
    # [1] Redact PII before anything else so PII never reaches logs / LLM.
    redacted_query = redact_query(query)

    # [2] Classify intent via regex catalog.
    intent_match = classify_intent(redacted_query)

    # [3] Assemble routing hints for the LLM.
    suggested_tools = get_intent_tools(intent_match.intent)
    is_high_confidence = intent_match.confidence >= high_confidence_threshold

    match_reason = (
        f"regex matched '{intent_match.matched_pattern}'"
        if intent_match.matched_pattern
        else "no regex match"
    )

    return ProcessedInput(
        original_query=query,
        redacted_query=redacted_query,
        intent=intent_match.intent,
        confidence=intent_match.confidence,
        entities=intent_match.entities,
        suggested_tools=suggested_tools,
        is_high_confidence=is_high_confidence,
        match_reason=match_reason,
    )


def build_system_prompt_hint(processed: ProcessedInput) -> str:
    """Build a short system-prompt hint string from a processed input.

    The caller prepends this to the LLM system prompt so the model knows the
    input-layer's best guess before it chooses tools.
    """
    if processed.intent == "unknown":
        return (
            "Input layer: no confident intent match. Route based on the "
            "user's question alone."
        )

    tools_str = ", ".join(processed.suggested_tools) if processed.suggested_tools else "none"
    entities_str = (
        "; ".join(f"{k}={v}" for k, v in processed.entities.items())
        if processed.entities
        else "none"
    )
    return (
        f"Input layer: detected intent '{processed.intent}' "
        f"(confidence {processed.confidence:.2f}). "
        f"Suggested tools: {tools_str}. "
        f"Extracted entities: {entities_str}. "
        f"Use the redacted user query below; PII has been replaced with placeholders."
    )
