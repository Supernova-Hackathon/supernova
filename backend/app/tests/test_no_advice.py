"""No credit advice (task B4.4, PLAN.md section 9 rule 7): facts only, then the refusal line."""

import pytest

from app.ledger import totals
from app.understand import dialog
from app.understand.normalize import normalize


@pytest.fixture
def seed_day(monkeypatch):
    """The seed's last payments are dated 20-28 Nov 2026: answer as on 29 Nov, whatever today is."""
    monkeypatch.setattr(totals, "today", lambda: "2026-11-29")


def turn(client, text, draft_id=None):
    r = client.post("/api/turn", json={"text": text, "draft_id": draft_id})
    assert r.status_code == 200, r.text
    return r.json()


def test_done_test_balance_last_payment_date_and_refusal(client, seed_day):
    body = turn(client, "Ramesh ne udhaar aapu ke nahi?")
    assert body["action"] == "answer"
    assert body["say"] == "Aa nirnay tamaro chhe. Ramesh bhai nu baaki ₹1,250 chhe. Chhelli payment kale, ₹425."
    answer = body["answer"]
    assert answer["kind"] == "advice" and answer["balance_paise"] == 125000
    assert answer["last_payment_date"] == "2026-11-28" and answer["last_payment_paise"] == 42500


@pytest.mark.parametrize(
    "question, refusal",
    [
        ("Mohan bhai ne udhaar devu joie?", "Aa nirnay tamaro chhe."),
        ("રમેશભાઈને ઉધાર આપું કે નહીં?", "આ નિર્ણય તમારો છે."),
        ("क्या रमेश को उधार दूं?", "यह फ़ैसला आपका है."),
        ("Should I give Amit credit?", "That decision is yours."),
    ],
)
def test_every_language_refuses_and_gives_facts(client, seed_day, question, refusal):
    body = turn(client, question)
    assert body["say"].startswith(refusal)
    assert body["answer"]["balance_paise"] is not None and body["answer"]["last_payment_date"]


def test_no_yes_or_no_in_the_reply(client):
    say = turn(client, "Ramesh ne udhaar aapu ke nahi?")["say"].lower()
    for advice in ("aapo", "na aapo", "should", "recommend", "haan", "safe", "risk"):
        assert advice not in say


def test_last_payment_is_the_newest_one(client):
    draft_id = turn(client, "Ramesh e 500 aapya")["draft"]["draft_id"]
    assert turn(client, "haan", draft_id)["action"] == "saved"
    body = turn(client, "Ramesh ne udhaar aapu ke nahi?")
    assert body["say"].endswith("Chhelli payment aaje, ₹500.")


def test_an_undone_payment_does_not_count(client, seed_day):
    draft_id = turn(client, "Ramesh e 500 aapya")["draft"]["draft_id"]
    turn(client, "haan", draft_id)
    assert turn(client, "chhelli entry cancel karo")["action"] == "undone"
    assert turn(client, "Ramesh ne udhaar aapu ke nahi?")["answer"]["last_payment_paise"] == 42500


def test_no_customer_named(client):
    body = turn(client, "udhaar aapu ke nahi?")
    assert body["say"] == "Aa nirnay tamaro chhe. Customer nu naam sathe farithi puchho."


def test_never_a_draft_or_a_write(client):
    body = turn(client, "Ramesh ne udhaar aapu ke nahi?")
    assert body["draft"] is None and body["entry"] is None


@pytest.mark.parametrize(
    "text, advice",
    [
        ("Ramesh ne udhaar aapu ke nahi?", True), ("Mohan ne credit devu joie?", True),
        ("रमेश को उधार देना चाहिए क्या?", True), ("Should I give Ramesh credit?", True),
        ("Ramesh ne udhaar aapyu", False), ("Ramesh ne 2 peti tel udhaar aapya", False),
        ("Ramesh bhai nu ketlu baaki chhe?", False), ("Ramesh e 500 aapya", False),
    ],
)
def test_detection(text, advice):
    assert dialog.is_credit_advice(normalize(text)) is advice
