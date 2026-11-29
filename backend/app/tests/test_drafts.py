"""A2.4: draft storage with a 15-minute expiry."""

import time

from app.ledger import repo


def test_draft_round_trip_keeps_raw_text_and_versions(seeded, hero_draft):
    repo.put_draft(hero_draft)
    assert repo.get_draft("d_8f2c") == hero_draft
    item = repo.table().get_item(Key={"PK": repo.pk(), "SK": "DRAFT#d_8f2c"})["Item"]
    assert item["rawText"] == hero_draft.raw_text and item["sttProvider"] == "typed"
    assert repo.get_draft_snapshot("d_8f2c") == {"customerVersion": 0, "productVersions": {"p_oil": 0}}


def test_draft_older_than_15_minutes_is_not_found(seeded, hero_draft, monkeypatch):
    repo.put_draft(hero_draft)
    later = time.time() + 15 * 60 + 1
    monkeypatch.setattr(repo.time, "time", lambda: later)
    assert repo.get_draft("d_8f2c") is None
    assert repo.get_draft_snapshot("d_8f2c") is None


def test_unknown_draft_is_not_found(seeded):
    assert repo.get_draft("d_nothing") is None


def test_update_draft_keeps_id_sets_new_ttl_and_keeps_first_snapshot(seeded, hero_draft, monkeypatch):
    repo.put_draft(hero_draft)
    first_ttl = int(repo.table().get_item(Key={"PK": repo.pk(), "SK": "DRAFT#d_8f2c"})["Item"]["ttl"])

    # Someone else changes the oil after the draft. The update must not hide that change.
    repo.table().update_item(
        Key={"PK": repo.pk(), "SK": "PROD#p_oil"}, UpdateExpression="SET version = :v", ExpressionAttributeValues={":v": 5}
    )
    later = time.time() + 600
    monkeypatch.setattr(repo.time, "time", lambda: later)
    changed = hero_draft.model_copy(update={"say": "changed"})
    repo.update_draft(changed)

    item = repo.table().get_item(Key={"PK": repo.pk(), "SK": "DRAFT#d_8f2c"})["Item"]
    assert int(item["ttl"]) > first_ttl
    assert repo.get_draft("d_8f2c").say == "changed"
    assert repo.get_draft_snapshot("d_8f2c")["productVersions"] == {"p_oil": 0}
