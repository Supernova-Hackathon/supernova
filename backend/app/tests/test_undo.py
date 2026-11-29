"""A4.2: undo writes a reversing entry. It never deletes an entry."""

from datetime import datetime, timedelta, timezone

import pytest

from app.contracts.errors import AlreadyReversedError, ConflictError, NothingToUndoError, UndoTooOldError
from app.contracts.models import DraftLine
from app.ledger import commit as ledger_commit
from app.ledger import repo, totals
from app.ledger.commit import commit, undo_last

IST = timezone(timedelta(hours=5, minutes=30))
DAY = "2026-11-29"
NOW = datetime(2026, 11, 29, 18, 4, 11, tzinfo=IST)


def test_undo_restores_the_balance_and_the_stock(seeded, hero_draft):
    before_balance = repo.get_customer("c_ramesh").balance_paise
    before_stock = repo.get_product("p_oil").stock_base
    original = commit(hero_draft, "haan", "voice", now=NOW)

    reversal = undo_last("chhelli entry cancel karo", "voice", now=NOW + timedelta(minutes=2))

    assert repo.get_customer("c_ramesh").balance_paise == before_balance == 125000
    assert repo.get_product("p_oil").stock_base == before_stock
    assert reversal.type == "reversal" and reversal.reverses_id == original.id
    assert (reversal.cash_paise, reversal.credit_paise) == (-45000, -370000)
    assert reversal.items[0].qty == 2 and reversal.items[0].base_qty == -30000
    assert reversal.confirm_text == "chhelli entry cancel karo"

    history = repo.list_customer_entries("c_ramesh")
    assert [e.id for e in history[:2]] == [reversal.id, original.id]  # both entries stay


def test_undo_puts_the_day_totals_back(seeded, hero_draft):
    commit(hero_draft.model_copy(update={"corrected": True}), "haan", "voice", now=NOW)
    undo_last(now=NOW + timedelta(minutes=1))
    s = totals.get_day_summary(DAY)
    assert (s.cash_paise, s.upi_paise, s.credit_given_paise, s.credit_collected_paise) == (0, 0, 0, 0)
    assert (s.txn_count, s.corrections) == (0, 0)
    assert s.stock_changes == [] and s.totals_match
    assert len(totals.get_day_entries(DAY)) == 2


def test_undo_of_a_restock_and_a_cash_sale(seeded, hero_draft):
    stock = repo.get_product("p_rice").stock_base
    restock = hero_draft.model_copy(
        update={"draft_id": "d_restock", "intent": "restock", "customer": None,
                "lines": [DraftLine(kind="restock", amount_paise=0, product_id="p_rice", qty=10, unit="kg")]}
    )
    commit(restock, "haan", "typed", now=NOW)
    undo_last(now=NOW + timedelta(seconds=30))
    assert repo.get_product("p_rice").stock_base == stock

    sale = hero_draft.model_copy(
        update={"draft_id": "d_sale", "intent": "cash_sale", "customer": None,
                "lines": [DraftLine(kind="cash_sale", amount_paise=0, mode="upi", product_id="p_rice", qty=2, unit="kg")]}
    )
    commit(sale, "haan", "typed", now=NOW + timedelta(minutes=1))
    undo_last(now=NOW + timedelta(minutes=2))
    assert repo.get_product("p_rice").stock_base == stock
    s = totals.get_day_summary(DAY)
    assert (s.upi_paise, s.txn_count) == (0, 0) and s.totals_match


def test_an_entry_older_than_5_minutes_is_refused(seeded, hero_draft):
    commit(hero_draft, "haan", "typed", now=NOW)
    undo_last(now=NOW + timedelta(minutes=5))  # exactly 5 minutes is still allowed
    commit(hero_draft.model_copy(update={"draft_id": "d_2"}), "haan", "typed", now=NOW + timedelta(minutes=10))
    with pytest.raises(UndoTooOldError):
        undo_last(now=NOW + timedelta(minutes=15, seconds=1))


def test_a_second_undo_is_refused(seeded, hero_draft):
    commit(hero_draft, "haan", "typed", now=NOW)
    undo_last(now=NOW + timedelta(minutes=1))
    with pytest.raises(AlreadyReversedError):
        undo_last(now=NOW + timedelta(minutes=2))
    assert repo.get_customer("c_ramesh").balance_paise == 125000


def test_the_mark_on_the_original_blocks_a_race(seeded, hero_draft, monkeypatch):
    """Two undos read the same last entry. Only one transaction can mark it."""
    commit(hero_draft, "haan", "typed", now=NOW)
    original = repo.get_last_entry_item()
    undo_last(now=NOW + timedelta(minutes=1))
    monkeypatch.setattr(repo, "get_last_entry_item", lambda: original)  # the stale read
    with pytest.raises(AlreadyReversedError):
        undo_last(now=NOW + timedelta(minutes=1))
    assert repo.get_customer("c_ramesh").balance_paise == 125000


def test_a_changed_balance_during_undo_is_a_conflict(seeded, hero_draft, monkeypatch):
    commit(hero_draft, "haan", "typed", now=NOW)
    stale = repo.get_customer("c_ramesh").model_copy(update={"version": 0})
    monkeypatch.setattr(ledger_commit.repo, "get_customer", lambda _id: stale)
    with pytest.raises(ConflictError):
        undo_last(now=NOW + timedelta(minutes=1))
    assert repo.get_last_entry_item().get("reversedBy") is None  # nothing was written


def test_nothing_to_undo_on_an_empty_ledger(db):
    from app.ledger import seed

    seed.create_table_if_missing()
    with pytest.raises(NothingToUndoError):
        undo_last(now=NOW)


def test_undo_route(client, hero_draft):
    repo.put_draft(hero_draft)
    assert client.post("/api/commit", json={"draft_id": "d_8f2c", "confirm_text": "haan"}).status_code == 200

    res = client.post("/api/undo", json={"confirm_text": "chhelli entry cancel karo", "source": "voice"})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["entry"]["type"] == "reversal" and body["entry"]["reverses_id"]
    assert body["customer"]["balance_paise"] == 125000
    assert body["products"][0]["stock_base"] == 300000

    res = client.post("/api/undo")
    assert res.status_code == 409 and res.json()["error"]["code"] == "already_reversed"


def test_undo_route_refuses_an_old_entry(client):
    res = client.post("/api/undo")  # the newest entry is the seed of 28 November
    assert res.status_code == 409 and res.json()["error"]["code"] == "undo_too_old"
