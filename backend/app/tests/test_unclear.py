"""Unclear numbers and noise transcripts (task B5.3). PLAN.md section 9: never guess a number.

Each case runs twice: with the rule parser (no key) and with a fake OpenAI output. The fake model
returns the worst plausible guess, so the test proves that code — not the parser — refuses to confirm.
"""

import pytest

from app.config import get_settings
from app.providers import router as providers
from app.providers.llm import openai as llm
from app.understand.openai_parser import LlmExtraction, LlmItem


def say_payment(name, rupees, mode=None):
    return LlmExtraction(intent="payment", customer_name=name, payment_amount_rupees=rupees, payment_mode=mode,
                         items=[], stated_total_rupees=None)


NOTHING = LlmExtraction(intent=None, customer_name=None, payment_amount_rupees=None, payment_mode=None, items=[],
                        stated_total_rupees=None)

# (transcript, extra request fields, what a model that guesses would return)
UNCLEAR = [
    ("Ramesh e saadi... 50 aapya", {}, say_payment("Ramesh", 50)),
    ("Ramesh e 450 ke 850 aapya", {}, say_payment("Ramesh", 450)),
    ("Ramesh e 450 ya 850 aapya", {}, say_payment("Ramesh", 850)),
    ("Ramesh e saadhi aath so aapya", {}, say_payment("Ramesh", 850)),
    ("Ramesh e saat so aapya", {}, say_payment("Ramesh", 700)),
    ("Ramesh e chaar pachaas aapya", {}, say_payment("Ramesh", 450)),
    ("Ramesh e 450 850 aapya", {}, say_payment("Ramesh", 450)),
    ("Ramesh e dodh aapya", {}, say_payment("Ramesh", 2)),
    ("Ramesh e 450 aapya", {"low_confidence_tokens": ["450"], "stt_confidence": 0.7}, say_payment("Ramesh", 450)),
    ("Mohan ne saat packet dudh udhaar", {}, LlmExtraction(
        intent="credit_sale", customer_name="Mohan", payment_amount_rupees=None, payment_mode=None,
        items=[LlmItem(text="saat packet dudh", product_id="p_milk", qty=7, unit="packet")], stated_total_rupees=None)),
]

NOISE = [
    ("", {}),
    ("hmm", {}),
    ("aaj ka mausam saaf rahega aur barish hogi", {}),  # TV words
    ("Ramesh bhai ne", {}),  # half a sentence
    ("Bonjour, comment ça va?", {}),  # a language the shop does not use
    ("Hello hello mic testing", {}),
]

PARSERS = ["rules", "openai"]


@pytest.fixture
def parser(request, monkeypatch):
    """`rules`: no key. `openai`: a key and a fake client that returns the case's model output."""
    outputs: dict[str, LlmExtraction] = {}
    if request.param == "openai":
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
        get_settings.cache_clear()
        providers.reset_health()

        def fake(system, user, schema, *, model=None, settings=None):
            return outputs.get(user, NOTHING)

        monkeypatch.setattr(llm, "extract_structured", fake)
    yield request.param, outputs
    get_settings.cache_clear()


def turn(client, text, **extra):
    r = client.post("/api/turn", json={"text": text, **extra})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("parser", PARSERS, indirect=True)
@pytest.mark.parametrize("text, extra, model_out", UNCLEAR, ids=[u[0] for u in UNCLEAR])
def test_done_test_unclear_number_is_asked_never_confirmed(client, parser, text, extra, model_out):
    name, outputs = parser
    outputs[text] = model_out
    body = turn(client, text, **extra)
    assert body["draft"]["parser"] == name
    assert body["action"] != "confirm", body["say"]
    assert body["action"] in {"ask", "open_field_for_typing"}
    assert body["draft"]["uncertain"] or body["draft"]["missing"]


def test_a_choice_between_two_numbers_names_both(client):
    assert turn(client, "Ramesh e 450 ke 850 aapya")["say"] == "Tame ₹450 kidhu ke ₹850?"


def test_the_answer_then_confirms(client):
    asked = turn(client, "Ramesh e 450 ke 850 aapya")
    body = turn(client, "850", draft_id=asked["draft"]["draft_id"])
    assert body["action"] == "confirm" and body["draft"]["lines"][0]["amount_paise"] == 85000


@pytest.mark.parametrize("parser", PARSERS, indirect=True)
@pytest.mark.parametrize("text, extra", NOISE, ids=[n[0] or "empty" for n in NOISE])
def test_done_test_noise_is_repeat_with_no_draft(client, parser, text, extra):
    body = turn(client, text, **extra)
    assert body["action"] == "repeat", body["say"]
    assert body["draft"] is None


@pytest.mark.parametrize("parser", PARSERS, indirect=True)
def test_clear_numbers_still_confirm(client, parser):
    name, outputs = parser
    text = "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"
    outputs[text] = LlmExtraction(intent="mixed", customer_name="Ramesh bhai", payment_amount_rupees=450,
                                  payment_mode="cash", items=[LlmItem(text="2 peti tel", product_id="p_oil", qty=2,
                                                                      unit="peti")], stated_total_rupees=None)
    for clear in (text, "Amit bhai e 1000 jama karavya", "Ramesh e saadi chaar so aapya", "Ramesh e dodh hazaar aapya"):
        if clear not in outputs:
            outputs[clear] = say_payment("Ramesh", {"Amit bhai e 1000 jama karavya": 1000,
                                                    "Ramesh e saadi chaar so aapya": 450}.get(clear, 1500))
            if clear.startswith("Amit"):
                outputs[clear] = say_payment("Amit bhai", 1000)
        assert turn(client, clear)["action"] == "confirm", clear
