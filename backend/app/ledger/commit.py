"""The atomic commit (PLAN.md sections 5 and 7, work-orders section 5.6). Owned by Person A.

One confirmed draft becomes one ledger entry in one `TransactWriteItems` call:
put the entry, change the customer balance, change the stock of each product, add to the day
totals and put the 60-second dedup item. If one condition fails, nothing is written.

No float here. Money is integer paise, quantity is integer base units (g, ml, pieces).
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo

from botocore.exceptions import ClientError

from app.config import SHOP_ID, get_settings
from app.contracts.errors import (
    AlreadyReversedError,
    ConflictError,
    DuplicateError,
    MissingFieldsError,
    NotConfirmedError,
    NotFoundError,
    NothingToUndoError,
    UndoTooOldError,
)
from app.contracts.models import Customer, Draft, DraftLine, Entry, Product
from app.ledger import repo
from app.providers import router as providers

log = logging.getLogger("khata.commit")

DEDUP_TTL_S = 60
UNDO_WINDOW_S = 5 * 60
COMMITTABLE = {"payment", "credit_sale", "cash_sale", "mixed", "restock"}
SOURCES = {"voice", "typed"}

@dataclass
class _Plan:
    """What one entry changes. Built from the stored prices, never from the browser numbers."""

    items: list[dict] = field(default_factory=list)  # EntryItem, camelCase
    paid_paise: int = 0  # payment lines: money from the customer
    cash_sale_paise: int = 0
    credit_paise: int = 0
    by_mode: dict[str, int] = field(default_factory=lambda: {"cash": 0, "upi": 0})
    mode: str | None = None
    stock_delta: dict[str, int] = field(default_factory=dict)  # product id -> base units
    hash_lines: list[list] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Public
# ---------------------------------------------------------------------------


def commit(draft: Draft, confirm_text: str, source: str, *, now: datetime | None = None) -> Entry:
    """Store a confirmed draft as one entry. Return the stored entry.

    Raises MissingFieldsError, NotConfirmedError, NotFoundError, DuplicateError, ConflictError.
    `now` is for tests only.
    """
    started = time.perf_counter()
    tz = ZoneInfo(get_settings().shop_timezone)
    now = (now or datetime.now(tz)).astimezone(tz).replace(microsecond=0)

    _check_draft(draft, confirm_text, source)
    customer = _load_customer(draft)
    products = _load_products(draft)
    plan = _build_plan(draft, customer, products)

    ts = now.isoformat()
    digest = _hash(customer.id if customer else None, plan.hash_lines, ts[:16])
    entry_item = repo.entry_to_item(
        {
            "id": f"e_{uuid.uuid4().hex[:12]}",
            "ts": ts,
            "type": draft.intent,
            "customerId": customer.id if customer else None,
            "items": plan.items,
            "cashPaise": plan.paid_paise + plan.cash_sale_paise,
            "creditPaise": plan.credit_paise,
            "mode": plan.mode,
            "rawText": draft.raw_text,
            "language": draft.language or _shop_language(),
            "confirmText": confirm_text.strip(),
            "source": source,
            "sttProvider": draft.stt_provider,
            "parser": draft.parser,
            "corrected": draft.corrected,
            "hash": digest,
            "reversesId": None,
            "byMode": dict(plan.by_mode),
        }
    )
    entry = repo.item_to_entry(entry_item)  # validates the entry against the contract before the write

    snapshot = repo.get_draft_snapshot(draft.draft_id) or {}
    _write(entry_item, customer, products, plan, snapshot, digest, now)

    try:
        repo.delete_draft(draft.draft_id)
    except ClientError:
        log.warning("draft delete failed after commit; it expires in 15 minutes")
    _note_commit(draft.draft_id, started)
    return entry


def _note_commit(draft_id: str, started: float) -> None:
    """Record `commit_ms` (A5.1). Only a stored entry has a commit time. Never breaks the commit."""
    try:
        providers.record_commit(draft_id, int((time.perf_counter() - started) * 1000))
    except Exception:  # noqa: BLE001, S110 — the entry is already stored
        pass


# ---------------------------------------------------------------------------
# Checks (PLAN.md section 7)
# ---------------------------------------------------------------------------


def _check_draft(draft: Draft, confirm_text: str, source: str) -> None:
    if draft.intent not in COMMITTABLE:
        raise MissingFieldsError(f"Intent {draft.intent} is not an entry")
    if draft.missing:
        raise MissingFieldsError("Missing fields: " + ", ".join(draft.missing))
    if draft.uncertain:
        raise MissingFieldsError("Uncertain fields: " + ", ".join(draft.uncertain))
    if not draft.lines:
        raise MissingFieldsError("Missing fields: lines")
    if draft.intent == "restock":
        if draft.customer is not None or any(line.kind != "restock" for line in draft.lines):
            raise MissingFieldsError("A restock has only restock lines and no customer")
    elif any(line.kind == "restock" for line in draft.lines):
        raise MissingFieldsError("A restock line needs the restock intent")
    if draft.intent in {"payment", "credit_sale", "mixed"} and draft.customer is None:
        raise MissingFieldsError("Missing fields: customer")
    if not confirm_text or not confirm_text.strip():
        raise NotConfirmedError("The draft has no confirmation")
    if source not in SOURCES:
        raise ValueError(f"source must be one of {sorted(SOURCES)}")


def _load_customer(draft: Draft) -> Customer | None:
    if draft.customer is None:
        return None
    customer = repo.get_customer(draft.customer.id)
    if customer is None:
        raise NotFoundError(f"Customer {draft.customer.id} not found")
    return customer


def _load_products(draft: Draft) -> dict[str, Product]:
    products = {}
    for line in draft.lines:
        if line.kind == "payment":
            continue
        if not line.product_id:
            raise MissingFieldsError("Missing fields: product")
        if line.product_id not in products:
            product = repo.get_product(line.product_id)
            if product is None:
                raise NotFoundError(f"Product {line.product_id} not found")
            products[line.product_id] = product
    return products


# ---------------------------------------------------------------------------
# Amounts — computed again from the stored prices
# ---------------------------------------------------------------------------


def line_rate(product: Product, unit: str) -> int:
    """The price in paise of one `unit` of the product, from the stored price of one sale unit."""
    base = product.pack_units.get(unit)
    sale_base = product.pack_units.get(product.unit)
    if base is None:
        raise MissingFieldsError(f"Missing fields: pack_size ({product.id}, {unit})")
    if unit == product.unit:
        return product.price_paise
    if not sale_base or (product.price_paise * base) % sale_base:
        raise MissingFieldsError(f"Missing fields: rate ({product.id}, {unit})")
    return product.price_paise * base // sale_base


def _build_plan(draft: Draft, customer: Customer | None, products: dict[str, Product]) -> _Plan:
    plan = _Plan()
    for line in draft.lines:
        if line.kind == "payment":
            _add_payment(plan, line, customer)
        else:
            _add_product_line(plan, line, customer, products[line.product_id])
    return plan


def _add_payment(plan: _Plan, line: DraftLine, customer: Customer | None) -> None:
    if customer is None:
        raise MissingFieldsError("Missing fields: customer")
    if line.amount_paise <= 0:
        raise MissingFieldsError("Missing fields: amount")
    mode = line.mode or "cash"
    plan.paid_paise += line.amount_paise
    plan.by_mode[mode] += line.amount_paise
    plan.mode = plan.mode or mode
    plan.hash_lines.append(["payment", None, None, None, line.amount_paise, mode])


def _add_product_line(plan: _Plan, line: DraftLine, customer: Customer | None, product: Product) -> None:
    if not line.qty or not line.unit:
        raise MissingFieldsError("Missing fields: qty" if not line.qty else "Missing fields: unit")
    unit = line.unit.strip().lower()
    if unit not in product.pack_units:
        raise MissingFieldsError(f"Missing fields: pack_size ({product.id}, {unit})")
    base_qty = line.qty * product.pack_units[unit]

    if line.kind == "restock":
        rate = amount = 0
        plan.stock_delta[product.id] = plan.stock_delta.get(product.id, 0) + base_qty
    else:
        rate = line_rate(product, unit)
        amount = line.qty * rate
        plan.stock_delta[product.id] = plan.stock_delta.get(product.id, 0) - base_qty
        if line.kind == "credit_sale":
            if customer is None:
                raise MissingFieldsError("Missing fields: customer")
            plan.credit_paise += amount
        else:  # cash_sale
            mode = line.mode or "cash"
            plan.cash_sale_paise += amount
            plan.by_mode[mode] += amount
            plan.mode = plan.mode or mode

    plan.items.append(
        {
            "kind": line.kind,
            "productId": product.id,
            "qty": line.qty,
            "unit": unit,
            "baseQty": base_qty,
            "ratePaise": rate,
            "amountPaise": amount,
        }
    )
    plan.hash_lines.append([line.kind, product.id, line.qty, unit, amount, line.mode])


def _hash(customer_id: str | None, lines: list[list], minute: str) -> str:
    payload = json.dumps(
        {"shop": SHOP_ID, "customer": customer_id, "lines": lines, "minute": minute},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _shop_language() -> str:
    profile = repo.get_profile() or {}
    return profile.get("language") or "gu-Latn"


# ---------------------------------------------------------------------------
# The transaction
# ---------------------------------------------------------------------------


def _write(
    entry_item: dict,
    customer: Customer | None,
    products: dict[str, Product],
    plan: _Plan,
    snapshot: dict,
    digest: str,
    now: datetime,
) -> None:
    table = get_settings().table_name
    epoch = int(now.timestamp())

    def key(sk: str) -> dict:
        return {"PK": repo.pk(), "SK": sk}

    ops: list[dict] = [
        {
            "Put": {
                "TableName": table,
                "Item": {"PK": repo.pk(), "SK": repo.dedup_sk(digest), "entryId": entry_item["id"], "ttl": epoch + DEDUP_TTL_S},
                "ConditionExpression": "attribute_not_exists(PK) OR #ttl < :now",
                "ExpressionAttributeNames": {"#ttl": "ttl"},
                "ExpressionAttributeValues": {":now": epoch},
            }
        },
        {
            "Put": {
                "TableName": table,
                "Item": entry_item,
                "ConditionExpression": "attribute_not_exists(PK)",
            }
        },
    ]
    dedup_index = 0

    if customer is not None:
        expected = snapshot.get("customerVersion", customer.version)
        ops.append(
            {
                "Update": {
                    "TableName": table,
                    "Key": key(repo.cust_sk(customer.id)),
                    "UpdateExpression": "ADD balancePaise :d, version :one",
                    "ConditionExpression": "version = :v",
                    "ExpressionAttributeValues": {":d": plan.credit_paise - plan.paid_paise, ":one": 1, ":v": expected},
                }
            }
        )

    for product_id, delta in sorted(plan.stock_delta.items()):
        expected = snapshot.get("productVersions", {}).get(product_id, products[product_id].version)
        ops.append(
            {
                "Update": {
                    "TableName": table,
                    "Key": key(repo.prod_sk(product_id)),
                    "UpdateExpression": "ADD stockBase :d, version :one",
                    "ConditionExpression": "version = :v",
                    "ExpressionAttributeValues": {":d": delta, ":one": 1, ":v": expected},
                }
            }
        )

    collected = plan.paid_paise if customer is not None else 0
    ops.append(
        {
            "Update": {
                "TableName": table,
                "Key": key(repo.day_sk(now.date().isoformat())),
                "UpdateExpression": (
                    "SET #date = :date ADD cashPaise :cash, upiPaise :upi, creditGivenPaise :given, "
                    "creditCollectedPaise :collected, txnCount :one, corrections :corr"
                ),
                "ExpressionAttributeNames": {"#date": "date"},
                "ExpressionAttributeValues": {
                    ":date": now.date().isoformat(),
                    ":cash": plan.by_mode["cash"],
                    ":upi": plan.by_mode["upi"],
                    ":given": plan.credit_paise,
                    ":collected": collected,
                    ":one": 1,
                    ":corr": 1 if entry_item["corrected"] else 0,
                },
            }
        }
    )

    # The client of the resource takes plain Python values and serializes them itself.
    client = repo.resource().meta.client
    try:
        client.transact_write_items(TransactItems=ops)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "TransactionCanceledException":
            raise
        codes = [r.get("Code") for r in exc.response.get("CancellationReasons") or []]
        if codes and not set(codes) & CONFLICT_CODES:
            raise  # a validation or other error, not a lost update: do not hide it as a conflict
        if _dedup_failed(codes, dedup_index, digest, epoch):
            raise DuplicateError("Aa entry hamna j save thai chhe") from exc
        raise ConflictError("The customer or the stock changed. Farithi try karo.") from exc


CONFLICT_CODES = {"ConditionalCheckFailed", "TransactionConflict"}


def _dedup_failed(codes: list[str | None], dedup_index: int, digest: str, epoch: int) -> bool:
    if len(codes) > dedup_index:
        return codes[dedup_index] == "ConditionalCheckFailed"
    # No reasons in the response: look at the dedup item itself.
    item = repo.table().get_item(Key={"PK": repo.pk(), "SK": repo.dedup_sk(digest)}, ConsistentRead=True).get("Item")
    return bool(item) and repo._int(item["ttl"]) >= epoch


# ---------------------------------------------------------------------------
# Undo (A4.2) — never delete an entry, write a reversing entry (PLAN.md section 9, rule 4)
# ---------------------------------------------------------------------------


def undo_last(confirm_text: str = "undo", source: str = "typed", *, now: datetime | None = None) -> Entry:
    """Reverse the last entry of the shop with a new entry. Return the reversing entry.

    Refuses with NothingToUndoError, UndoTooOldError (older than 5 minutes) or AlreadyReversedError
    (reversed already, or itself a reversal). Raises ConflictError if the customer or the stock
    changed during the undo. One transaction: the reversing entry, the `reversedBy` mark on the
    original entry, the balance, the stock and the day totals. `now` is for tests only.
    """
    tz = ZoneInfo(get_settings().shop_timezone)
    now = (now or datetime.now(tz)).astimezone(tz).replace(microsecond=0)
    if source not in SOURCES:
        raise ValueError(f"source must be one of {sorted(SOURCES)}")

    original = repo.get_last_entry_item()
    if original is None:
        raise NothingToUndoError("There is no entry to undo")
    if original.get("type") == "reversal" or original.get("reversedBy"):
        raise AlreadyReversedError("The last entry is already reversed")
    age = (now - datetime.fromisoformat(original["ts"])).total_seconds()
    if age > UNDO_WINDOW_S:
        raise UndoTooOldError("The last entry is older than 5 minutes")

    reversal_item = _reversal_item(original, confirm_text, source, now)
    entry = repo.item_to_entry(reversal_item)  # validates against the contract before the write
    _write_reversal(original, reversal_item, now)
    return entry


def _reversal_item(original: dict, confirm_text: str, source: str, now: datetime) -> dict:
    by_mode = repo.item_by_mode(original)
    items = [
        {
            "kind": i["kind"],
            "productId": i["productId"],
            "qty": repo._int(i["qty"]),  # a quantity is never negative; the base units carry the sign
            "unit": i["unit"],
            "baseQty": -repo._int(i["baseQty"]),
            "ratePaise": repo._int(i["ratePaise"]),
            "amountPaise": -repo._int(i["amountPaise"]),
        }
        for i in original.get("items", [])
    ]
    return repo.entry_to_item(
        {
            "id": f"e_{uuid.uuid4().hex[:12]}",
            "ts": now.isoformat(),
            "type": "reversal",
            "customerId": original.get("customerId"),
            "items": items,
            "cashPaise": -repo._int(original.get("cashPaise", 0)),
            "creditPaise": -repo._int(original.get("creditPaise", 0)),
            "mode": original.get("mode"),
            "rawText": original["rawText"],
            "language": original["language"],
            "confirmText": (confirm_text or "").strip() or "undo",
            "source": source,
            "sttProvider": "typed" if source == "typed" else original.get("sttProvider", "typed"),
            "parser": original.get("parser", "rules"),
            "corrected": bool(original.get("corrected", False)),
            "hash": f"undo-{original['id']}",
            "reversesId": original["id"],
            "byMode": {"cash": -by_mode["cash"], "upi": -by_mode["upi"]},
        }
    )


def _write_reversal(original: dict, reversal: dict, now: datetime) -> None:
    table = get_settings().table_name

    def key(sk: str) -> dict:
        return {"PK": repo.pk(), "SK": sk}

    ops: list[dict] = [
        {"Put": {"TableName": table, "Item": reversal, "ConditionExpression": "attribute_not_exists(PK)"}},
        {
            "Update": {
                "TableName": table,
                "Key": key(original["SK"]),
                "UpdateExpression": "SET reversedBy = :id",
                "ConditionExpression": "attribute_exists(PK) AND attribute_not_exists(reversedBy)",
                "ExpressionAttributeValues": {":id": reversal["id"]},
            }
        },
    ]
    mark_index = 1

    customer_id = original.get("customerId")
    collected = 0
    if customer_id:
        customer = repo.get_customer(customer_id)
        if customer is None:
            raise NotFoundError(f"Customer {customer_id} not found")
        cash_sales = sum(repo._int(i["amountPaise"]) for i in original.get("items", []) if i["kind"] == "cash_sale")
        collected = repo._int(original.get("cashPaise", 0)) - cash_sales
        balance_change = repo._int(original.get("creditPaise", 0)) - collected
        ops.append(
            {
                "Update": {
                    "TableName": table,
                    "Key": key(repo.cust_sk(customer_id)),
                    "UpdateExpression": "ADD balancePaise :d, version :one",
                    "ConditionExpression": "version = :v",
                    "ExpressionAttributeValues": {":d": -balance_change, ":one": 1, ":v": customer.version},
                }
            }
        )

    # The original changed the stock by +baseQty (restock) or -baseQty (sale). Undo the opposite.
    stock_delta: dict[str, int] = {}
    for i in original.get("items", []):
        change = repo._int(i["baseQty"]) if i["kind"] == "restock" else -repo._int(i["baseQty"])
        stock_delta[i["productId"]] = stock_delta.get(i["productId"], 0) - change
    for product_id, delta in sorted(stock_delta.items()):
        product = repo.get_product(product_id)
        if product is None:
            raise NotFoundError(f"Product {product_id} not found")
        ops.append(
            {
                "Update": {
                    "TableName": table,
                    "Key": key(repo.prod_sk(product_id)),
                    "UpdateExpression": "ADD stockBase :d, version :one",
                    "ConditionExpression": "version = :v",
                    "ExpressionAttributeValues": {":d": delta, ":one": 1, ":v": product.version},
                }
            }
        )

    # The reversal counts on its own day, like every entry. It cancels one entry of that count.
    by_mode = repo.item_by_mode(reversal)
    ops.append(
        {
            "Update": {
                "TableName": table,
                "Key": key(repo.day_sk(now.date().isoformat())),
                "UpdateExpression": (
                    "SET #date = :date ADD cashPaise :cash, upiPaise :upi, creditGivenPaise :given, "
                    "creditCollectedPaise :collected, txnCount :minus, corrections :corr"
                ),
                "ExpressionAttributeNames": {"#date": "date"},
                "ExpressionAttributeValues": {
                    ":date": now.date().isoformat(),
                    ":cash": by_mode["cash"],
                    ":upi": by_mode["upi"],
                    ":given": -repo._int(original.get("creditPaise", 0)),
                    ":collected": -collected,
                    ":minus": -1,
                    ":corr": -1 if original.get("corrected") else 0,
                },
            }
        }
    )

    client = repo.resource().meta.client
    try:
        client.transact_write_items(TransactItems=ops)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "TransactionCanceledException":
            raise
        codes = [r.get("Code") for r in exc.response.get("CancellationReasons") or []]
        if codes and not set(codes) & CONFLICT_CODES:
            raise
        if len(codes) > mark_index and codes[mark_index] == "ConditionalCheckFailed":
            raise AlreadyReversedError("The last entry is already reversed") from exc
        if not codes:
            fresh = repo.table().get_item(Key=key(original["SK"]), ConsistentRead=True).get("Item") or {}
            if fresh.get("reversedBy"):
                raise AlreadyReversedError("The last entry is already reversed") from exc
        raise ConflictError("The customer or the stock changed. Farithi try karo.") from exc
