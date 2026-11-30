"""OpenAI parser: one sentence → the same `ExtractionResult` as the rule parser (task B3.3).

The model extracts only: names, quantities, units, stated amounts and the intent. Code then
- checks each product and unit id against the shop data,
- runs the customer name through `match.py` again (the model never picks a customer id),
- works out `missing` and `uncertain` the same way the rule parser does.

Any error — no key, a timeout, an output that does not validate, an id the shop does not have in a
way that cannot be repaired — raises `ProviderError`. The router then uses the rule parser on the
same text, so `parser` is `openai` only when the model output is used.

The prompt carries customer names and product aliases only: no phone numbers, no balances, no prices.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Literal

from pydantic import BaseModel, ConfigDict

from app.contracts.models import ExtractedCustomer, ExtractedItem, ExtractedPayment, ExtractionResult
from app.providers.base import ProviderError
from app.providers.llm import openai as llm

from . import lexicon
from .match import match_customer, match_product
from .normalize import normalize

PROMPT = Path(__file__).resolve().parent / "prompts" / "extract.md"

CUSTOMER_MATCH_CONF = 0.95
CUSTOMER_LOW_CONF = 0.6
SLOT_CONF = 0.9
SLOT_LOW_CONF = 0.6

Intent = Literal[
    "payment", "credit_sale", "cash_sale", "mixed", "restock", "query_balance", "query_day", "query_stock"
]


class LlmItem(BaseModel):
    """Strict: every field required, `null` for an empty value, no extra field."""

    model_config = ConfigDict(extra="forbid")

    text: str
    product_id: str | None
    qty: int | None
    unit: str | None


class LlmExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intent: Intent | None
    customer_name: str | None
    payment_amount_rupees: int | None
    payment_mode: Literal["cash", "upi"] | None
    items: list[LlmItem]
    stated_total_rupees: int | None


# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------


def _get(obj: Any, name: str, default: Any = None) -> Any:
    return obj.get(name, default) if isinstance(obj, dict) else getattr(obj, name, default)


@lru_cache
def _template() -> str:
    return PROMPT.read_text(encoding="utf-8")


def system_prompt(customers: Iterable[Any], products: Iterable[Any]) -> str:
    """The prompt with this shop's names and words. No phone, balance or price ever goes in."""
    people = []
    for c in customers:
        aliases = [a for a in (_get(c, "aliases") or []) if a.lower() != _get(c, "name", "").lower()]
        people.append(f"- {_get(c, 'name')}" + (f" (also: {', '.join(aliases)})" if aliases else ""))
    goods = []
    for p in products:
        pid = _get(p, "id")
        words = list(dict.fromkeys([*lexicon.PRODUCTS.get(pid, ()), *(_get(p, "aliases") or [])]))
        goods.append(f"- {pid}: {', '.join(words)}")
    units = [f"- {uid}: {', '.join(words)}" for uid, words in lexicon.UNITS.items()]
    return (
        _template()
        .replace("{customers}", "\n".join(people) or "- (none yet)")
        .replace("{products}", "\n".join(goods))
        .replace("{units}", "\n".join(units))
    )


# ---------------------------------------------------------------------------
# Model output → ExtractionResult, checked against the shop
# ---------------------------------------------------------------------------


def _customer(name: str | None, customers: list[Any]) -> ExtractedCustomer | None:
    if not name or not name.strip():
        return None
    result = match_customer(name, customers)
    if result.status == "match":
        return ExtractedCustomer(text=name, match_id=result.id, candidates=[c.id for c in result.candidates],
                                 confidence=CUSTOMER_MATCH_CONF)
    # Ambiguous, low or unknown: never the model's pick. The dialog asks.
    return ExtractedCustomer(text=name, match_id=None, candidates=[c.id for c in result.candidates],
                             confidence=CUSTOMER_LOW_CONF)


def _product_id(item: LlmItem, known: set[str]) -> tuple[str | None, bool]:
    """(product id, uncertain). A listed id is kept; anything else is matched from the words again."""
    if item.product_id in known:
        return item.product_id, False
    # The model's id, then each word of the item as said ("2 peti tel" → "tel"). Word by word: the
    # product matcher compares whole words, so a phrase never matches as a whole.
    words = [item.product_id] if item.product_id else []
    words += normalize(item.text).tokens if item.text else []
    for word in words:
        hit = match_product(word)
        if hit.status == "match" and hit.candidates[0].id in known:
            return hit.candidates[0].id, item.product_id is not None and item.product_id != hit.candidates[0].id
    return None, False


def _unit(unit: str | None) -> str | None:
    if not unit:
        return None
    if unit in lexicon.UNITS:
        return unit
    entry = lexicon.lookup(unit)
    return entry.id if entry and entry.kind == "unit" else None


def _rupees(value: int | None) -> int | None:
    if value is None:
        return None
    if value <= 0:
        raise ProviderError("provider_error", "amount not positive")
    return value * 100


def to_extraction(out: LlmExtraction, text: str, customers: Iterable[Any], products: Iterable[Any]) -> ExtractionResult:
    customers, products = list(customers), list(products)
    language = normalize(text).language
    if out.intent is None:
        return ExtractionResult(intent=None, missing=["intent"], language=language, parser="openai")

    known = {_get(p, "id") for p in products}
    customer = _customer(out.customer_name, customers)

    items: list[ExtractedItem] = []
    uncertain: list[str] = []
    for i, raw in enumerate(out.items):
        pid, unsure = _product_id(raw, known)
        qty = raw.qty if raw.qty is not None and raw.qty > 0 else None
        if raw.qty is not None and raw.qty <= 0:
            raise ProviderError("provider_error", "qty not positive")
        if unsure:
            uncertain.append(f"items[{i}].product_id")
        items.append(ExtractedItem(text=raw.text, product_id=pid, qty=qty, unit=_unit(raw.unit),
                                   confidence=SLOT_LOW_CONF if unsure else SLOT_CONF))

    if out.intent == "query_stock":
        stock_items = [ExtractedItem(text=it.product_id, product_id=it.product_id) for it in items if it.product_id]
        return ExtractionResult(intent="query_stock", items=stock_items, missing=[] if stock_items else ["items"],
                                language=language, parser="openai")
    if out.intent == "query_balance":
        unc = [] if customer is None or customer.match_id else ["customer"]
        return ExtractionResult(intent="query_balance", customer=customer, uncertain=unc, language=language,
                                parser="openai")
    if out.intent == "query_day":
        return ExtractionResult(intent="query_day", language=language, parser="openai")

    amount = _rupees(out.payment_amount_rupees)
    payment = None
    if out.intent in {"payment", "mixed"}:
        payment = ExtractedPayment(amount_paise=amount, mode=out.payment_mode, confidence=SLOT_CONF)
    elif out.intent == "cash_sale" and out.payment_mode:
        payment = ExtractedPayment(amount_paise=None, mode=out.payment_mode, confidence=SLOT_CONF)

    missing: list[str] = []
    if out.intent in {"payment", "credit_sale", "mixed"} and customer is None:
        missing.append("customer")
    if out.intent in {"payment", "mixed"} and amount is None:
        missing.append("amount")
    if out.intent in {"credit_sale", "cash_sale", "restock", "mixed"} and not items:
        missing.append("items")
    missing.extend(f"items[{i}].qty" for i, it in enumerate(items) if it.qty is None)
    if customer is not None and customer.match_id is None:
        uncertain.append("customer")

    return ExtractionResult(
        intent=out.intent,
        customer=customer if out.intent != "restock" and out.intent != "cash_sale" else None,
        payment=payment,
        items=[] if out.intent == "payment" else items,
        stated_total_paise=_rupees(out.stated_total_rupees),
        missing=missing,
        uncertain=list(dict.fromkeys(uncertain)),
        language=language,
        parser="openai",
    )


def parse(text: str, customers: Iterable[Any], products: Iterable[Any], *, model: str | None = None) -> ExtractionResult:
    """Send the original text to the model and check what comes back. Raises ProviderError on any error."""
    customers, products = list(customers), list(products)
    out = llm.extract_structured(system_prompt(customers, products), text, LlmExtraction, model=model)
    try:
        return to_extraction(out, text, customers, products)
    except ProviderError:
        raise
    except Exception as exc:  # noqa: BLE001 — anything unexpected: the router falls back to rules
        raise ProviderError("provider_error", type(exc).__name__) from None
