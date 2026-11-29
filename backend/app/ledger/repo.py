"""Single-table DynamoDB access (PLAN.md section 5). No language code here. No float here.

Item attributes use camelCase. Contract models use snake_case. This module converts between them.
"""

from __future__ import annotations

import time
from decimal import Decimal
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from app.config import SHOP_ID, get_settings
from app.contracts.errors import ConflictError, NotFoundError
from app.contracts.models import Customer, Draft, Entry, EntryItem, Product
from app.providers import router as providers

DRAFT_TTL_S = 15 * 60

_resource = None


# ---------------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------------


def resource():
    global _resource
    if _resource is None:
        s = get_settings()
        _resource = boto3.resource(
            "dynamodb",
            endpoint_url=s.dynamodb_endpoint,
            region_name=s.aws_region,
            aws_access_key_id=s.aws_access_key_id,
            aws_secret_access_key=s.aws_secret_access_key,
        )
    return _resource


def set_resource(res) -> None:
    """Replace the connection. Tests use this with moto."""
    global _resource
    _resource = res


def table():
    return resource().Table(get_settings().table_name)


# ---------------------------------------------------------------------------
# Keys
# ---------------------------------------------------------------------------


def pk() -> str:
    return f"SHOP#{SHOP_ID}"


def cust_sk(customer_id: str) -> str:
    return f"CUST#{customer_id}"


def prod_sk(product_id: str) -> str:
    return f"PROD#{product_id}"


def txn_sk(ts_iso: str, entry_id: str) -> str:
    return f"TXN#{ts_iso}#{entry_id}"


def draft_sk(draft_id: str) -> str:
    return f"DRAFT#{draft_id}"


def day_sk(date: str) -> str:
    return f"DAY#{date}"


def dedup_sk(digest: str) -> str:
    return f"DEDUP#{digest}"


PROFILE_SK = "PROFILE"


# ---------------------------------------------------------------------------
# Conversion
# ---------------------------------------------------------------------------


def _int(value: Any) -> int:
    # DynamoDB returns Decimal. Money and quantity are always whole numbers.
    if isinstance(value, Decimal):
        if value != value.to_integral_value():
            raise ValueError(f"non-integer number in ledger item: {value}")
        return int(value)
    return int(value)


def customer_to_item(c: dict) -> dict:
    return {
        "PK": pk(),
        "SK": cust_sk(c["id"]),
        "id": c["id"],
        "name": c["name"],
        "aliases": c.get("aliases", []),
        "phone": c.get("phone"),
        "balancePaise": c["balancePaise"],
        "version": c.get("version", 0),
    }


def item_to_customer(item: dict) -> Customer:
    return Customer(
        id=item["id"],
        name=item["name"],
        aliases=list(item.get("aliases", [])),
        phone=item.get("phone"),
        balance_paise=_int(item["balancePaise"]),
        version=_int(item.get("version", 0)),
    )


def product_to_item(p: dict) -> dict:
    return {
        "PK": pk(),
        "SK": prod_sk(p["id"]),
        "id": p["id"],
        "name": p["name"],
        "aliases": p.get("aliases", []),
        "unit": p["unit"],
        "baseUnit": p["baseUnit"],
        "packUnits": p.get("packUnits", {}),
        "pricePaise": p["pricePaise"],
        "stockBase": p["stockBase"],
        "lowStockAt": p["lowStockAt"],
        "version": p.get("version", 0),
    }


def item_to_product(item: dict) -> Product:
    stock = _int(item["stockBase"])
    low_at = _int(item["lowStockAt"])
    return Product(
        id=item["id"],
        name=item["name"],
        aliases=list(item.get("aliases", [])),
        unit=item["unit"],
        base_unit=item["baseUnit"],
        pack_units={k: _int(v) for k, v in item.get("packUnits", {}).items()},
        price_paise=_int(item["pricePaise"]),
        stock_base=stock,
        low_stock_at=low_at,
        low=stock <= low_at,
        version=_int(item.get("version", 0)),
    )


def entry_to_item(e: dict) -> dict:
    item = {
        "PK": pk(),
        "SK": txn_sk(e["ts"], e["id"]),
        "id": e["id"],
        "ts": e["ts"],
        "type": e["type"],
        "customerId": e.get("customerId"),
        "items": e.get("items", []),
        "cashPaise": e.get("cashPaise", 0),
        "creditPaise": e.get("creditPaise", 0),
        "mode": e.get("mode"),
        "rawText": e["rawText"],
        "language": e.get("language", "gu-Latn"),
        "confirmText": e.get("confirmText", "haan"),
        "source": e.get("source", "typed"),
        "sttProvider": e.get("sttProvider", "typed"),
        "parser": e.get("parser", "rules"),
        "corrected": e.get("corrected", False),
        "hash": e.get("hash", f"seed-{e['id']}"),
        "reversesId": e.get("reversesId"),
    }
    if e.get("byMode") is not None:
        # The money received per mode. Not in the Entry contract: the day totals and undo use it.
        item["byMode"] = {"cash": e["byMode"].get("cash", 0), "upi": e["byMode"].get("upi", 0)}
    if e.get("customerId"):
        item["GSI1PK"] = cust_sk(e["customerId"])
        item["GSI1SK"] = f"TXN#{e['ts']}"
    return item


def item_to_entry(item: dict) -> Entry:
    return Entry(
        id=item["id"],
        ts=item["ts"],
        type=item["type"],
        customer_id=item.get("customerId"),
        items=[
            EntryItem(
                kind=i["kind"],
                product_id=i["productId"],
                qty=_int(i["qty"]),
                unit=i["unit"],
                base_qty=_int(i["baseQty"]),
                rate_paise=_int(i["ratePaise"]),
                amount_paise=_int(i["amountPaise"]),
            )
            for i in item.get("items", [])
        ],
        cash_paise=_int(item.get("cashPaise", 0)),
        credit_paise=_int(item.get("creditPaise", 0)),
        mode=item.get("mode"),
        raw_text=item["rawText"],
        language=item["language"],
        confirm_text=item["confirmText"],
        source=item["source"],
        stt_provider=item["sttProvider"],
        parser=item["parser"],
        corrected=bool(item.get("corrected", False)),
        hash=item["hash"],
        reverses_id=item.get("reversesId"),
    )


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------


def _query_prefix(prefix: str) -> list[dict]:
    items, kwargs = [], {"KeyConditionExpression": Key("PK").eq(pk()) & Key("SK").begins_with(prefix)}
    while True:
        page = table().query(**kwargs)
        items.extend(page["Items"])
        if "LastEvaluatedKey" not in page:
            return items
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def get_profile() -> dict | None:
    return table().get_item(Key={"PK": pk(), "SK": PROFILE_SK}).get("Item")


def get_customer(customer_id: str) -> Customer | None:
    item = table().get_item(Key={"PK": pk(), "SK": cust_sk(customer_id)}).get("Item")
    return item_to_customer(item) if item else None


def list_customers() -> list[Customer]:
    return [item_to_customer(i) for i in _query_prefix("CUST#")]


def get_product(product_id: str) -> Product | None:
    item = table().get_item(Key={"PK": pk(), "SK": prod_sk(product_id)}).get("Item")
    return item_to_product(item) if item else None


def list_products() -> list[Product]:
    return [item_to_product(i) for i in _query_prefix("PROD#")]


def item_by_mode(item: dict) -> dict[str, int]:
    """The money received in one entry item, per mode: {"cash": paise, "upi": paise}.

    Entries written before `byMode` existed (the seed) have all their money in `mode`.
    """
    if item.get("byMode") is not None:
        return {"cash": _int(item["byMode"].get("cash", 0)), "upi": _int(item["byMode"].get("upi", 0))}
    split = {"cash": 0, "upi": 0}
    split[item.get("mode") or "cash"] += _int(item.get("cashPaise", 0))
    return split


def list_day_entry_items(date: str) -> list[dict]:
    """The raw entry items of one shop day (`YYYY-MM-DD` in the shop time zone), newest first.

    The sort key starts with the timestamp in the shop time zone, so a prefix query finds the day.
    """
    return sorted(_query_prefix(f"TXN#{date}"), key=lambda i: i["SK"], reverse=True)


def get_last_entry_item() -> dict | None:
    """The newest entry item of the shop, or None."""
    page = table().query(
        KeyConditionExpression=Key("PK").eq(pk()) & Key("SK").begins_with("TXN#"),
        ScanIndexForward=False,
        Limit=1,
        ConsistentRead=True,
    )
    return page["Items"][0] if page["Items"] else None


def get_day_item(date: str) -> dict | None:
    return table().get_item(Key={"PK": pk(), "SK": day_sk(date)}, ConsistentRead=True).get("Item")


def list_customer_entries(customer_id: str, limit: int = 100) -> list[Entry]:
    """The history of one customer from GSI1, newest first."""
    page = table().query(
        IndexName="GSI1",
        KeyConditionExpression=Key("GSI1PK").eq(cust_sk(customer_id)),
        ScanIndexForward=False,
        Limit=limit,
    )
    return [item_to_entry(i) for i in page["Items"]]


# ---------------------------------------------------------------------------
# Drafts
# ---------------------------------------------------------------------------


def _draft_product_ids(draft: Draft) -> list[str]:
    return sorted({line.product_id for line in draft.lines if line.product_id})


def _current_versions(draft: Draft, keep: dict | None = None) -> dict:
    """The versions the commit checks. Entries in `keep` stay as they are (the first snapshot wins)."""
    keep = keep or {}
    snapshot: dict = {"productVersions": dict(keep.get("productVersions", {}))}
    if "customerVersion" in keep:
        snapshot["customerVersion"] = keep["customerVersion"]
    elif draft.customer is not None:
        customer = get_customer(draft.customer.id)
        if customer is not None:
            snapshot["customerVersion"] = customer.version
    for product_id in _draft_product_ids(draft):
        if product_id not in snapshot["productVersions"]:
            product = get_product(product_id)
            if product is not None:
                snapshot["productVersions"][product_id] = product.version
    return snapshot


def _draft_item(draft: Draft, raw_text: str | None, stt_provider: str | None, snapshot: dict) -> dict:
    now = int(time.time())
    item = {
        "PK": pk(),
        "SK": draft_sk(draft.draft_id),
        "draftJson": draft.model_dump_json(),
        "rawText": raw_text if raw_text is not None else draft.raw_text,
        "sttProvider": stt_provider or draft.stt_provider,
        "productVersions": snapshot["productVersions"],
        "updatedAt": now,
        "ttl": now + DRAFT_TTL_S,
    }
    if "customerVersion" in snapshot:
        item["customerVersion"] = snapshot["customerVersion"]
    return item


def put_draft(draft: Draft, raw_text: str | None = None, stt_provider: str | None = None) -> None:
    """Store a draft for 15 minutes. The draft JSON is a string, so no float reaches DynamoDB.

    The item also keeps the versions of the customer and the products at this moment. The commit
    refuses if one of them changed after the draft (no lost update).
    """
    table().put_item(Item=_draft_item(draft, raw_text, stt_provider, _current_versions(draft)))
    _note_parse(draft, stt_provider)


def _note_parse(draft: Draft, stt_provider: str | None = None) -> None:
    """Record `parse_ms` (A5.1) when the draft is saved inside a parse request. Never breaks the save."""
    try:
        ms = providers.parse_elapsed_ms()
        if ms is not None:
            providers.record_parse(draft.draft_id, ms, stt_provider or draft.stt_provider)
    except Exception:  # noqa: BLE001, S110 — the log is a debug aid; the draft is already stored
        pass


def update_draft(draft: Draft) -> None:
    """Store a changed draft under the same id with a new 15-minute `ttl`.

    The first version snapshot stays. A product that the change adds gets its current version.
    """
    item = _get_draft_item(draft.draft_id)
    if item is None:
        put_draft(draft)
        return
    snapshot = _current_versions(draft, keep=item)
    table().put_item(Item=_draft_item(draft, item.get("rawText"), item.get("sttProvider"), snapshot))
    _note_parse(draft, item.get("sttProvider"))


def _get_draft_item(draft_id: str) -> dict | None:
    """The raw draft item, or None if it does not exist or is expired.

    DynamoDB Local does not delete TTL items, so this function checks `ttl`.
    """
    item = table().get_item(Key={"PK": pk(), "SK": draft_sk(draft_id)}, ConsistentRead=True).get("Item")
    if not item or _int(item["ttl"]) < int(time.time()):
        return None
    return item


def get_draft(draft_id: str) -> Draft | None:
    """Return the draft, or None if it does not exist or is expired."""
    item = _get_draft_item(draft_id)
    return Draft.model_validate_json(item["draftJson"]) if item else None


def get_draft_snapshot(draft_id: str) -> dict | None:
    """The versions stored with the draft: {"customerVersion": int?, "productVersions": {id: int}}."""
    item = _get_draft_item(draft_id)
    if item is None:
        return None
    snapshot: dict = {"productVersions": {k: _int(v) for k, v in item.get("productVersions", {}).items()}}
    if "customerVersion" in item:
        snapshot["customerVersion"] = _int(item["customerVersion"])
    return snapshot


def delete_draft(draft_id: str) -> None:
    table().delete_item(Key={"PK": pk(), "SK": draft_sk(draft_id)})


# ---------------------------------------------------------------------------
# Customers
# ---------------------------------------------------------------------------


def create_customer(customer_id: str, name: str, aliases: list[str] | None = None) -> Customer:
    """Add a new customer with a zero balance (B3.1: after the shopkeeper's own yes).

    Refuses with ConflictError if the id exists. No entry is written: a new customer owes nothing.
    """
    item = customer_to_item({"id": customer_id, "name": name, "aliases": aliases or [], "balancePaise": 0})
    try:
        table().put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise ConflictError(f"Customer {customer_id} exists") from exc
        raise
    return item_to_customer(item)


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------


def save_pack_size(product_id: str, unit: str, base_units: int) -> Product:
    """Store how many base units (g, ml, pieces) one `unit` of a product holds, e.g. 1 bori = 25000 g.

    The version does not change: a pack size changes no stock and no balance.
    """
    if isinstance(base_units, bool) or not isinstance(base_units, int) or base_units <= 0:
        raise ValueError("base_units must be a positive integer")
    unit = unit.strip().lower()
    if not unit:
        raise ValueError("unit must not be empty")
    try:
        res = table().update_item(
            Key={"PK": pk(), "SK": prod_sk(product_id)},
            UpdateExpression="SET packUnits.#u = :b",
            ConditionExpression="attribute_exists(PK)",
            ExpressionAttributeNames={"#u": unit},
            ExpressionAttributeValues={":b": base_units},
            ReturnValues="ALL_NEW",
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise NotFoundError(f"Product {product_id} not found") from exc
        raise
    return item_to_product(res["Attributes"])
