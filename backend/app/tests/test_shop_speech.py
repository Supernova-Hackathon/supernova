"""The shopkeeper's own sentences, as typed and as a speech recognizer writes them.

Each example is said in one language mix; a recognizer may write it romanized, in Gujarati script or
in Devanagari. Whatever the script, the app must understand the same thing.
"""

import pytest

PAYMENT, CREDIT, RESTOCK = "payment", "credit_sale", "restock"

# (text, intent, customer, amount paise, items) — None where the sentence does not say it.
CASES = [
    # the examples, romanized
    ("Ramesh bhai ne 450 rupiya cash aapya.", PAYMENT, "c_ramesh", 45000, []),
    ("Aaje Mohan bhai pase thi paisa malya.", PAYMENT, "c_mohan", None, []),  # no amount: asked
    ("Be peti tel udhaar aapyu.", CREDIT, None, None, [("p_oil", 2, "peti")]),  # no customer: asked
    ("Amit bhai ka 1000 rupiya jama karo.", PAYMENT, "c_amit", 100000, []),
    ("Paanch kilo chokha aavya.", RESTOCK, None, None, [("p_rice", 5, "kg")]),
    ("Do packet biscuit udhaar diye.", CREDIT, None, None, [("p_biscuit", 2, "packet")]),
    # the same sentences in Gujarati script, as a gu-IN recognizer writes them
    ("રમેશભાઈ ને 450 રૂપિયા કેશ આપ્યા.", PAYMENT, "c_ramesh", 45000, []),
    ("આજે મોહનભાઈ પાસેથી પૈસા મળ્યા.", PAYMENT, "c_mohan", None, []),
    ("બે પેટી તેલ ઉધાર આપ્યું.", CREDIT, None, None, [("p_oil", 2, "peti")]),
    ("અમિતભાઈ કા 1000 રૂપિયા જમા કરો.", PAYMENT, "c_amit", 100000, []),
    ("પાંચ કિલો ચોખા આવ્યા.", RESTOCK, None, None, [("p_rice", 5, "kg")]),
    ("દો પેકેટ બિસ્કીટ ઉધાર દિયે.", CREDIT, None, None, [("p_biscuit", 2, "packet")]),
    # in Devanagari, as a hi-IN recognizer writes them
    ("अमित भाई का 1000 रुपया जमा करो।", PAYMENT, "c_amit", 100000, []),
    ("दो पैकेट बिस्कुट उधार दिए।", CREDIT, None, None, [("p_biscuit", 2, "packet")]),
    ("रमेश भाई ने 450 रुपिया कैश आप्या।", PAYMENT, "c_ramesh", 45000, []),
    # numbers said in English words inside Hinglish
    ("Amit bhai ka thousand rupees jama karo", PAYMENT, "c_amit", 100000, []),
    ("Ramesh bhai ne four fifty rupees cash aapya", PAYMENT, "c_ramesh", 45000, []),
]


@pytest.mark.parametrize("text, intent, customer, amount, items", CASES, ids=[c[0] for c in CASES])
def test_each_script_is_understood_the_same(text, intent, customer, amount, items):
    from app.understand.rules_parser import parse

    e = parse(text)
    assert e.intent == intent
    assert (e.customer.match_id if e.customer else None) == customer
    assert (e.payment.amount_paise if e.payment else None) == amount
    assert [(i.product_id, i.qty, i.unit) for i in e.items] == items


@pytest.mark.parametrize(
    "verb",
    ["karo", "करो", "કરો", "kar", "karya", "karavya", "diye", "aapyu"],
)
def test_a_common_verb_is_never_a_product(verb):
    """The bug behind "Amit bhai ka 1000 rupiya jama karo" → sugar: "karo" scored 77 against "sakar"."""
    from app.understand.match import match_product

    assert match_product(verb).status == "unknown"


@pytest.mark.parametrize("slip, product", [("biskitt", "p_biscuit"), ("shakkarr", "p_sugar"), ("doodhh", "p_milk")])
def test_a_product_spelling_slip_still_matches(slip, product):
    from app.understand.match import match_product

    assert match_product(slip).id == product


@pytest.mark.parametrize(
    "text",
    ["Aaj no total hisaab bataavo.", "Ramesh bhai nu ketlu baaki chhe?", "રમેશભાઈ નું કેટલું બાકી છે?"],
)
def test_questions_are_answered_not_saved(seeded, client, text):
    body = client.post("/api/turn", json={"text": text, "source": "voice", "stt_provider": "openai"}).json()
    assert body["action"] == "answer" and body["draft"] is None


# --- the speech confidence gate (check 1) -----------------------------------------------------------

SCREENSHOT = "રમેશભાઈ પાંચસો રૂપિયા લાવ્યો."  # a correct OpenAI transcript that was answered "farithi bolo"


def _turn(client, text, provider, confidence):
    return client.post("/api/turn", json={"text": text, "source": "voice", "stt_provider": provider,
                                          "stt_confidence": confidence}).json()


@pytest.mark.parametrize("confidence", [0.49, 0.35, 0.1])
def test_openai_token_score_never_throws_a_sentence_away(seeded, client, confidence):
    body = _turn(client, SCREENSHOT, "openai", confidence)
    assert body["action"] == "confirm", body["say"]
    assert body["draft"]["customer"]["id"] == "c_ramesh"
    assert body["draft"]["lines"][0]["amount_paise"] == 50000


def test_browser_speech_below_half_is_still_repeated(seeded, client):
    body = _turn(client, SCREENSHOT, "browser", 0.4)
    assert body["action"] == "repeat" and body["draft"] is None


@pytest.mark.parametrize("noise", ["", "hmm", "Thank you for watching.", "aaj ka mausam saaf rahega"])
def test_openai_noise_is_still_repeated(seeded, client, noise):
    body = _turn(client, noise, "openai", 0.2)
    assert body["action"] == "repeat" and body["draft"] is None


def test_an_unsure_number_from_openai_is_still_asked(seeded, client):
    body = client.post("/api/turn", json={"text": "Ramesh e 450 aapya", "source": "voice", "stt_provider": "openai",
                                          "stt_confidence": 0.3, "low_confidence_tokens": ["450"]}).json()
    assert body["action"] == "ask" and body["ask_field"] == "payment.amount_paise"
