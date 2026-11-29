"""A2.2: the 60-second duplicate block."""

from datetime import datetime, timedelta, timezone

import pytest

from app.contracts.errors import DuplicateError
from app.ledger import repo
from app.ledger.commit import commit

IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime(2026, 11, 29, 18, 4, 11, tzinfo=IST)


def test_same_draft_two_times_within_60_seconds_is_a_duplicate(seeded, hero_draft):
    repo.put_draft(hero_draft)
    commit(hero_draft, "haan", "typed", now=NOW)
    with pytest.raises(DuplicateError):
        commit(hero_draft, "haan", "typed", now=NOW + timedelta(seconds=20))
    assert repo.get_customer("c_ramesh").balance_paise == 450000


def test_same_sentence_in_a_new_draft_is_a_duplicate(seeded, hero_draft):
    """The echo from the speaker: a second draft with the same content."""
    repo.put_draft(hero_draft)
    commit(hero_draft, "haan", "voice", now=NOW)
    echo = hero_draft.model_copy(update={"draft_id": "d_echo"})
    repo.put_draft(echo)
    with pytest.raises(DuplicateError):
        commit(echo, "haan", "voice", now=NOW + timedelta(seconds=30))
    assert len(repo.list_customer_entries("c_ramesh")) == 6


def test_expired_dedup_item_does_not_block(seeded, hero_draft):
    """DynamoDB Local does not delete expired TTL items. The `ttl < now` condition handles it."""
    entry = commit(hero_draft, "haan", "typed", now=NOW)
    item = repo.table().get_item(Key={"PK": repo.pk(), "SK": f"DEDUP#{entry.hash}"})["Item"]
    assert int(item["ttl"]) == int(NOW.timestamp()) + 60

    repo.table().update_item(
        Key={"PK": repo.pk(), "SK": f"DEDUP#{entry.hash}"},
        UpdateExpression="SET #t = :past",
        ExpressionAttributeNames={"#t": "ttl"},
        ExpressionAttributeValues={":past": int(NOW.timestamp()) - 1},
    )
    again = commit(hero_draft.model_copy(update={"draft_id": "d_again"}), "haan", "typed", now=NOW)
    assert again.hash == entry.hash
    assert repo.get_customer("c_ramesh").balance_paise == 450000 + 325000


def test_different_amount_is_not_a_duplicate(seeded, hero_draft):
    commit(hero_draft, "haan", "typed", now=NOW)
    pay = hero_draft.lines[0].model_copy(update={"amount_paise": 50000})
    other = hero_draft.model_copy(update={"draft_id": "d_other", "lines": [pay, hero_draft.lines[1]]})
    commit(other, "haan", "typed", now=NOW)
    assert repo.get_customer("c_ramesh").balance_paise == 450000 + 320000
