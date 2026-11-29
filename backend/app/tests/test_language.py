"""Language policy (task B4.2, PLAN.md section 6.5)."""

import pytest

from app.understand.normalize import detect_script, normalize


def turn(client, text, draft_id=None, **extra):
    r = client.post("/api/turn", json={"text": text, "draft_id": draft_id, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def test_done_test_hindi_then_450_keeps_hindi(client):
    asked = turn(client, "रमेश भाई ने जमा किए")
    assert asked["language"] == "hi" and asked["ask_field"] == "amount"
    assert asked["say"] == "रमेश भाई को कितने रुपये?"  # the name in the script of the reply
    done = turn(client, "450", asked["draft"]["draft_id"])
    assert done["language"] == "hi" and done["say"].endswith("सही है?")


def test_short_answer_keeps_the_session_language_with_no_draft(client):
    assert turn(client, "मोहन भाई का कितना बाकी है?")["language"] == "hi"
    for short in ("haan", "450", "Ramesh"):
        body = turn(client, short)
        assert body["language"] == "hi", short


def test_next_full_sentence_in_another_language_changes_it(client):
    assert turn(client, "मोहन भाई का कितना बाकी है?")["language"] == "hi"
    assert turn(client, "Ramesh bhai nu ketlu baaki chhe?")["language"] == "gu-Latn"
    assert turn(client, "haan")["language"] == "gu-Latn"


def test_global_phrase_is_short_whatever_its_length(client):
    draft_id = turn(client, "रमेश भाई ने 500 रुपये जमा किए")["draft"]["draft_id"]
    body = turn(client, "haan ji, save karo", draft_id)
    assert body["action"] == "saved" and body["language"] == "hi"


def test_language_hint_is_the_last_fallback(client):
    assert turn(client, "haan", language_hint="en")["language"] == "en"
    assert turn(client, "haan", language_hint="gu-IN")["language"] == "gu-Latn"  # a chip code is not a form


@pytest.mark.parametrize(
    "text, script",
    [
        ("રમેશભાઈ nu ketlu baaki છે?", "latn"),  # 2 Gujarati words, 3 Latin words
        ("રમેશભાઈ ને 2 bori", "gu"),  # digits do not count
        ("રમેશ भाई", "gu"),  # a tie goes to the script with more letters
        ("450 ₹", "latn"),  # no content word
    ],
)
def test_script_of_most_content_words(text, script):
    assert detect_script(text) == script


def test_each_form_is_detected_per_sentence():
    assert normalize("રમેશભાઈએ ૪૫૦ આપ્યા").language == "gu-Gujr"
    assert normalize("Ramesh bhai e 450 aapya").language == "gu-Latn"
    assert normalize("रमेश भाई ने 500 रुपये जमा किए").language == "hi"
    assert normalize("Amit paid two thousand in cash").language == "en"
