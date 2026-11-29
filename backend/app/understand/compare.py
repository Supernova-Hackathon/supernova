"""What "the same extraction" means — one definition for the tests and `scripts/accuracy.py` (B3.5, B3.6).

Compared: intent, customer id, payment amount and mode, each item's product, qty and unit, and the
missing fields. Not compared: confidence, the quoted text, the parser label and `uncertain`, which
vary by parser without changing the draft.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


def _plain(e: Any) -> dict:
    return e.model_dump() if isinstance(e, BaseModel) else e


def key(extraction: Any) -> dict:
    e = _plain(extraction)
    customer = e.get("customer") or {}
    payment = e.get("payment") or {}
    return {
        "intent": e.get("intent"),
        "customer": customer.get("match_id"),
        "amount_paise": payment.get("amount_paise"),
        "mode": payment.get("mode"),
        "items": [(i.get("product_id"), i.get("qty"), i.get("unit")) for i in e.get("items") or []],
        "missing": sorted(e.get("missing") or []),
    }


def same(got: Any, expected: Any) -> bool:
    return key(got) == key(expected)


def diff(got: Any, expected: Any) -> dict[str, tuple[Any, Any]]:
    """field → (got, expected) for each field that differs."""
    g, x = key(got), key(expected)
    return {f: (g[f], x[f]) for f in g if g[f] != x[f]}
