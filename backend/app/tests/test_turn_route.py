"""POST /api/turn (task B2.5) and the global intents (task B2.6)."""

import pytest

from app.ledger import repo
from app.understand import dialog
from app.understand.lexicon import global_intent
from app.understand.normalize import normalize

HERO = "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"


@pytest.fixture(autouse=True)
def fresh_retries():
    dialog.reset()
    yield
    dialog.reset()


def turn(client, text, draft_id=None, **extra):
    r = client.post("/api/turn", json={"text": text, "draft_id": draft_id, **extra})
    assert r.status_code == 200, r.text
    return r.json()


# --- B2.5 -----------------------------------------------------------------------------------------


def test_done_test_hero_returns_confirm_and_the_draft(client):
    body = turn(client, HERO, source="typed", stt_provider="typed")
    assert body["action"] == "confirm"
    assert body["say"] == "Ramesh bhai, ₹450 cash jama, 2 peti tel udhaar, ₹3,700. Baaki ₹4,500 thase. Sahi chhe?"
    draft = body["draft"]
    assert draft["balance_after_paise"] == 450000
    assert draft["stock_changes"] == [{"product_id": "p_oil", "before": 20, "after": 18, "unit": "peti"}]
    assert draft["parser"] == "rules" and draft["raw_text"] == HERO
    stored = repo.get_draft(draft["draft_id"])
    assert stored is not None and stored.say == body["say"]


def test_a_turn_writes_no_entry(client):
    turn(client, HERO)
    assert repo.get_customer("c_ramesh").balance_paise == 125000
    assert repo.get_product("p_oil").stock_base == 300000


def test_noise_gives_repeat_and_no_draft(client):
    body = turn(client, "")
    assert body["action"] == "repeat" and body["draft"] is None
    # The 0.5 gate judges browser speech's sentence confidence (OpenAI's token score: test_shop_speech).
    body = turn(client, HERO, stt_confidence=0.3, stt_provider="browser", source="voice")
    assert body["action"] == "repeat" and body["draft"] is None


def test_missing_items_asks_and_stores_the_draft(client):
    body = turn(client, "Ramesh ne udhaar aapyu")
    assert (body["action"], body["ask_field"]) == ("ask", "items")
    assert body["say"] == "Ramesh bhai ne kai item ane ketli quantity aapi?"
    assert repo.get_draft(body["draft"]["draft_id"]) is not None


def test_same_field_twice_then_open_for_typing(client):
    first = turn(client, "Ramesh ne udhaar aapyu")
    draft_id = first["draft"]["draft_id"]
    second = turn(client, "Ramesh ne udhaar aapyu", draft_id)
    assert second["action"] == "ask" and second["draft"]["draft_id"] == draft_id
    third = turn(client, "Ramesh ne udhaar aapyu", draft_id)
    assert (third["action"], third["ask_field"]) == ("open_field_for_typing", "items")


def test_pack_size_question(client):
    body = turn(client, "10 bori chokha aavya")
    assert (body["action"], body["ask_field"]) == ("ask", "pack_size:p_rice:bori")
    assert body["say"] == "1 bori chokha ketla kilo?"


def test_queries_answer_without_a_draft(client):
    body = turn(client, "Ramesh bhai nu ketlu baaki chhe?")
    assert body["action"] == "answer" and body["draft"] is None
    assert body["answer"]["balance_paise"] == 125000
    assert body["say"] == "Ramesh bhai nu baaki ₹1,250 chhe."

    body = turn(client, "Tel ketlu bachyu chhe?")
    assert body["answer"]["products"][0]["qty"] == 20 and body["say"] == "Tel 20 peti bachyu chhe."

    body = turn(client, "Aaj no total hisaab bataavo")
    assert body["action"] == "answer" and body["answer"]["kind"] == "day"


def test_hindi_sentence_gets_a_hindi_reply(client):
    body = turn(client, "रमेश भाई ने 500 रुपये जमा किए")
    assert body["language"] == "hi"
    assert body["say"] == "रमेश भाई, ₹500 जमा. बाकी ₹750 होगा. सही है?"


# --- B2.6 -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, intent",
    [
        ("haan", "confirm"), ("હા", "confirm"), ("हाँ", "confirm"), ("yes", "confirm"), ("sahi chhe", "confirm"),
        ("barabar", "confirm"), ("save", "confirm"), ("haan ji, save karo", "confirm"),
        ("na", "reject"), ("nahi", "reject"), ("ના", "reject"), ("नहीं", "reject"),
        ("farithi bolo", "repeat"), ("फिर से", "repeat"),
        ("rehva do", "cancel"), ("cancel", "cancel"), ("रहने दो", "cancel"), ("na, rehva do", "cancel"),
        ("chhelli entry cancel karo", "undo_last"), ("undo", "undo_last"),
        ("na, 850 hata", None), ("Ramesh e 500 aapya", None), ("haan na", None),
    ],
)
def test_global_words(text, intent):
    assert global_intent(normalize(text).tokens) == intent


@pytest.mark.parametrize("word", ["હા", "हाँ", "yes"])
def test_done_test_confirm_words_commit_the_open_draft(client, word):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    body = turn(client, word, draft_id)
    assert body["action"] == "saved", body
    assert body["entry"]["confirm_text"] == word
    assert repo.get_customer("c_ramesh").balance_paise == 450000
    assert repo.get_draft(draft_id) is None


def test_confirm_speaks_the_stored_result_in_the_draft_language(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    body = turn(client, "હા", draft_id)  # a short answer keeps the language of the draft
    assert body["language"] == "gu-Latn"
    assert body["say"] == "Save thai gayu. Ramesh bhai nu baaki ₹4,500."


def test_confirm_does_not_save_an_incomplete_draft(client):
    draft_id = turn(client, "Ramesh ne udhaar aapyu")["draft"]["draft_id"]
    body = turn(client, "haan", draft_id)
    assert (body["action"], body["ask_field"]) == ("ask", "items")
    assert repo.get_customer("c_ramesh").balance_paise == 125000


def test_confirm_with_no_open_draft(client):
    body = turn(client, "haan", "d_gone")
    assert body["action"] == "repeat" and body["error"]["code"] == "not_found"


def test_cancel_drops_the_draft(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    body = turn(client, "rehva do", draft_id)
    assert body["action"] == "cancelled"
    assert repo.get_draft(draft_id) is None
    assert repo.get_customer("c_ramesh").balance_paise == 125000


def test_reject_keeps_the_draft_and_asks(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    body = turn(client, "na", draft_id)
    assert body["action"] == "ask" and body["draft"]["draft_id"] == draft_id
    assert repo.get_draft(draft_id) is not None


def test_repeat_says_the_card_again(client):
    first = turn(client, HERO)
    body = turn(client, "farithi bolo", first["draft"]["draft_id"])
    assert body["action"] == "confirm" and body["say"] == first["say"]


def test_same_confirm_twice_is_refused_as_duplicate(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    assert turn(client, "haan", draft_id)["action"] == "saved"
    again = turn(client, HERO)["draft"]["draft_id"]
    body = turn(client, "haan", again)
    assert body["action"] == "cancelled" and body["error"]["code"] == "duplicate"
    assert repo.get_customer("c_ramesh").balance_paise == 450000


def test_undo_last_reverses_the_last_entry(client):
    draft_id = turn(client, HERO)["draft"]["draft_id"]
    turn(client, "haan", draft_id)
    body = turn(client, "chhelli entry cancel karo")
    assert body["action"] == "undone" and body["language"] == "gu-Latn"
    assert repo.get_customer("c_ramesh").balance_paise == 125000
