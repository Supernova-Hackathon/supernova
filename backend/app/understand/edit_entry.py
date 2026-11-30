"""Edit a saved entry: entry → extraction → draft (the same confirm card and chips as a new entry).

    extraction_from_entry  the stored entry as the ExtractionResult the parser would have made
    without_original       the draft's preview numbers with the original entry's effect taken out,
                           so "balance after" and "stock before → after" show the corrected result

The ledger (`commit.correct`) does the real write: a reversal of the original plus the new entry,
in one transaction. No money math here beyond taking the stored effect out of the preview.
"""

from __future__ import annotations

from app.contracts.models import (
    Draft,
    ExtractedCustomer,
    ExtractedItem,
    ExtractedPayment,
    ExtractionResult,
    StockChange,
)
from app.ledger import repo

FULL = 1.0  # the values come from the stored entry: nothing is uncertain


def extraction_from_entry(item: dict) -> ExtractionResult:
    """The working extraction of a stored entry: customer, items and payment, all certain."""
    intent = item["type"]
    customer = None
    if item.get("customerId"):
        stored = repo.get_customer(item["customerId"])
        name = stored.name if stored else item["customerId"]
        customer = ExtractedCustomer(text=name, match_id=item["customerId"], candidates=[item["customerId"]],
                                     confidence=FULL)

    lines = item.get("items", [])
    cash_sales = sum(repo._int(i["amountPaise"]) for i in lines if i["kind"] == "cash_sale")
    payment = None
    if intent in {"payment", "mixed"}:
        paid = repo._int(item.get("cashPaise", 0)) - cash_sales
        payment = ExtractedPayment(amount_paise=paid, mode=item.get("mode") or "cash", confidence=FULL)
    elif intent == "cash_sale":
        payment = ExtractedPayment(mode=item.get("mode") or "cash", confidence=FULL)  # the mode only

    items = []
    for line in lines:
        if line["kind"] == "payment":
            continue
        product = repo.get_product(line["productId"])
        items.append(
            ExtractedItem(
                text=product.name if product else line["productId"],
                product_id=line["productId"],
                qty=repo._int(line["qty"]),
                unit=line["unit"],
                confidence=FULL,
            )
        )
    return ExtractionResult(
        intent=intent,
        customer=customer,
        payment=payment,
        items=items,
        language=item.get("language") or "gu-Latn",
        parser=item.get("parser") or "rules",
    )


def _balance_effect(item: dict) -> int:
    """How much the entry raised its customer's balance (credit given minus money collected)."""
    cash_sales = sum(repo._int(i["amountPaise"]) for i in item.get("items", []) if i["kind"] == "cash_sale")
    collected = repo._int(item.get("cashPaise", 0)) - cash_sales
    return repo._int(item.get("creditPaise", 0)) - collected


def _stock_effect(item: dict) -> dict[str, int]:
    """How much the entry changed each product's stock, in base units."""
    effect: dict[str, int] = {}
    for line in item.get("items", []):
        base = repo._int(line["baseQty"])
        change = base if line["kind"] in {"restock", "adjust"} else -base
        effect[line["productId"]] = effect.get(line["productId"], 0) + change
    return effect


def without_original(draft: Draft, original: dict | None) -> Draft:
    """The draft with the original entry's effect taken out of its preview numbers.

    The customer's balance before (and after) drops the original's effect when the customer is the
    same. Each stock change starts from the stock as if the original had never been saved.
    """
    if original is None:
        return draft
    update: dict = {"replaces_id": original["id"]}

    if draft.customer is not None and draft.customer.id == original.get("customerId"):
        effect = _balance_effect(original)
        update["customer"] = draft.customer.model_copy(
            update={"balance_before_paise": draft.customer.balance_before_paise - effect}
        )
        if draft.balance_after_paise is not None:
            update["balance_after_paise"] = draft.balance_after_paise - effect

    stock_effect = _stock_effect(original)
    if draft.stock_changes and stock_effect:
        new_delta: dict[str, int] = {}
        products = {}
        for line in draft.lines:
            if not line.product_id or not line.qty or not line.unit:
                continue
            product = products.get(line.product_id) or repo.get_product(line.product_id)
            if product is None or line.unit not in product.pack_units:
                continue
            products[product.id] = product
            sign = 1 if line.kind == "restock" else -1
            new_delta[product.id] = new_delta.get(product.id, 0) + sign * line.qty * product.pack_units[line.unit]
        changes = []
        for change in draft.stock_changes:
            product = products.get(change.product_id)
            per_unit = product.pack_units.get(change.unit) if product else None
            if change.product_id not in stock_effect or not per_unit:
                changes.append(change)
                continue
            before = product.stock_base - stock_effect[change.product_id]
            after = before + new_delta.get(change.product_id, 0)
            changes.append(
                StockChange(product_id=change.product_id, before=before // per_unit, after=after // per_unit,
                            unit=change.unit)
            )
        update["stock_changes"] = changes
    return draft.model_copy(update=update)
