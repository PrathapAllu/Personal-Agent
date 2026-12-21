"""PII redaction layer using Microsoft Presidio.

Provides redaction of personally identifiable information from user queries
and document text before either reaches the LLM or is stored. Designed so the
redaction engine can be swapped or disabled via environment variables without
touching callers.

Environment variables:
  PII_REDACTION_ENABLED   - "1" to enable redaction (default: "1")
  PII_REDACTION_ENTITIES  - Comma-separated Presidio entity types to redact
                            (default: PHONE_NUMBER, EMAIL_ADDRESS, CREDIT_CARD,
                            IBAN_CODE, US_SSN, US_PASSPORT, US_DRIVER_LICENSE,
                            US_BANK_NUMBER, IP_ADDRESS, NRP, LOCATION, PERSON)
  PII_REDACTION_PLACEHOLDER - Placeholder text inserted for each redacted entity
                              (default: "[REDACTED:{entity_type}]")
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

_ENABLED_DEFAULT = "1"
_ENTITIES_DEFAULT = (
    "PHONE_NUMBER,EMAIL_ADDRESS,CREDIT_CARD,IBAN_CODE,US_SSN,"
    "US_PASSPORT,US_DRIVER_LICENSE,US_BANK_NUMBER,IP_ADDRESS,NRP,LOCATION,PERSON"
)
_PLACEHOLDER_DEFAULT = "[REDACTED:{entity_type}]"


@dataclass(frozen=True)
class RedactionConfig:
    enabled: bool
    entities: tuple[str, ...]
    placeholder: str


def _load_config() -> RedactionConfig:
    enabled = os.getenv("PII_REDACTION_ENABLED", _ENABLED_DEFAULT) == "1"
    raw_entities = os.getenv("PII_REDACTION_ENTITIES", _ENTITIES_DEFAULT)
    entities = tuple(e.strip() for e in raw_entities.split(",") if e.strip())
    placeholder = os.getenv("PII_REDACTION_PLACEHOLDER", _PLACEHOLDER_DEFAULT)
    return RedactionConfig(enabled=enabled, entities=entities, placeholder=placeholder)


_CONFIG: Optional[RedactionConfig] = None


def _get_config() -> RedactionConfig:
    global _CONFIG
    if _CONFIG is None:
        _CONFIG = _load_config()
    return _CONFIG


class RedactionEngine:
    """Wraps Presidio Analyzer + Anonymizer.

    Presidio is imported lazily so the module imports cleanly even when the
    `presidio-analyzer` / `presidio-anonymizer` packages are not installed.
    """

    def __init__(self) -> None:
        self._analyzer = None
        self._anonymizer = None
        self._initialized = False

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        try:
            from presidio_analyzer import AnalyzerEngine
            from presidio_anonymizer import AnonymizerEngine
            from presidio_anonymizer.entities import OperatorConfig

            self._analyzer = AnalyzerEngine()
            self._anonymizer = AnonymizerEngine()
            self._OperatorConfig = OperatorConfig
        except ImportError:
            # Presidio not installed — redaction is a no-op.
            self._analyzer = None
            self._anonymizer = None
        self._initialized = True

    def redact(self, text: str) -> str:
        """Return ``text`` with PII entities replaced by placeholders.

        If redaction is disabled or Presidio is unavailable, returns the input
        unchanged.
        """
        config = _get_config()
        if not config.enabled or not text:
            return text

        self._ensure_initialized()
        if self._analyzer is None or self._anonymizer is None:
            return text

        cfg = config
        analyzer_results = self._analyzer.analyze(
            text=text,
            entities=list(cfg.entities),
            language="en",
        )

        if not analyzer_results:
            return text

        operators = {
            res.entity_type: self._OperatorConfig(
                "replace",
                {"new_value": cfg.placeholder.format(entity_type=res.entity_type)},
            )
            for res in analyzer_results
        }

        return self._anonymizer.anonymize(
            text=text,
            analyzer_results=analyzer_results,
            operators=operators,
        ).text


_engine: Optional[RedactionEngine] = None


def get_engine() -> RedactionEngine:
    global _engine
    if _engine is None:
        _engine = RedactionEngine()
    return _engine


def redact_query(text: str) -> str:
    """Redact PII in a user query string."""
    return get_engine().redact(text)


def redact_document_text(text: str) -> str:
    """Redact PII in document text (called during indexing / retrieval)."""
    return get_engine().redact(text)
