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
    NoChangeError,
    NotConfirmedError,
    NotEditableError,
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
    if product.price_paise is None:
        # An old record with no price: never sold at ₹0. The price is set on the Stock page.
        raise MissingFieldsError(f"Missing fields: price ({product.id})")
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
# The transaction — deltas merged per item, one TransactWriteItems
# ---------------------------------------------------------------------------

DAY_COUNTERS = ("cashPaise", "upiPaise", "creditGivenPaise", "creditCollectedPaise", "txnCount", "corrections")


@dataclass
class _Changes:
    """Everything one transaction writes.

    DynamoDB cannot touch one item twice in a transaction, so the balance, stock and day deltas are
    summed per item here and written as one `Update` per key, with one version check each.
    """

    puts: list[dict] = field(default_factory=list)  # Put ops, in order (dedup item first, if any)
    marks: list[dict] = field(default_factory=list)  # Update ops that mark an original entry
    balance: dict[str, int] = field(default_factory=dict)  # customer id -> paise
    stock: dict[str, int] = field(default_factory=dict)  # product id -> base units
    day: dict[str, dict[str, int]] = field(default_factory=dict)  # date -> DAY# counter deltas
    versions: dict[str, int] = field(default_factory=dict)  # SK -> the version the write expects


def _stock_change(line: dict) -> int:
    """How one entry item changes the stock: a restock or an adjustment adds, a sale takes away.

    A reversal keeps the kind and negates `baseQty`, so the same rule undoes the original.
    """
    base = repo._int(line["baseQty"])
    return base if line["kind"] in {"restock", "adjust"} else -base


def _add_entry(changes: _Changes, item: dict) -> None:
    """Add the effect of one entry item (normal, reversal or stock adjustment) to the deltas.

    The same sums as `totals.sum_entry_items`, so the `DAY#` item always equals the entries.
    """
    customer_id = item.get("customerId")
    by_mode = repo.item_by_mode(item)
    collected = 0
    if customer_id:
        cash_sales = sum(repo._int(i["amountPaise"]) for i in item.get("items", []) if i["kind"] == "cash_sale")
        collected = repo._int(item.get("cashPaise", 0)) - cash_sales
        balance = repo._int(item.get("creditPaise", 0)) - collected
        changes.balance[customer_id] = changes.balance.get(customer_id, 0) + balance
    for line in item.get("items", []):
        pid = line["productId"]
        changes.stock[pid] = changes.stock.get(pid, 0) + _stock_change(line)

    sign = -1 if item.get("type") == "reversal" else 1
    day = changes.day.setdefault(item["ts"][:10], dict.fromkeys(DAY_COUNTERS, 0))
    day["cashPaise"] += by_mode["cash"]
    day["upiPaise"] += by_mode["upi"]
    day["creditGivenPaise"] += repo._int(item.get("creditPaise", 0))
    day["creditCollectedPaise"] += collected
    day["txnCount"] += sign
    day["corrections"] += sign if item.get("corrected") else 0


def _put_entry(changes: _Changes, item: dict) -> None:
    table = get_settings().table_name
    changes.puts.append({"Put": {"TableName": table, "Item": item, "ConditionExpression": "attribute_not_exists(PK)"}})
    _add_entry(changes, item)


def _mark_reversed(changes: _Changes, original: dict, reversal_id: str) -> None:
    changes.marks.append(
        {
            "Update": {
                "TableName": get_settings().table_name,
                "Key": {"PK": repo.pk(), "SK": original["SK"]},
                "UpdateExpression": "SET reversedBy = :id",
                "ConditionExpression": "attribute_exists(PK) AND attribute_not_exists(reversedBy)",
                "ExpressionAttributeValues": {":id": reversal_id},
            }
        }
    )


def _transact(
    changes: _Changes,
    *,
    dedup: tuple[str, int] | None = None,
    already_message: str = "The entry is already reversed",
) -> None:
    """Write `changes` in one `TransactWriteItems` call and map a refusal to a domain error.

    `dedup` is (digest, epoch) when the first put is the 60-second dedup item.
    Raises DuplicateError (dedup item), AlreadyReversedError (a mark failed) or ConflictError.
    """
    table = get_settings().table_name

    def key(sk: str) -> dict:
        return {"PK": repo.pk(), "SK": sk}

    ops: list[dict] = [*changes.puts, *changes.marks]
    mark_indexes = range(len(changes.puts), len(changes.puts) + len(changes.marks))

    for customer_id, delta in sorted(changes.balance.items()):
        sk = repo.cust_sk(customer_id)
        ops.append(
            {
                "Update": {
                    "TableName": table,
                    "Key": key(sk),
                    "UpdateExpression": "ADD balancePaise :d, version :one",
                    "ConditionExpression": "version = :v",
                    "ExpressionAttributeValues": {":d": delta, ":one": 1, ":v": changes.versions[sk]},
                }
            }
        )
    for product_id, delta in sorted(changes.stock.items()):
        sk = repo.prod_sk(product_id)
        ops.append(
            {
                "Update": {
                    "TableName": table,
                    "Key": key(sk),
                    "UpdateExpression": "ADD stockBase :d, version :one",
                    "ConditionExpression": "version = :v",
                    "ExpressionAttributeValues": {":d": delta, ":one": 1, ":v": changes.versions[sk]},
                }
            }
        )
    for date, counters in sorted(changes.day.items()):
        ops.append(
            {
                "Update": {
                    "TableName": table,
                    "Key": key(repo.day_sk(date)),
                    "UpdateExpression": (
                        "SET #date = :date ADD cashPaise :cash, upiPaise :upi, creditGivenPaise :given, "
                        "creditCollectedPaise :collected, txnCount :txn, corrections :corr"
                    ),
                    "ExpressionAttributeNames": {"#date": "date"},
                    "ExpressionAttributeValues": {
                        ":date": date,
                        ":cash": counters["cashPaise"],
                        ":upi": counters["upiPaise"],
                        ":given": counters["creditGivenPaise"],
                        ":collected": counters["creditCollectedPaise"],
                        ":txn": counters["txnCount"],
                        ":corr": counters["corrections"],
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
        if dedup is not None and _dedup_failed(codes, 0, *dedup):
            raise DuplicateError("Aa entry hamna j save thai chhe") from exc
        if changes.marks:
            if any(len(codes) > i and codes[i] == "ConditionalCheckFailed" for i in mark_indexes):
                raise AlreadyReversedError(already_message) from exc
            if not codes:
                for mark in changes.marks:
                    fresh = repo.table().get_item(Key=mark["Update"]["Key"], ConsistentRead=True).get("Item") or {}
                    if fresh.get("reversedBy"):
                        raise AlreadyReversedError(already_message) from exc
        raise ConflictError("The customer or the stock changed. Farithi try karo.") from exc


CONFLICT_CODES = {"ConditionalCheckFailed", "TransactionConflict"}


def _dedup_failed(codes: list[str | None], dedup_index: int, digest: str, epoch: int) -> bool:
    if len(codes) > dedup_index:
        return codes[dedup_index] == "ConditionalCheckFailed"
    # No reasons in the response: look at the dedup item itself.
    item = repo.table().get_item(Key={"PK": repo.pk(), "SK": repo.dedup_sk(digest)}, ConsistentRead=True).get("Item")
    return bool(item) and repo._int(item["ttl"]) >= epoch


def _write(
    entry_item: dict,
    customer: Customer | None,
    products: dict[str, Product],
    plan: _Plan,
    snapshot: dict,
    digest: str,
    now: datetime,
) -> None:
    """The commit transaction: the dedup item, the entry, the balance, the stock and the day totals."""
    changes = _Changes()
    epoch = int(now.timestamp())
    changes.puts.append(
        {
            "Put": {
                "TableName": get_settings().table_name,
                "Item": {"PK": repo.pk(), "SK": repo.dedup_sk(digest), "entryId": entry_item["id"], "ttl": epoch + DEDUP_TTL_S},
                "ConditionExpression": "attribute_not_exists(PK) OR #ttl < :now",
                "ExpressionAttributeNames": {"#ttl": "ttl"},
                "ExpressionAttributeValues": {":now": epoch},
            }
        }
    )
    _put_entry(changes, entry_item)
    if customer is not None:
        changes.versions[repo.cust_sk(customer.id)] = snapshot.get("customerVersion", customer.version)
    for product_id in plan.stock_delta:
        expected = snapshot.get("productVersions", {}).get(product_id, products[product_id].version)
        changes.versions[repo.prod_sk(product_id)] = expected
    _transact(changes, dedup=(digest, epoch))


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
    now = _now(now)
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


def _now(now: datetime | None) -> datetime:
    tz = ZoneInfo(get_settings().shop_timezone)
    return (now or datetime.now(tz)).astimezone(tz).replace(microsecond=0)


def _new_id() -> str:
    return f"e_{uuid.uuid4().hex[:12]}"


def _reversal_item(
    original: dict, confirm_text: str, source: str, now: datetime, *, kind: str = "undo", entry_id: str | None = None
) -> dict:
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
            "id": entry_id or _new_id(),
            "ts": now.isoformat(),
            "type": "reversal",
            "customerId": original.get("customerId"),
            "items": items,
            "cashPaise": -repo._int(original.get("cashPaise", 0)),
            "creditPaise": -repo._int(original.get("creditPaise", 0)),
            "mode": original.get("mode"),
            "rawText": original["rawText"],
            "language": original["language"],
            "confirmText": (confirm_text or "").strip() or kind,
            "source": source,
            "sttProvider": "typed" if source == "typed" else original.get("sttProvider", "typed"),
            "parser": original.get("parser", "rules"),
            "corrected": bool(original.get("corrected", False)),
            "hash": f"{kind}-{original['id']}",
            "reversesId": original["id"],
            "byMode": {"cash": -by_mode["cash"], "upi": -by_mode["upi"]},
        }
    )


def _expect_current(changes: _Changes) -> None:
    """Fill the expected version of each customer and product in `changes` that has none, from a read now."""
    for customer_id in changes.balance:
        sk = repo.cust_sk(customer_id)
        if sk not in changes.versions:
            customer = repo.get_customer(customer_id)
            if customer is None:
                raise NotFoundError(f"Customer {customer_id} not found")
            changes.versions[sk] = customer.version
    for product_id in changes.stock:
        sk = repo.prod_sk(product_id)
        if sk not in changes.versions:
            product = repo.get_product(product_id)
            if product is None:
                raise NotFoundError(f"Product {product_id} not found")
            changes.versions[sk] = product.version


def _write_reversal(original: dict, reversal: dict, now: datetime) -> None:
    """The undo transaction: the reversing entry, the mark on the original, balance, stock, day totals.

    The reversal counts on its own day, like every entry. It cancels one entry of that count.
    """
    changes = _Changes()
    _put_entry(changes, reversal)
    _mark_reversed(changes, original, reversal["id"])
    _expect_current(changes)
    _transact(changes, already_message="The last entry is already reversed")


# ---------------------------------------------------------------------------
# Edit a saved entry — cancel it and save a corrected copy, in one transaction
# ---------------------------------------------------------------------------


def correct_draft(draft: Draft, confirm_text: str, source: str, *, now: datetime | None = None) -> Entry:
    """Store an edit draft (`draft.replaces_id` set): find the entry it replaces, then `correct`."""
    if not draft.replaces_id:
        raise ValueError("the draft does not replace an entry")
    sk = repo.get_draft_replaces_sk(draft.draft_id)
    original = repo.get_entry_item_by_sk(sk) if sk else None
    if original is None or original.get("id") != draft.replaces_id:
        original = repo.find_entry_item(draft.replaces_id)
    if original is None:
        raise NotFoundError(f"Entry {draft.replaces_id} not found")
    return correct(draft, original, confirm_text, source, now=now)


def check_editable(original: dict) -> None:
    """Refuse a reversal, an entry that is already undone or replaced, and a stock adjustment."""
    if original.get("type") == "reversal" or original.get("reversedBy"):
        raise AlreadyReversedError("The entry is already changed or undone")
    if original.get("type") not in COMMITTABLE:
        raise NotEditableError(f"An entry of type {original.get('type')} cannot be edited")


def correct(
    draft: Draft, original_item: dict, confirm_text: str, source: str, *, now: datetime | None = None
) -> Entry:
    """Replace a saved entry with the confirmed draft. Return the new (corrected) entry.

    One transaction: a reversal of the original (hash `edit-<id>`), the `reversedBy` mark on the
    original, the new entry (`replacesId`, `corrected`), and the merged balance, stock and day
    deltas. Both new entries are dated now, so the deltas go to today's `DAY#` item (the same rule
    as undo): `txnCount` nets 0 and `corrections` nets +1 (0 if the original was already corrected,
    since its reversal takes its correction away). No time limit.

    Raises AlreadyReversedError (a reversal, or already undone or replaced), NotEditableError,
    MissingFieldsError, NotConfirmedError, NotFoundError and ConflictError. No dedup item: the mark
    on the original already stops a second save of the same edit.
    """
    started = time.perf_counter()
    now = _now(now)
    check_editable(original_item)
    if draft.replaces_id and draft.replaces_id != original_item["id"]:
        raise ValueError("the draft replaces another entry")
    _check_draft(draft, confirm_text, source)
    customer = _load_customer(draft)
    products = _load_products(draft)
    plan = _build_plan(draft, customer, products)

    # The new entry sorts after its reversal (same ts), so it is "the last entry" for undo.
    reversal_id, new_id = sorted([_new_id(), _new_id()])
    ts = now.isoformat()
    new_item = repo.entry_to_item(
        {
            "id": new_id,
            "ts": ts,
            "type": draft.intent,
            "customerId": customer.id if customer else None,
            "items": plan.items,
            "cashPaise": plan.paid_paise + plan.cash_sale_paise,
            "creditPaise": plan.credit_paise,
            "mode": plan.mode,
            "rawText": draft.raw_text,
            "language": draft.language or original_item.get("language") or _shop_language(),
            "confirmText": confirm_text.strip(),
            "source": source,
            "sttProvider": draft.stt_provider,
            "parser": draft.parser,
            "corrected": True,
            "hash": _hash(customer.id if customer else None, plan.hash_lines, ts[:16]),
            "reversesId": None,
            "replacesId": original_item["id"],
            "byMode": dict(plan.by_mode),
        }
    )
    reversal_item = _reversal_item(original_item, confirm_text, source, now, kind="edit", entry_id=reversal_id)
    entry = repo.item_to_entry(new_item)  # validates both against the contract before the write
    repo.item_to_entry(reversal_item)

    changes = _Changes()
    _put_entry(changes, reversal_item)
    _put_entry(changes, new_item)
    _mark_reversed(changes, original_item, reversal_id)
    snapshot = repo.get_draft_snapshot(draft.draft_id) or {}
    if customer is not None:
        changes.versions[repo.cust_sk(customer.id)] = snapshot.get("customerVersion", customer.version)
    for product_id, product in products.items():
        changes.versions[repo.prod_sk(product_id)] = snapshot.get("productVersions", {}).get(product_id, product.version)
    _expect_current(changes)  # the original's customer and products that the draft no longer has
    _transact(changes, already_message="The entry is already changed or undone")

    try:
        repo.delete_draft(draft.draft_id)
    except ClientError:
        log.warning("draft delete failed after correction; it expires in 15 minutes")
    _note_commit(draft.draft_id, started)
    return entry


# ---------------------------------------------------------------------------
# Set a stock count by hand — a `stock_adjust` entry with the difference
# ---------------------------------------------------------------------------


def set_stock(product_id: str, qty: int, unit: str | None = None, *, now: datetime | None = None) -> Entry:
    """Set the stock of a product to `qty` of `unit` (default: its sale unit). Return the entry.

    Writes a `stock_adjust` entry (no customer, no money, one `adjust` item whose `baseQty` is the
    signed change), the stock change and +1 entry on today's `DAY#` item, in one version-checked
    transaction. Raises NotFoundError, MissingFieldsError (unknown unit), NoChangeError (the stock is
    already that count: nothing is written), ValueError (bad qty) and ConflictError.
    """
    now = _now(now)
    if isinstance(qty, bool) or not isinstance(qty, int) or qty < 0:
        raise ValueError("qty must be a whole number, 0 or more")
    product = repo.get_product(product_id)
    if product is None:
        raise NotFoundError(f"Product {product_id} not found")
    unit = (unit or product.unit).strip().lower()
    per_unit = product.pack_units.get(unit)
    if not per_unit:
        raise MissingFieldsError(f"Missing fields: pack_size ({product.id}, {unit})")
    delta = qty * per_unit - product.stock_base
    if delta == 0:
        raise NoChangeError("The stock is already this count")

    entry_id = _new_id()
    item = repo.entry_to_item(
        {
            "id": entry_id,
            "ts": now.isoformat(),
            "type": "stock_adjust",
            "customerId": None,
            "items": [
                {
                    "kind": "adjust",
                    "productId": product.id,
                    "qty": qty,
                    "unit": unit,
                    "baseQty": delta,
                    "ratePaise": 0,
                    "amountPaise": 0,
                }
            ],
            "cashPaise": 0,
            "creditPaise": 0,
            "mode": None,
            "rawText": f"Stock set: {product.name} {qty} {unit}",
            "language": _shop_language(),
            "confirmText": "set",
            "source": "typed",
            "sttProvider": "typed",
            "parser": "rules",
            "corrected": False,
            "hash": f"stock-{entry_id}",
            "reversesId": None,
            "byMode": {"cash": 0, "upi": 0},
        }
    )
    entry = repo.item_to_entry(item)
    changes = _Changes()
    _put_entry(changes, item)
    changes.versions[repo.prod_sk(product.id)] = product.version
    _transact(changes)
    return entry
