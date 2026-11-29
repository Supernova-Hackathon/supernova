"""A2.5: the restock path, new pack sizes and the low-stock flag."""

from datetime import datetime, timedelta, timezone

import pytest

from app.contracts.errors import MissingFieldsError, NotFoundError
from app.contracts.models import Draft, DraftLine
from app.ledger import repo
from app.ledger.commit import commit

IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime(2026, 11, 29, 18, 30, tzinfo=IST)


def restock_draft(qty: int, unit: str, product_id: str = "p_rice") -> Draft:
    return Draft(
        draft_id="d_restock",
        intent="restock",
        lines=[DraftLine(kind="restock", product_id=product_id, qty=qty, unit=unit, amount_paise=0)],
        raw_text=f"{qty} {unit} chokha aavya",
        stt_provider="typed",
        say="",
        parser="rules",
    )


def test_ten_bori_rice_adds_250_kg(seeded):
    balances = {c.id: c.balance_paise for c in repo.list_customers()}
    assert repo.save_pack_size("p_rice", "bori", 25000).pack_units["bori"] == 25000

    entry = commit(restock_draft(10, "bori"), "haan", "voice", now=NOW)

    rice = repo.get_product("p_rice")
    assert rice.stock_base == 100000 + 250000
    assert rice.version == 1 and rice.low is False
    assert entry.type == "restock" and entry.customer_id is None
    assert entry.items[0].base_qty == 250000 and entry.items[0].amount_paise == 0
    assert {c.id: c.balance_paise for c in repo.list_customers()} == balances

    day = repo.table().get_item(Key={"PK": repo.pk(), "SK": "DAY#2026-11-29"})["Item"]
    assert (day["cashPaise"], day["creditGivenPaise"], day["txnCount"]) == (0, 0, 1)


def test_restock_without_pack_size_asks_for_it(seeded):
    with pytest.raises(MissingFieldsError, match="pack_size"):
        commit(restock_draft(10, "bori"), "haan", "voice", now=NOW)
    assert repo.get_product("p_rice").stock_base == 100000


def test_restock_with_a_customer_is_refused(seeded, hero_draft):
    draft = restock_draft(2, "kg").model_copy(update={"customer": hero_draft.customer})
    with pytest.raises(MissingFieldsError):
        commit(draft, "haan", "voice", now=NOW)


def test_save_pack_size_checks_input(seeded):
    with pytest.raises(NotFoundError):
        repo.save_pack_size("p_nothing", "bori", 25000)
    for bad in (0, -1, 2.5, True):
        with pytest.raises(ValueError):
            repo.save_pack_size("p_rice", "bori", bad)


def test_low_flag_at_or_below_the_limit(seeded):
    # Milk: 40 packets, low at 10. Sell 30: exactly at the limit.
    sale = Draft(
        draft_id="d_milk",
        intent="cash_sale",
        lines=[DraftLine(kind="cash_sale", product_id="p_milk", qty=30, unit="packet", amount_paise=0, mode="cash")],
        raw_text="30 packet dudh rokda",
        stt_provider="typed",
        say="",
        parser="rules",
    )
    entry = commit(sale, "haan", "typed", now=NOW)
    milk = repo.get_product("p_milk")
    assert milk.stock_base == 10 and milk.low is True
    assert entry.cash_paise == 90000

    commit(restock_draft(1, "packet", "p_milk"), "haan", "typed", now=NOW)
    assert repo.get_product("p_milk").low is False
