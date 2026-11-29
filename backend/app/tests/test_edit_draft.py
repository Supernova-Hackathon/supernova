"""Corrections by voice and by tap (task B3.2). Scenario 10 of PLAN.md section 12."""

import pytest

from app.ledger import repo
from app.understand import clarify, dialog
from app.understand.rules_parser import parse

HERO = "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"


@pytest.fixture(autouse=True)
def fresh_memory():
    dialog.reset()
    yield
    dialog.reset()


def turn(client, text, draft_id=None):
    r = client.post("/api/turn", json={"text": text, "draft_id": draft_id})
    assert r.status_code == 200, r.text
    return r.json()


def edit(client, draft_id, field, value):
    return client.post(f"/api/drafts/{draft_id}/edit", json={"field": field, "value": value})


def test_done_test_na_850_hata_changes_only_the_amount(client):
    before = turn(client, HERO)
    after = turn(client, "na, 850 hata", before["draft"]["draft_id"])
    assert after["action"] == "confirm"  # a new confirmation is asked
    assert after["draft"]["corrected"] is True
    old, new = before["draft"], after["draft"]
    assert new["lines"][0] == {**old["lines"][0], "amount_paise": 85000}
    assert new["lines"][1] == old["lines"][1]
    assert new["customer"] == old["customer"]
    assert new["balance_after_paise"] == 125000 - 85000 + 370000
    assert "₹850 cash jama" in after["say"]


def test_correction_by_customer_name(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    after = turn(client, "na, Mohan ne", draft_id)
    assert after["draft"]["customer"]["id"] == "c_mohan" and after["draft"]["corrected"]
    assert after["draft"]["lines"][0]["amount_paise"] == 45000


def test_correction_by_quantity_with_a_unit(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    after = turn(client, "na, 3 peti", draft_id)
    line = after["draft"]["lines"][1]
    assert (line["qty"], line["amount_paise"]) == (3, 555000)
    assert after["draft"]["lines"][0]["amount_paise"] == 45000


def test_correction_by_mode(client):
    draft_id = turn(client, "Ramesh e 500 cash aapya")["draft"]["draft_id"]
    after = turn(client, "na, GPay", draft_id)
    assert after["draft"]["lines"][0]["mode"] == "upi"


def test_corrected_entry_is_stored_as_corrected(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    turn(client, "na, 850 hata", draft_id)
    saved = turn(client, "haan", draft_id)
    assert saved["action"] == "saved" and saved["entry"]["corrected"] is True
    assert repo.get_customer("c_ramesh").balance_paise == 125000 - 85000 + 370000


def test_a_bare_na_asks_what_to_change(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    body = turn(client, "na", draft_id)
    assert body["action"] == "ask" and body["draft"]["corrected"] is False


def test_unreadable_correction_asks(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    body = turn(client, "na, pela vala", draft_id)
    assert body["action"] == "ask"


# --- POST /api/drafts/{id}/edit -------------------------------------------------------------------


def test_edit_amount_by_tap(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    r = edit(client, draft_id, "payment.amount_paise", 85000)
    assert r.status_code == 200
    body = r.json()
    assert body["action"] == "confirm" and body["draft"]["corrected"] is True
    assert body["draft"]["lines"][0]["amount_paise"] == 85000


def test_edit_customer_by_id_from_a_choose_tap(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    body = edit(client, draft_id, "customer", "c_amit").json()
    assert body["draft"]["customer"]["id"] == "c_amit"


def test_edit_item_fields(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    assert edit(client, draft_id, "items[0].qty", "4").json()["draft"]["lines"][1]["qty"] == 4
    body = edit(client, draft_id, "items[0].product_id", "chokha").json()
    assert body["action"] == "ask" and body["ask_field"].startswith("pack_size:p_rice")


def test_edit_pack_size_by_typing(client):
    draft_id = turn(client, "10 bori chokha aavya")["draft"]["draft_id"]
    body = edit(client, draft_id, "pack_size:p_rice:bori", 25).json()
    assert body["action"] == "confirm" and body["draft"]["corrected"] is False
    assert repo.get_product("p_rice").pack_units["bori"] == 25000


def test_edit_refuses_bad_values(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    assert edit(client, draft_id, "items[0].qty", "two").status_code == 400
    assert edit(client, draft_id, "items[9].qty", 2).status_code == 400
    assert edit(client, draft_id, "balance", 1).status_code == 400
    assert edit(client, "d_gone", "payment.amount_paise", 1).status_code == 404


# --- clarify.correction, pure ---------------------------------------------------------------------


def test_correction_reads_the_value_type():
    e = parse(HERO)
    changed, fields = clarify.correction("850 hata", e, [], [])
    assert fields == ["payment.amount_paise"] and changed.payment.amount_paise == 85000
    assert clarify.correction("pela vala", e, [], []) is None
