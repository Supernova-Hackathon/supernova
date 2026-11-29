"""Clarify flows (task B3.1). Done test: each flow reaches `confirm` after one answer."""

import pytest

from app.ledger import repo
from app.understand import dialog


@pytest.fixture(autouse=True)
def fresh_memory():
    dialog.reset()
    yield
    dialog.reset()


def turn(client, text, draft_id=None, **extra):
    r = client.post("/api/turn", json={"text": text, "draft_id": draft_id, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def ask_then(client, first, answer, **extra):
    asked = turn(client, first, **extra)
    assert asked["action"] in {"ask", "choose", "new_customer"}, asked
    return asked, turn(client, answer, asked["draft"]["draft_id"])


def test_missing_items(client):
    asked, done = ask_then(client, "Ramesh ne udhaar aapyu", "2 peti tel")
    assert asked["say"] == "Ramesh bhai ne kai item ane ketli quantity aapi?"
    assert done["action"] == "confirm"
    assert done["draft"]["balance_after_paise"] == 125000 + 370000
    assert done["draft"]["draft_id"] == asked["draft"]["draft_id"]


def test_missing_quantity(client):
    asked, done = ask_then(client, "Ramesh ne tel udhaar aapyu", "2 peti")
    assert asked["ask_field"] == "items[0].qty"
    assert done["action"] == "confirm" and done["draft"]["lines"][0]["qty"] == 2


def test_ambiguous_customer(client):
    repo.create_customer("c_ramesh_shah", "Ramesh Shah", ["ramesh shah"])
    asked, done = ask_then(client, "Ramesh e 500 aapya", "Ramesh Shah")
    assert asked["action"] == "choose"
    assert {c["id"] for c in asked["candidates"]} == {"c_ramesh", "c_ramesh_shah"}
    assert asked["say"].endswith("?") and " ke " in asked["say"]
    assert done["action"] == "confirm" and done["draft"]["customer"]["id"] == "c_ramesh_shah"


def test_unknown_customer_needs_its_own_yes(client):
    asked, made = ask_then(client, "Kiran bhai ne 2 packet dudh udhaar aapya", "haan")
    assert asked["action"] == "new_customer"
    assert asked["say"] == "Navo customer 'Kiran bhai' banavu?"
    assert made["action"] == "confirm"  # the customer exists now; the entry still needs a yes
    cid = made["draft"]["customer"]["id"]
    assert repo.get_customer(cid).balance_paise == 0
    saved = turn(client, "haan", made["draft"]["draft_id"])
    assert saved["action"] == "saved" and repo.get_customer(cid).balance_paise == 6000


def test_unknown_customer_no_asks_who(client):
    asked, who = ask_then(client, "Jignesh bhai ne 2 packet dudh udhaar aapya", "na")
    assert (who["action"], who["ask_field"]) == ("ask", "customer")
    done = turn(client, "Mohan bhai", who["draft"]["draft_id"])
    assert done["action"] == "confirm" and done["draft"]["customer"]["id"] == "c_mohan"
    assert all(c.id != "c_jignesh" for c in repo.list_customers())


def test_uncertain_amount_with_two_readings(client):
    asked, done = ask_then(client, "Ramesh e saadhi aath so aapya", "850")
    assert asked["say"] == "Tame ₹850 kidhu ke ₹60?"
    assert done["action"] == "confirm" and done["draft"]["lines"][0]["amount_paise"] == 85000


def test_uncertain_amount_yes_keeps_it(client):
    asked, done = ask_then(client, "Ramesh e saadhi aath so aapya", "haan")
    assert done["action"] == "confirm" and done["draft"]["uncertain"] == []


def test_low_confidence_token_from_stt(client):
    asked, done = ask_then(client, "Ramesh e 450 aapya", "450", low_confidence_tokens=["450"], source="voice")
    assert asked["ask_field"] == "payment.amount_paise"
    assert done["action"] == "confirm"


def test_unknown_pack_size_is_saved(client):
    asked, done = ask_then(client, "10 bori chokha aavya", "25")
    assert asked["say"] == "1 bori chokha ketla kilo?"
    assert done["action"] == "confirm"
    assert repo.get_product("p_rice").pack_units["bori"] == 25000
    # Saved for next time: the same sentence does not ask again.
    assert turn(client, "2 bori chokha aavya")["action"] == "confirm"


def test_missing_customer(client):
    asked, done = ask_then(client, "500 jama karavya", "Amit bhai")
    assert asked["ask_field"] == "customer"
    assert done["action"] == "confirm" and done["draft"]["customer"]["id"] == "c_amit"


def test_a_new_full_sentence_is_not_taken_as_the_answer(client):
    asked = turn(client, "Ramesh ne udhaar aapyu")
    fresh = turn(client, "Amit bhai e 1000 jama karavya", asked["draft"]["draft_id"])
    assert fresh["action"] == "confirm" and fresh["draft"]["customer"]["id"] == "c_amit"
