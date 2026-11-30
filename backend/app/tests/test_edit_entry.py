"""Edit a saved entry: cancel it and save a corrected copy in one transaction (ledger.commit.correct)."""

from datetime import datetime, timedelta, timezone

import pytest

from app.contracts.errors import AlreadyReversedError, ConflictError, NotEditableError
from app.contracts.models import DraftLine
from app.ledger import repo, totals
from app.ledger.commit import check_editable, commit, correct, set_stock, undo_last
from app.understand import dialog

IST = timezone(timedelta(hours=5, minutes=30))
DAY = "2026-11-29"
NOW = datetime(2026, 11, 29, 18, 4, 11, tzinfo=IST)
HERO = "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"


def _item(entry):
    return repo.get_entry_item(entry.id, entry.ts.isoformat())


def _edit(hero_draft, original, **update):
    """An edit draft of `original`, stored like the route stores it (so the version snapshot exists)."""
    draft = hero_draft.model_copy(update={"draft_id": "d_edit", "replaces_id": original.id, **update})
    repo.put_draft(draft, replaces_sk=repo.txn_sk(original.ts.isoformat(), original.id))
    return draft


def _check_day(day=DAY):
    s = totals.get_day_summary(day)
    assert s.totals_match, totals.check_day(day)
    return s


# ---------------------------------------------------------------------------
# The ledger
# ---------------------------------------------------------------------------


def test_edit_the_amount(seeded, hero_draft):
    original = commit(hero_draft, "haan", "voice", now=NOW)
    lines = [hero_draft.lines[0].model_copy(update={"amount_paise": 50000}), hero_draft.lines[1]]
    new = correct(_edit(hero_draft, original, lines=lines), _item(original), "haan", "typed",
                  now=NOW + timedelta(hours=1))

    assert new.replaces_id == original.id and new.corrected and new.cash_paise == 50000
    assert repo.get_customer("c_ramesh").balance_paise == 125000 - 50000 + 370000
    assert repo.get_product("p_oil").stock_base == 270000

    stored = repo.item_to_entry(_item(original))
    assert stored.replaced_by is not None  # the original stays, marked
    reversal = repo.item_to_entry(repo.get_entry_item_by_sk(repo.txn_sk(new.ts.isoformat(), stored.replaced_by)))
    assert reversal.type == "reversal" and reversal.reverses_id == original.id
    assert reversal.hash == f"edit-{original.id}"

    s = _check_day()
    assert (s.cash_paise, s.credit_given_paise, s.credit_collected_paise) == (50000, 370000, 50000)
    assert (s.txn_count, s.corrections) == (1, 1)
    assert len(totals.get_day_entries(DAY)) == 3


def test_edit_the_quantity(seeded, hero_draft):
    original = commit(hero_draft, "haan", "voice", now=NOW)
    lines = [hero_draft.lines[0], hero_draft.lines[1].model_copy(update={"qty": 3})]
    new = correct(_edit(hero_draft, original, lines=lines), _item(original), "haan", "typed", now=NOW)

    assert new.credit_paise == 555000 and new.items[0].base_qty == 45000
    assert repo.get_customer("c_ramesh").balance_paise == 125000 - 45000 + 555000
    assert repo.get_product("p_oil").stock_base == 300000 - 45000
    s = _check_day()
    assert (s.credit_given_paise, s.txn_count) == (555000, 1)
    assert s.stock_changes[0].sold_base == 45000


def test_change_the_customer(seeded, hero_draft):
    original = commit(hero_draft, "haan", "voice", now=NOW)
    mohan = repo.get_customer("c_mohan")
    customer = hero_draft.customer.model_copy(
        update={"id": "c_mohan", "name": mohan.name, "balance_before_paise": mohan.balance_paise}
    )
    new = correct(_edit(hero_draft, original, customer=customer), _item(original), "haan", "typed", now=NOW)

    assert new.customer_id == "c_mohan"
    assert repo.get_customer("c_ramesh").balance_paise == 125000  # back as before the entry
    assert repo.get_customer("c_mohan").balance_paise == 60000 - 45000 + 370000
    assert repo.get_product("p_oil").stock_base == 270000
    s = _check_day()
    assert (s.txn_count, s.corrections, s.cash_paise) == (1, 1, 45000)
    assert [e.id for e in repo.list_customer_entries("c_mohan")][:1] == [new.id]


def test_edit_an_entry_of_an_earlier_day(seeded, hero_draft):
    original = commit(hero_draft, "haan", "voice", now=NOW)
    lines = [hero_draft.lines[0].model_copy(update={"amount_paise": 50000}), hero_draft.lines[1]]
    later = NOW + timedelta(days=3)  # no time limit
    correct(_edit(hero_draft, original, lines=lines), _item(original), "haan", "typed", now=later)

    first = _check_day(DAY)  # the original's day is not touched
    assert (first.txn_count, first.cash_paise) == (1, 45000)
    today = _check_day(later.date().isoformat())
    assert (today.txn_count, today.corrections, today.cash_paise) == (0, 1, 5000)
    assert repo.get_customer("c_ramesh").balance_paise == 445000


def test_edit_a_restock(seeded, hero_draft):
    restock = hero_draft.model_copy(
        update={"draft_id": "d_restock", "intent": "restock", "customer": None,
                "lines": [DraftLine(kind="restock", amount_paise=0, product_id="p_rice", qty=10, unit="kg")]}
    )
    original = commit(restock, "haan", "typed", now=NOW)
    edited = restock.model_copy(
        update={"lines": [DraftLine(kind="restock", amount_paise=0, product_id="p_atta", qty=4, unit="kg")]}
    )
    correct(_edit(edited, original), _item(original), "haan", "typed", now=NOW)
    assert repo.get_product("p_rice").stock_base == 100000
    assert repo.get_product("p_atta").stock_base == 84000
    s = _check_day()
    assert {c.product_id: c.net_base for c in s.stock_changes} == {"p_atta": 4000}


def test_an_edit_can_be_undone(seeded, hero_draft):
    original = commit(hero_draft, "haan", "voice", now=NOW)
    lines = [hero_draft.lines[0].model_copy(update={"amount_paise": 50000}), hero_draft.lines[1]]
    new = correct(_edit(hero_draft, original, lines=lines), _item(original), "haan", "typed", now=NOW)
    undone = undo_last(now=NOW + timedelta(minutes=1))  # the corrected copy is the last entry
    assert undone.reverses_id == new.id
    assert repo.get_customer("c_ramesh").balance_paise == 125000
    assert _check_day().txn_count == 0


def test_a_reversal_or_a_reversed_entry_is_refused(seeded, hero_draft):
    original = commit(hero_draft, "haan", "voice", now=NOW)
    reversal = undo_last(now=NOW + timedelta(minutes=1))
    with pytest.raises(AlreadyReversedError):
        correct(_edit(hero_draft, original), _item(original), "haan", "typed", now=NOW)
    with pytest.raises(AlreadyReversedError):
        check_editable(_item(reversal))


def test_a_second_edit_of_the_same_entry_is_refused(seeded, hero_draft):
    original = commit(hero_draft, "haan", "voice", now=NOW)
    stale = _item(original)  # read before the first edit
    correct(_edit(hero_draft, original), stale, "haan", "typed", now=NOW)
    balance = repo.get_customer("c_ramesh").balance_paise
    with pytest.raises(AlreadyReversedError):
        correct(_edit(hero_draft, original), stale, "haan", "typed", now=NOW)  # the mark blocks it
    assert repo.get_customer("c_ramesh").balance_paise == balance
    _check_day()


def test_a_stock_adjustment_is_not_editable(seeded):
    entry = set_stock("p_oil", 25, now=NOW)
    with pytest.raises(NotEditableError):
        check_editable(_item(entry))


def test_a_change_after_the_draft_is_a_conflict(seeded, hero_draft):
    original = commit(hero_draft, "haan", "voice", now=NOW)
    draft = _edit(hero_draft, original)  # the snapshot has Ramesh's version now
    other = hero_draft.model_copy(update={"draft_id": "d_other", "lines": [hero_draft.lines[0]]})
    commit(other, "haan", "typed", now=NOW + timedelta(minutes=2))  # Ramesh changes
    balance = repo.get_customer("c_ramesh").balance_paise
    with pytest.raises(ConflictError):
        correct(draft, _item(original), "haan", "typed", now=NOW + timedelta(minutes=3))
    assert repo.get_customer("c_ramesh").balance_paise == balance  # nothing written
    assert _item(original).get("reversedBy") is None
    _check_day()


# ---------------------------------------------------------------------------
# The routes
# ---------------------------------------------------------------------------


@pytest.fixture
def fresh_memory():
    dialog.reset()
    yield
    dialog.reset()


def _saved_hero(client):
    r = client.post("/api/turn", json={"text": HERO})
    assert r.status_code == 200 and r.json()["action"] == "confirm", r.text
    r = client.post("/api/commit", json={"draft_id": r.json()["draft"]["draft_id"], "confirm_text": "haan"})
    assert r.status_code == 200, r.text
    return r.json()["entry"]


def test_route_round_trip_with_a_chip_edit(client, fresh_memory):
    entry = _saved_hero(client)
    assert repo.get_customer("c_ramesh").balance_paise == 450000

    r = client.post(f"/api/entries/{entry['id']}/draft", json={"ts": entry["ts"]})
    assert r.status_code == 200, r.text
    body = r.json()
    draft = body["draft"]
    assert body["action"] == "confirm" and draft["replaces_id"] == entry["id"]
    assert draft["raw_text"] == HERO and draft["stt_provider"] == "typed"
    # The preview leaves the original out: the same numbers as when it was first saved.
    assert draft["customer"]["balance_before_paise"] == 125000 and draft["balance_after_paise"] == 450000
    assert draft["stock_changes"] == [{"product_id": "p_oil", "before": 20, "after": 18, "unit": "peti"}]

    r = client.post(f"/api/drafts/{draft['draft_id']}/edit", json={"field": "payment.amount_paise", "value": 50000})
    assert r.status_code == 200, r.text
    edited = r.json()["draft"]
    assert edited["replaces_id"] == entry["id"] and edited["balance_after_paise"] == 445000
    r = client.post(f"/api/drafts/{draft['draft_id']}/edit", json={"field": "items[0].qty", "value": 3})
    edited = r.json()["draft"]
    assert edited["stock_changes"] == [{"product_id": "p_oil", "before": 20, "after": 17, "unit": "peti"}]

    r = client.post("/api/commit", json={"draft_id": draft["draft_id"], "confirm_text": "haan"})
    assert r.status_code == 200, r.text
    saved = r.json()
    assert saved["entry"]["replaces_id"] == entry["id"] and saved["entry"]["corrected"] is True
    assert saved["customer"]["balance_paise"] == 125000 - 50000 + 555000
    assert saved["products"][0]["stock_base"] == 300000 - 45000

    day = client.get("/api/summary/today").json()
    assert day["summary"]["totals_match"] and day["summary"]["txn_count"] == 1
    by_id = {e["id"]: e for e in day["entries"]}
    assert by_id[entry["id"]]["replaced_by"] is not None
    assert len(day["entries"]) == 3

    r = client.post(f"/api/entries/{entry['id']}/draft", json={"ts": entry["ts"]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "already_reversed"
    reversal = by_id[by_id[entry["id"]]["replaced_by"]]
    r = client.post(f"/api/entries/{reversal['id']}/draft", json={"ts": reversal["ts"]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "already_reversed"


def test_route_confirm_by_voice_and_customer_chip(client, fresh_memory):
    entry = _saved_hero(client)
    draft = client.post(f"/api/entries/{entry['id']}/draft", json={"ts": entry["ts"]}).json()["draft"]
    r = client.post(f"/api/drafts/{draft['draft_id']}/edit", json={"field": "customer", "value": "c_mohan"})
    assert r.json()["draft"]["customer"]["balance_before_paise"] == 60000  # Mohan: nothing to take out
    assert r.json()["draft"]["balance_after_paise"] == 60000 - 45000 + 370000

    r = client.post("/api/turn", json={"text": "haan", "draft_id": draft["draft_id"]})
    assert r.status_code == 200 and r.json()["action"] == "saved", r.text
    assert r.json()["entry"]["replaces_id"] == entry["id"]
    assert repo.get_customer("c_ramesh").balance_paise == 125000
    assert repo.get_customer("c_mohan").balance_paise == 385000
    assert client.get("/api/summary/today").json()["summary"]["totals_match"]


def test_route_errors(client):
    r = client.post("/api/entries/e_nothing/draft", json={"ts": "2026-11-29T10:00:00+05:30"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    stock = client.put("/api/products/p_oil/stock", json={"qty": 25}).json()["entry"]
    r = client.post(f"/api/entries/{stock['id']}/draft", json={"ts": stock["ts"]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "not_editable"


def test_route_edit_of_a_seed_entry_by_utc_ts(client):
    seed = repo.item_to_entry(repo.find_entry_item("e_seed_r1"))
    utc = seed.ts.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    r = client.post("/api/entries/e_seed_r1/draft", json={"ts": utc})
    assert r.status_code == 200, r.text
    assert r.json()["draft"]["replaces_id"] == "e_seed_r1"
