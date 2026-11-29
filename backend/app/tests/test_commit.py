"""A2.1: the atomic commit. A2.6: a failed commit writes nothing."""

from datetime import datetime, timedelta, timezone

import pytest
from boto3.dynamodb.conditions import Key

from app.contracts.errors import ConflictError, MissingFieldsError, NotConfirmedError, NotFoundError
from app.ledger import repo
from app.ledger.commit import commit

IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime(2026, 11, 29, 18, 4, 11, tzinfo=IST)


def all_items() -> list[dict]:
    res = repo.table().query(KeyConditionExpression=Key("PK").eq(repo.pk()))
    return sorted(res["Items"], key=lambda i: i["SK"])


def test_hero_draft_commits(seeded, hero_draft):
    repo.put_draft(hero_draft)
    entry = commit(hero_draft, "haan", "voice", now=NOW)

    ramesh = repo.get_customer("c_ramesh")
    oil = repo.get_product("p_oil")
    assert ramesh.balance_paise == 450000
    assert oil.stock_base // oil.pack_units["peti"] == 18
    assert (ramesh.version, oil.version) == (1, 1)

    assert entry.type == "mixed" and entry.customer_id == "c_ramesh"
    assert (entry.cash_paise, entry.credit_paise, entry.mode) == (45000, 370000, "cash")
    assert entry.items[0].base_qty == 30000 and entry.items[0].amount_paise == 370000

    stored = repo.list_customer_entries("c_ramesh")[0]
    assert stored == entry
    assert (stored.raw_text, stored.confirm_text, stored.source) == (hero_draft.raw_text, "haan", "voice")
    assert (stored.language, stored.stt_provider, stored.parser) == ("gu-Latn", "typed", "rules")
    assert stored.ts.isoformat() == "2026-11-29T18:04:11+05:30"

    day = repo.table().get_item(Key={"PK": repo.pk(), "SK": "DAY#2026-11-29"})["Item"]
    assert (day["cashPaise"], day["upiPaise"], day["creditGivenPaise"], day["creditCollectedPaise"]) == (45000, 0, 370000, 45000)
    assert (day["txnCount"], day["corrections"]) == (1, 0)

    assert repo.get_draft("d_8f2c") is None  # a committed draft cannot be committed again


def test_amounts_come_from_the_stored_price(seeded, hero_draft):
    lines = [hero_draft.lines[0], hero_draft.lines[1].model_copy(update={"rate_paise": 1, "amount_paise": 1})]
    tampered = hero_draft.model_copy(update={"lines": lines, "balance_after_paise": 0})
    entry = commit(tampered, "haan", "typed", now=NOW)
    assert entry.items[0].rate_paise == 185000 and entry.items[0].amount_paise == 370000
    assert repo.get_customer("c_ramesh").balance_paise == 450000


def test_second_commit_of_the_same_day_adds_to_the_totals(seeded, hero_draft):
    commit(hero_draft, "haan", "typed", now=NOW)
    pay = hero_draft.model_copy(update={"draft_id": "d_pay", "intent": "payment", "lines": [hero_draft.lines[0].model_copy(update={"mode": "upi"})]})
    commit(pay, "haan", "typed", now=NOW)
    day = repo.table().get_item(Key={"PK": repo.pk(), "SK": "DAY#2026-11-29"})["Item"]
    assert (day["cashPaise"], day["upiPaise"], day["creditCollectedPaise"], day["txnCount"]) == (45000, 45000, 90000, 2)
    assert repo.get_customer("c_ramesh").balance_paise == 405000


def test_a_corrected_draft_counts_a_correction(seeded, hero_draft):
    commit(hero_draft.model_copy(update={"corrected": True}), "haan", "typed", now=NOW)
    day = repo.table().get_item(Key={"PK": repo.pk(), "SK": "DAY#2026-11-29"})["Item"]
    assert day["corrections"] == 1


@pytest.mark.parametrize(
    "update",
    [{"missing": ["qty"]}, {"uncertain": ["amount"]}, {"intent": "query_balance"}, {"customer": None}, {"lines": []}],
)
def test_incomplete_draft_is_refused(seeded, hero_draft, update):
    with pytest.raises(MissingFieldsError):
        commit(hero_draft.model_copy(update=update), "haan", "typed", now=NOW)
    assert repo.get_customer("c_ramesh").balance_paise == 125000


def test_unknown_pack_size_is_refused(seeded, hero_draft):
    line = hero_draft.lines[1].model_copy(update={"unit": "bori"})
    with pytest.raises(MissingFieldsError, match="pack_size"):
        commit(hero_draft.model_copy(update={"lines": [line]}), "haan", "typed", now=NOW)


def test_blank_confirmation_is_refused(seeded, hero_draft):
    with pytest.raises(NotConfirmedError):
        commit(hero_draft, "  ", "typed", now=NOW)


def test_unknown_customer_is_refused(seeded, hero_draft):
    other = hero_draft.customer.model_copy(update={"id": "c_nobody"})
    with pytest.raises(NotFoundError):
        commit(hero_draft.model_copy(update={"customer": other}), "haan", "typed", now=NOW)


def test_failed_commit_writes_nothing(seeded, hero_draft):
    """A2.6: the product version changes between the draft and the commit."""
    repo.put_draft(hero_draft)
    repo.table().update_item(
        Key={"PK": repo.pk(), "SK": "PROD#p_oil"},
        UpdateExpression="ADD version :one",
        ExpressionAttributeValues={":one": 1},
    )
    before = all_items()

    with pytest.raises(ConflictError):
        commit(hero_draft, "haan", "voice", now=NOW)

    after = all_items()
    assert after == before
    assert not [i for i in after if i["SK"].startswith(("DEDUP#", "DAY#"))]
    assert len([i for i in after if i["SK"].startswith("TXN#")]) == 20  # the seed entries only
    assert repo.get_draft("d_8f2c") is not None  # the draft stays for a retry
