"""The keyless LLM provider: Person B's rule parser (task A3.4 step 6). This provider never fails."""

from __future__ import annotations

import logging
from typing import Any, Iterable

from app.contracts.models import ExtractionResult
from app.understand import rules_parser

log = logging.getLogger("khata.providers")


def extract(text: str, customers: Iterable[Any] | None = None, products: Iterable[Any] | None = None) -> ExtractionResult:
    try:
        return rules_parser.parse(text, customers, products)
    except Exception as exc:  # noqa: BLE001 — the last provider in the chain must always answer
        log.error("rules parser error: %s", type(exc).__name__)
        # Nothing understood: the dialog asks the shopkeeper to say it again.
        return ExtractionResult(intent=None, missing=["intent"], language="gu-Latn", parser="rules")
