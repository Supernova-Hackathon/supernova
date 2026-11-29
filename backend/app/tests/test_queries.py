"""Query intents and spoken answers (task B4.1). Scenarios 4 and 6 of PLAN.md section 12."""

import pytest

from app.ledger import repo, totals
from app.understand import dialog
from app.understand.normalize import normalize

HERO = "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"


def turn(client, text, draft_id=None):
    r = client.post("/api/turn", json={"text": text, "draft_id": draft_id})
    assert r.status_code == 200, r.text
    return r.json()


def save(client, text):
    draft_id = turn(client, text)["draft"]["draft_id"]
    assert turn(client, "haan", draft_id)["action"] == "saved"


@pytest.fixture
def day(client):
    """The hero entry, a cash sale and a UPI payment: one of each kind of money."""
    save(client, HERO)
    save(client, "3 kilo khand cash ma vechya")
    save(client, "Amit bhai e 200 GPay karya")
    return client


def test_done_test_balance_after_the_hero_entry(day):
    body = turn(day, "Ramesh bhai nu ketlu baaki chhe?")
    assert body["say"] == "Ramesh bhai nu baaki ₹4,500 chhe."
    assert body["action"] == "answer" and body["answer"]["balance_paise"] == 450000


def test_whole_day_in_the_example_wording(day):
    body = turn(day, "Aaj no total hisaab bataavo")
    assert body["say"] == "Aaje ₹582 cash, ₹200 UPI, ₹3,700 udhaar aapyu, 3 entry."
    summary = totals.get_day_summary()
    answer = body["answer"]
    assert answer["kind"] == "day" and answer["focus"] is None
    # The card numbers are Person A's day summary, unchanged.
    for f in ("cash_paise", "upi_paise", "credit_given_paise", "credit_collected_paise", "txn_count"):
        assert answer[f] == getattr(summary, f)


@pytest.mark.parametrize(
    "question, say",
    [
        ("Aaje ketla paisa cash ma aavya?", "Aaje ₹582 cash aavya."),
        ("Aaje UPI ma ketla aavya?", "Aaje ₹200 UPI ma aavya."),
        ("Aaje ketlu udhaar aapyu?", "Aaje ₹3,700 udhaar aapyu, ₹650 udhaar paachu aavyu."),
    ],
)
def test_a_day_question_about_one_thing_answers_that_thing(day, question, say):
    assert turn(day, question)["say"] == say


def test_goods_sold_today(day):
    body = turn(day, "Aaje ketlo maal vechayo?")
    assert body["say"] == "Aaje vechayu: 2 peti tel, 3 kilo khand."
    assert body["answer"]["kind"] == "sold"
    assert {p["product_id"] for p in body["answer"]["products"]} == {"p_oil", "p_sugar"}


def test_goods_sold_in_hindi(day):
    assert turn(day, "आज कितना माल बिका?")["say"] == "आज बिका: 2 पेटी तेल, 3 किलो चीनी."


def test_nothing_sold_yet(client):
    assert turn(client, "Aaje ketlo maal vechayo?")["say"] == "Aaje haji kai vechayu nathi."


def test_queries_never_write(day):
    before = (repo.get_customer("c_ramesh").balance_paise, repo.get_product("p_oil").stock_base,
              totals.get_day_summary().txn_count)
    for q in ("Ramesh bhai nu ketlu baaki chhe?", "Aaj no total hisaab bataavo", "Tel ketlu bachyu chhe?",
              "Aaje ketlo maal vechayo?"):
        assert turn(day, q)["action"] == "answer"
    after = (repo.get_customer("c_ramesh").balance_paise, repo.get_product("p_oil").stock_base,
             totals.get_day_summary().txn_count)
    assert before == after


@pytest.mark.parametrize(
    "text, focus",
    [
        ("Aaje ketlo maal vechayo?", "sold"), ("आज कितना माल बिका?", "sold"), ("Aaje ketla cash aavya", "cash"),
        ("Aaje GPay ma ketla?", "upi"), ("aaje ketlu udhaar", "credit"), ("Aaj no total hisaab bataavo", None),
    ],
)
def test_query_focus_reads_the_words(text, focus):
    assert dialog.query_focus(normalize(text)) == focus
