"""A4.1: the day totals and GET /api/summary/today."""

from datetime import datetime, timedelta, timezone

from app.contracts.models import DraftLine
from app.ledger import repo, totals
from app.ledger.commit import commit

IST = timezone(timedelta(hours=5, minutes=30))
DAY = "2026-11-29"
NOW = datetime(2026, 11, 29, 18, 4, 11, tzinfo=IST)


def three_entries(hero_draft) -> None:
    """The hero entry, a UPI payment and a cash sale with no customer."""
    commit(hero_draft, "haan", "voice", now=NOW)
    pay = hero_draft.model_copy(
        update={"draft_id": "d_pay", "intent": "payment", "customer": hero_draft.customer.model_copy(update={"id": "c_mohan"}),
                "lines": [DraftLine(kind="payment", amount_paise=20000, mode="upi")]}
    )
    commit(pay, "haan", "typed", now=NOW + timedelta(minutes=1))
    sale = hero_draft.model_copy(
        update={"draft_id": "d_sale", "intent": "cash_sale", "customer": None,
                "lines": [DraftLine(kind="cash_sale", amount_paise=0, mode="cash", product_id="p_rice", qty=2, unit="kg")]}
    )
    commit(sale, "haan", "typed", now=NOW + timedelta(minutes=2))


def test_three_entries_give_the_sum_of_the_entries(seeded, hero_draft):
    three_entries(hero_draft)
    s = totals.get_day_summary(DAY)

    entries = totals.get_day_entries(DAY)
    assert len(entries) == 3 and s.txn_count == 3
    assert s.cash_paise == 45000 + 12000  # hero payment + 2 kg rice
    assert s.upi_paise == 20000
    assert s.received_paise == sum(e.cash_paise for e in entries)
    assert s.credit_given_paise == sum(e.credit_paise for e in entries) == 370000
    assert s.credit_collected_paise == 45000 + 20000  # the cash sale has no customer
    assert s.totals_match and totals.check_day(DAY) == {}

    stock = {c.product_id: c for c in s.stock_changes}
    assert stock["p_oil"].sold_base == 30000 and stock["p_oil"].net_base == -30000
    assert stock["p_rice"].sold_base == 2000 and stock["p_rice"].name == "Rice"


def test_entries_are_newest_first_and_only_of_that_day(seeded, hero_draft):
    commit(hero_draft.model_copy(update={"draft_id": "d_old"}), "haan", "typed", now=NOW - timedelta(days=1))
    three_entries(hero_draft)
    entries = totals.get_day_entries(DAY)
    assert [e.ts for e in entries] == sorted((e.ts for e in entries), reverse=True)
    assert all(e.ts.date().isoformat() == DAY for e in entries)
    assert totals.get_day_summary(DAY).txn_count == 3


def test_a_day_with_no_entries_gives_zeros(seeded):
    s = totals.get_day_summary("2026-01-01")
    assert (s.received_paise, s.credit_given_paise, s.txn_count) == (0, 0, 0)
    assert s.confirmed_without_correction_pct is None and s.stock_changes == [] and s.totals_match


def test_the_check_finds_a_wrong_day_item(seeded, hero_draft):
    commit(hero_draft, "haan", "typed", now=NOW)
    repo.table().update_item(
        Key={"PK": repo.pk(), "SK": repo.day_sk(DAY)},
        UpdateExpression="ADD cashPaise :x",
        ExpressionAttributeValues={":x": 100},
    )
    assert totals.check_day(DAY) == {"cash_paise": (45100, 45000)}
    assert totals.get_day_summary(DAY).totals_match is False


def test_summary_route_returns_the_summary_and_the_entries(client, hero_draft, monkeypatch):
    monkeypatch.setattr(totals, "today", lambda: DAY)
    three_entries(hero_draft)
    res = client.get("/api/summary/today")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["summary"]["date"] == DAY and body["summary"]["txn_count"] == 3
    assert body["summary"]["received_paise"] == 77000
    assert len(body["entries"]) == 3
    assert body["entries"][0]["ts"] > body["entries"][-1]["ts"]

