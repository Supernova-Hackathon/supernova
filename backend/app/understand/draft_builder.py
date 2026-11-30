"""ExtractionResult + stored prices → Draft (task B2.2). The money math is code, never the model.

    amount of a line  = qty × rate (paise), the rate from `ledger.commit.line_rate`, the same
                        function the commit uses, so the draft and the stored entry always agree
    balance after     = balance before + credit − payment
    stock change      = shown in the unit of the line ("oil 20 → 18 peti")

Fields this file cannot fill go to `missing` (`pack_size:<product>:<unit>`, `items[i].product_id`,
`price:<product>` for an old product with no stored price).
A stated amount more than 10% away from qty × rate goes to `uncertain`.
The `say` text is empty here; the turn route fills it from `replies`.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Callable

from app.contracts.errors import MissingFieldsError
from app.contracts.models import (
    Customer,
    Draft,
    DraftCustomer,
    DraftLine,
    ExtractionResult,
    Product,
    StockChange,
)
from app.ledger import repo
from app.ledger.commit import line_rate

TOLERANCE_PCT = 10

# The line kind each intent gives its items. A mixed entry is a payment plus goods on credit.
ITEM_KIND = {
    "credit_sale": "credit_sale",
    "mixed": "credit_sale",
    "cash_sale": "cash_sale",
    "restock": "restock",
}
ENTRY_INTENTS = {"payment", "credit_sale", "cash_sale", "mixed", "restock"}


@dataclass
class Stores:
    """Where the builder reads customers and products. Tests pass plain functions."""

    get_customer: Callable[[str], Customer | None] = repo.get_customer
    get_product: Callable[[str], Product | None] = repo.get_product


def new_draft_id() -> str:
    return f"d_{uuid.uuid4().hex[:8]}"


def _add(seq: list[str], value: str) -> None:
    if value not in seq:
        seq.append(value)


def _off_by_more_than(stated: int, computed: int, pct: int = TOLERANCE_PCT) -> bool:
    """Integer-only: |stated − computed| > pct% of computed."""
    return abs(stated - computed) * 100 > pct * computed


def build(
    extraction: ExtractionResult,
    raw_text: str,
    stt_provider: str = "typed",
    *,
    draft_id: str | None = None,
    stores: Stores | None = None,
) -> Draft:
    """Build the draft the confirm card shows. Never writes anything."""
    if extraction.intent not in ENTRY_INTENTS:
        raise ValueError(f"intent {extraction.intent!r} does not make a draft")
    stores = stores or Stores()
    missing = list(extraction.missing)
    uncertain = list(extraction.uncertain)

    # --- customer
    customer: DraftCustomer | None = None
    stored_customer: Customer | None = None
    if extraction.customer and extraction.customer.match_id:
        stored_customer = stores.get_customer(extraction.customer.match_id)
        if stored_customer is None:
            _add(missing, "customer")
        else:
            customer = DraftCustomer(
                id=stored_customer.id, name=stored_customer.name, balance_before_paise=stored_customer.balance_paise
            )

    lines: list[DraftLine] = []

    # --- payment
    pay = extraction.payment
    if extraction.intent in {"payment", "mixed"} and pay and pay.amount_paise:
        lines.append(DraftLine(kind="payment", amount_paise=pay.amount_paise, mode=pay.mode))

    # --- goods
    kind = ITEM_KIND.get(extraction.intent)
    stock_delta: dict[str, int] = {}  # product id → base units
    stock_unit: dict[str, tuple[str, int]] = {}  # product id → (unit shown, base units per unit)
    products: dict[str, Product] = {}
    goods_paise = 0
    if kind:
        for i, item in enumerate(extraction.items):
            if not item.product_id:
                _add(missing, f"items[{i}].product_id")
                continue
            product = products.get(item.product_id) or stores.get_product(item.product_id)
            if product is None:
                _add(missing, f"items[{i}].product_id")
                continue
            products[product.id] = product
            if item.qty is None:
                _add(missing, f"items[{i}].qty")
                continue
            unit = (item.unit or product.unit).strip().lower()
            per_unit = product.pack_units.get(unit)
            if per_unit is None:
                _add(missing, f"pack_size:{product.id}:{unit}")
                continue
            if kind == "restock":
                rate, amount = None, 0
            elif product.price_paise is None:
                _add(missing, f"price:{product.id}")  # no price stored yet: ask, never sell at ₹0
                continue
            else:
                try:
                    rate = line_rate(product, unit)
                except MissingFieldsError:
                    _add(missing, f"pack_size:{product.id}:{unit}")
                    continue
                amount = item.qty * rate
                goods_paise += amount
            mode = (pay.mode if pay and pay.mode else "cash") if kind == "cash_sale" else None
            lines.append(
                DraftLine(kind=kind, amount_paise=amount, mode=mode, product_id=product.id, qty=item.qty,
                          unit=unit, rate_paise=rate)
            )
            sign = 1 if kind == "restock" else -1
            stock_delta[product.id] = stock_delta.get(product.id, 0) + sign * item.qty * per_unit
            stock_unit.setdefault(product.id, (unit, per_unit))

    # --- a stated amount must agree with qty × rate (PLAN.md section 6.3, check 7)
    stated = extraction.stated_total_paise
    if stated is None and extraction.intent == "cash_sale" and pay and pay.amount_paise:
        stated = pay.amount_paise
    if stated is not None and goods_paise and _off_by_more_than(stated, goods_paise):
        _add(uncertain, "amount")

    # --- balance and stock after
    balance_after = None
    if customer is not None:
        credit = sum(line.amount_paise for line in lines if line.kind == "credit_sale")
        paid = sum(line.amount_paise for line in lines if line.kind == "payment")
        balance_after = customer.balance_before_paise + credit - paid

    stock_changes = []
    for pid, delta in stock_delta.items():
        unit, per_unit = stock_unit[pid]
        before = products[pid].stock_base
        stock_changes.append(
            StockChange(product_id=pid, before=before // per_unit, after=(before + delta) // per_unit, unit=unit)
        )

    if kind and not any(line.kind != "payment" for line in lines) and not extraction.items:
        _add(missing, "items")

    return Draft(
        draft_id=draft_id or new_draft_id(),
        intent=extraction.intent,
        customer=customer,
        lines=lines,
        balance_after_paise=balance_after,
        stock_changes=stock_changes,
        missing=missing,
        uncertain=uncertain,
        raw_text=raw_text,
        stt_provider=stt_provider,
        say="",
        parser=extraction.parser,
        language=extraction.language,
    )

