"""Intent catalog for the input understanding layer.

Defines a small, hand-curated catalog of user intents with compiled regex
patterns and lightweight entity extractors. The catalog is used as a fast,
cheap pre-filter before the LLM: if a query matches a high-confidence regex
pattern, we tag the intent and pass it (plus any extracted entities) to the
LLM as a strong hint. Unmatched queries fall back to LLM-only routing.

Intents:
  order_count     -> get_order_count MCP tool
  sales_total     -> get_sales_total MCP tool
  document_search -> search_documents / RAG tool
  combined        -> needs more than one tool (LLM resolves)
  general         -> no tool, conversational / clarification
  unknown         -> no confident match, let LLM decide
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

# ---------------------------------------------------------------------------
# Intent registry
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Intent:
    name: str
    pattern: re.Pattern[str]
    confidence: float
    description: str
    # Tool(s) this intent maps to (for the LLM to use as a hint).
    tools: tuple[str, ...]


# Order of evaluation matters: more specific patterns first.
INTENTS: list[Intent] = [
    Intent(
        name="order_count",
        pattern=re.compile(
            r"\b(how many|count|number of)\b.*\b(order|orders)\b",
            re.IGNORECASE,
        ),
        confidence=0.90,
        description="Count orders matching optional filters",
        tools=("get_order_count",),
    ),
    Intent(
        name="sales_total",
        pattern=re.compile(
            r"\b(total\s+sales|sales\s+total|total\s+revenue|revenue|"
            r"how much.*sale|sum of.*order)\b",
            re.IGNORECASE,
        ),
        confidence=0.90,
        description="Total sales amount within an optional date range",
        tools=("get_sales_total",),
    ),
    Intent(
        name="document_search",
        pattern=re.compile(
            r"\b(invoice|line item|payment terms|return policy|"
            r"document|pdf|file|receipt|policy)\b",
            re.IGNORECASE,
        ),
        confidence=0.85,
        description="Search uploaded documents (invoices, policies, etc.)",
        tools=("search_documents",),
    ),
    Intent(
        name="combined",
        pattern=re.compile(
            r"\b(and|also|plus|as well as)\b",
            re.IGNORECASE,
        ),
        confidence=0.60,
        description="Likely needs more than one tool",
        tools=("get_order_count", "get_sales_total", "search_documents"),
    ),
    Intent(
        name="general",
        pattern=re.compile(
            r"\b(hello|hi|hey|help|thanks|thank you|bye|goodbye)\b",
            re.IGNORECASE,
        ),
        confidence=0.80,
        description="Conversational / greeting, no tool needed",
        tools=(),
    ),
]


# ---------------------------------------------------------------------------
# Matcher
# ---------------------------------------------------------------------------

@dataclass
class IntentMatch:
    intent: str
    confidence: float
    entities: dict[str, str]
    matched_pattern: str


def classify_intent(query: str) -> IntentMatch:
    """Classify a user query using the regex intent catalog.

    Returns the first high-confidence match. Falls back to ``unknown`` with
    low confidence when nothing matches, so the LLM can still decide.
    """
    q = query.strip()
    if not q:
        return IntentMatch(
            intent="unknown",
            confidence=0.0,
            entities={},
            matched_pattern="",
        )

    for intent in INTENTS:
        m = intent.pattern.search(q)
        if m:
            entities: dict[str, str] = {}
            # Pull in named groups if any exist in the pattern.
            for key, val in m.groupdict().items():
                if val:
                    entities[key] = val
            return IntentMatch(
                intent=intent.name,
                confidence=intent.confidence,
                entities=entities,
                matched_pattern=intent.pattern.pattern,
            )

    return IntentMatch(
        intent="unknown",
        confidence=0.0,
        entities={},
        matched_pattern="",
    )


def get_intent_tools(intent_name: str) -> tuple[str, ...]:
    """Return the tool names associated with an intent."""
    for intent in INTENTS:
        if intent.name == intent_name:
            return intent.tools
    return ()
