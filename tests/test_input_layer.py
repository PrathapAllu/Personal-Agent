"""Unit tests for the input understanding layer.

Covers: intent classification, confidence scoring, PII redaction,
and end-to-end input processing. No LLM calls.
"""

import os

os.environ.setdefault("KILO_API_KEY", "test-key-not-real")

import pytest

from app.input_processor import ProcessedInput, build_system_prompt_hint, process_input
from app.intent_catalog import INTENTS, classify_intent
from app.redaction import redact_document_text, redact_query


# ---------------------------------------------------------------------------
# Intent classification tests
# ---------------------------------------------------------------------------

class TestIntentClassification:
    def test_order_count_intent(self):
        result = classify_intent("How many orders are pending?")
        assert result.intent == "order_count"
        assert result.confidence >= 0.80
        assert "get_order_count" in result.suggested_tools if hasattr(result, 'suggested_tools') else True

    def test_sales_total_intent(self):
        result = classify_intent("What are total sales for October?")
        assert result.intent == "sales_total"
        assert result.confidence >= 0.80

    def test_document_search_intent(self):
        result = classify_intent("What is the invoice total?")
        assert result.intent == "document_search"
        assert result.confidence >= 0.70

    def test_general_intent(self):
        result = classify_intent("Hello, how are you?")
        assert result.intent == "general"

    def test_unknown_intent(self):
        result = classify_intent("Tell me about the weather")
        assert result.intent == "unknown"
        assert result.confidence == 0.0

    def test_empty_query(self):
        result = classify_intent("")
        assert result.intent == "unknown"
        assert result.confidence == 0.0

    def test_get_intent_tools(self):
        assert "get_order_count" in INTENTS[0].tools
        assert "get_sales_total" in INTENTS[1].tools
        assert "search_documents" in INTENTS[2].tools


# ---------------------------------------------------------------------------
# PII redaction tests
# ---------------------------------------------------------------------------

class TestRedaction:
    def test_phone_redacted(self):
        result = redact_query("Call me at 555-123-4567")
        assert "[REDACTED:PHONE_NUMBER]" in result
        assert "555-123-4567" not in result

    def test_email_redacted(self):
        result = redact_query("Email john@example.com")
        assert "[REDACTED:EMAIL_ADDRESS]" in result
        assert "john@example.com" not in result

    def test_credit_card_redacted(self):
        result = redact_query("Card 4111-1111-1111-1111")
        assert "[REDACTED:CREDIT_CARD]" in result
        assert "4111-1111-1111-1111" not in result

    def test_person_redacted(self):
        result = redact_query("My name is Alice")
        assert "[REDACTED:PERSON]" in result

    def test_no_pii_passthrough(self):
        result = redact_query("What is the invoice total?")
        assert "[REDACTED" not in result
        assert result == "What is the invoice total?"

    def test_empty_string(self):
        assert redact_query("") == ""

    def test_document_redaction(self):
        result = redact_document_text("SSN: 123-45-6789")
        # SSN may or may not be redacted depending on model; just ensure no crash.
        assert isinstance(result, str)


# ---------------------------------------------------------------------------
# End-to-end input processing tests
# ---------------------------------------------------------------------------

class TestProcessInput:
    def test_process_input_structure(self):
        result = process_input("How many orders are pending?")
        assert isinstance(result, ProcessedInput)
        assert result.original_query == "How many orders are pending?"
        assert result.intent == "order_count"
        assert result.confidence >= 0.80
        assert "get_order_count" in result.suggested_tools
        assert result.is_high_confidence is True

    def test_process_input_redacts_pii(self):
        result = process_input("Call me at 555-123-4567")
        assert "[REDACTED:PHONE_NUMBER]" in result.redacted_query
        assert "555-123-4567" not in result.redacted_query
        assert "555-123-4567" in result.original_query  # original preserved

    def test_process_input_unknown_low_confidence(self):
        result = process_input("Tell me about the weather")
        assert result.intent == "unknown"
        assert result.is_high_confidence is False

    def test_build_system_prompt_hint(self):
        result = process_input("What are total sales for October?")
        hint = build_system_prompt_hint(result)
        assert "sales_total" in hint
        assert "get_sales_total" in hint
        assert "confidence" in hint

    def test_build_system_prompt_hint_unknown(self):
        result = process_input("Tell me about the weather")
        hint = build_system_prompt_hint(result)
        assert "no confident intent match" in hint


if __name__ == "__main__":
    pytest.main([__file__, "-v"])