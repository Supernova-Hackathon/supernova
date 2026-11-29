"""Undo and the stock warning (task B4.3)."""

import pytest

from app.contracts.errors import UndoTooOldError
from app.ledger import commit as ledger
from app.ledger import repo

HERO = "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"


def turn(client, text, draft_id=None):
    r = client.post("/api/turn", json={"text": text, "draft_id": draft_id})
    assert r.status_code == 200, r.text
    return r.json()


def save(client, text):
    draft_id = turn(client, text)["draft"]["draft_id"]
    body = turn(client, "haan", draft_id)
    assert body["action"] == "saved", body
    return body


# --- undo -----------------------------------------------------------------------------------------


def test_done_test_undo_restores_the_balance_of_the_last_entry(client):
    save(client, HERO)
    assert repo.get_customer("c_ramesh").balance_paise == 450000
    body = turn(client, "chhelli entry cancel karo")
    assert body["action"] == "undone"
    assert body["say"] == "Chhelli entry cancel thai gai. Ramesh bhai nu baaki ₹1,250 chhe."
    assert body["entry"]["type"] == "reversal"
    assert repo.get_customer("c_ramesh").balance_paise == 125000
    assert repo.get_product("p_oil").stock_base == 300000  # the stock comes back too


def test_undo_twice_is_refused(client):
    save(client, HERO)
    turn(client, "undo")
    body = turn(client, "undo")
    assert body["error"]["code"] == "already_reversed"
    assert body["say"] == "Chhelli entry pehla j cancel thai chhe."
    assert repo.get_customer("c_ramesh").balance_paise == 125000


def test_undo_with_nothing_to_undo(client, monkeypatch):
    def nothing(*a, **k):
        raise ledger.NothingToUndoError("none")

    monkeypatch.setattr(ledger, "undo_last", nothing)
    body = turn(client, "chhelli entry cancel karo")
    assert body["error"]["code"] == "nothing_to_undo" and body["say"] == "Cancel karva mate koi entry nathi."


def test_undo_older_than_5_minutes(client, monkeypatch):
    def too_old(*a, **k):
        raise UndoTooOldError("old")

    monkeypatch.setattr(ledger, "undo_last", too_old)
    body = turn(client, "chhelli entry cancel karo")
    assert body["error"]["code"] == "undo_too_old"
    assert "5 minute" in body["say"]


def test_undo_in_hindi(client):
    save(client, "रमेश भाई ने 500 रुपये जमा किए")
    body = turn(client, "पिछली एंट्री कैंसल करो")
    assert body["action"] == "undone" and body["say"].startswith("पिछली एंट्री कैंसल हो गई.")


# --- stock below zero -----------------------------------------------------------------------------


def test_stock_warning_then_yes_saves(client):
    warned = turn(client, "Mohan ne 25 peti tel udhaar aapya")  # only 20 peti in stock
    assert warned["action"] == "confirm"
    assert warned["say"].endswith("Stock ma 20 j peti chhe. Chhata save karu?")
    saved = turn(client, "haan", warned["draft"]["draft_id"])
    assert saved["action"] == "saved"
    assert repo.get_product("p_oil").stock_base == 300000 - 25 * 15000  # below zero, allowed after the yes


def test_stock_warning_then_no_saves_nothing(client):
    warned = turn(client, "Mohan ne 25 peti tel udhaar aapya")
    body = turn(client, "rehva do", warned["draft"]["draft_id"])
    assert body["action"] == "cancelled"
    assert repo.get_product("p_oil").stock_base == 300000


@pytest.mark.parametrize(
    "text, tail",
    [
        ("મોહનભાઈને ૨૫ પેટી તેલ ઉધાર આપ્યું", "સ્ટોકમાં 20 જ પેટી છે. છતાં સેવ કરું?"),
        ("मोहन भाई को 25 पेटी तेल उधार दिया", "स्टॉक में 20 ही पेटी है. फिर भी सेव करूं?"),
    ],
)
def test_stock_warning_in_script(client, text, tail):
    assert turn(client, text)["say"].endswith(tail)
