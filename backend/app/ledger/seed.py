"""Create the table and seed the demo shop on the first start. Safe to call on each start."""

from __future__ import annotations

import json
import logging
import secrets
import time
from pathlib import Path

from botocore.exceptions import BotoCoreError, ClientError

from app.config import DB_WAIT_S, get_settings
from app.contracts.errors import StorageUnavailableError
from app.ledger import repo

log = logging.getLogger("khata.seed")

SEED_FILE = Path(__file__).resolve().parents[1] / "fixtures" / "seed.json"


def wait_for_db(timeout_s: float = DB_WAIT_S) -> None:
    deadline = time.monotonic() + timeout_s
    while True:
        try:
            repo.resource().meta.client.list_tables(Limit=1)
            return
        except (BotoCoreError, ClientError) as exc:
            if time.monotonic() >= deadline:
                log.error("DynamoDB is not reachable after %ss: %s", timeout_s, type(exc).__name__)
                raise StorageUnavailableError("DynamoDB Local is not reachable") from exc
            time.sleep(1)


def create_table_if_missing() -> bool:
    client = repo.resource().meta.client
    name = get_settings().table_name
    if name in client.list_tables()["TableNames"]:
        return False
    client.create_table(
        TableName=name,
        BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[
            {"AttributeName": a, "AttributeType": "S"} for a in ("PK", "SK", "GSI1PK", "GSI1SK")
        ],
        KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "GSI1",
                "KeySchema": [
                    {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                    {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
    )
    client.get_waiter("table_exists").wait(TableName=name)
    log.info("created table %s", name)
    return True


def seed_if_empty() -> bool:
    if repo.get_profile() is not None:
        return False
    data = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    table = repo.table()
    with table.batch_writer() as batch:
        for c in data["customers"]:
            batch.put_item(Item=repo.customer_to_item(c))
        for p in data["products"]:
            batch.put_item(Item=repo.product_to_item(p))
        for e in data["entries"]:
            batch.put_item(Item=repo.entry_to_item(e))
    # PROFILE goes last. If the seed stops halfway, the next start seeds again (puts are idempotent).
    table.put_item(
        Item={"PK": repo.pk(), "SK": repo.PROFILE_SK, **data["profile"], "shareSecret": secrets.token_urlsafe(32)}
    )
    log.info("seeded demo shop: %d customers, %d products", len(data["customers"]), len(data["products"]))
    return True


def ensure_ready() -> None:
    wait_for_db()
    create_table_if_missing()
    seed_if_empty()
