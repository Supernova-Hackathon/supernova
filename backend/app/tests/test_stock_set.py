"""Set a stock count by hand: a `stock_adjust` entry with the difference (ledger.commit.set_stock)."""

from datetime import datetime, timedelta, timezone

import pytest

from app.contracts.errors import ConflictError, MissingFieldsError, NoChangeError
from app.ledger import commit as ledger_commit
from app.ledger import repo, totals
from app.ledger.commit import set_stock, undo_last

IST = timezone(timedelta(hours=5, minutes=30))
DAY = "2026-11-29"
NOW = datetime(2026, 11, 29, 18, 4, 11, tzinfo=IST)


def test_set_stock_writes_a_delta_entry(seeded):
    entry = set_stock("p_oil", 25, now=NOW)  # 20 peti → 25 peti
    assert entry.type == "stock_adjust" and entry.customer_id is None
    assert (entry.cash_paise, entry.credit_paise) == (0, 0)
    item = entry.items[0]
    assert (item.kind, item.qty, item.unit, item.base_qty, item.amount_paise) == ("adjust", 25, "peti", 75000, 0)
    assert entry.raw_text == "Stock set: Oil 25 peti" and entry.language == "gu-Latn"
    assert repo.get_product("p_oil").stock_base == 375000

    s = totals.get_day_summary(DAY)
    assert s.totals_match and s.txn_count == 1
    assert (s.cash_paise, s.credit_given_paise) == (0, 0)
    change = s.stock_changes[0]
    assert (change.product_id, change.adjusted_base, change.sold_base, change.net_base) == ("p_oil", 75000, 0, 75000)


def test_set_stock_in_another_unit_and_downwards(seeded):
    entry = set_stock("p_oil", 100, "Litre", now=NOW)
    assert entry.items[0].base_qty == 100000 - 300000 and entry.items[0].unit == "litre"
    assert repo.get_product("p_oil").stock_base == 100000
    s = totals.get_day_summary(DAY)
    assert s.totals_match and s.stock_changes[0].net_base == -200000


def test_no_change_and_unknown_unit_are_refused(seeded):
    with pytest.raises(NoChangeError):
        set_stock("p_oil", 20, now=NOW)
    with pytest.raises(MissingFieldsError):
        set_stock("p_oil", 2, "bori", now=NOW)
    assert totals.get_day_summary(DAY).txn_count == 0


def test_a_changed_stock_is_a_conflict(seeded, monkeypatch):
    stale = repo.get_product("p_oil").model_copy(update={"version": 7})
    monkeypatch.setattr(ledger_commit.repo, "get_product", lambda _id: stale)
    with pytest.raises(ConflictError):
        set_stock("p_oil", 25, now=NOW)
    monkeypatch.undo()
    assert repo.get_product("p_oil").stock_base == 300000
    assert totals.get_day_entries(DAY) == []


def test_a_stock_set_can_be_undone(seeded):
    set_stock("p_rice", 50, now=NOW)
    undo_last(now=NOW + timedelta(minutes=1))
    assert repo.get_product("p_rice").stock_base == 100000
    s = totals.get_day_summary(DAY)
    assert s.totals_match and s.txn_count == 0 and s.stock_changes == []


def test_stock_route(client):
    r = client.put("/api/products/p_oil/stock", json={"qty": 25})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["entry"]["type"] == "stock_adjust" and body["customer"] is None
    assert body["products"][0]["id"] == "p_oil" and body["products"][0]["stock_base"] == 375000

    summary = client.get("/api/summary/today").json()["summary"]
    assert summary["totals_match"] and summary["stock_changes"][0]["adjusted_base"] == 75000

    r = client.put("/api/products/p_oil/stock", json={"qty": 25, "unit": "peti"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "no_change"
    r = client.put("/api/products/p_nothing/stock", json={"qty": 1})
    assert r.status_code == 404
    r = client.put("/api/products/p_oil/stock", json={"qty": -1})
    assert r.status_code == 422
