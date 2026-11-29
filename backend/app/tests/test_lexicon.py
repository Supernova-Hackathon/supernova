import pytest

from app.understand.lexicon import lookup, lookup_tokens
from app.understand.normalize import normalize


def test_done_test():
    assert lookup("તેલ").id == "p_oil"
    assert lookup("tel").id == "p_oil"


@pytest.mark.parametrize(
    "word, pid",
    [
        ("तेल", "p_oil"), ("oil", "p_oil"),
        ("chokha", "p_rice"), ("ચોખા", "p_rice"), ("chaval", "p_rice"), ("चावल", "p_rice"), ("rice", "p_rice"),
        ("lot", "p_atta"), ("aata", "p_atta"), ("आटा", "p_atta"),
        ("khand", "p_sugar"), ("chini", "p_sugar"), ("ખાંડ", "p_sugar"),
        ("biskit", "p_biscuit"), ("Biscuit", "p_biscuit"), ("बिस्कुट", "p_biscuit"),
        ("doodh", "p_milk"), ("દૂધ", "p_milk"), ("milk", "p_milk"),
    ],
)
def test_products(word, pid):
    entry = lookup(word)
    assert entry.kind == "product" and entry.id == pid


@pytest.mark.parametrize(
    "word, unit",
    [
        ("peti", "peti"), ("box", "peti"), ("khokho", "peti"), ("carton", "peti"), ("પેટી", "peti"),
        ("bori", "bori"), ("bag", "bori"), ("thelo", "bori"),
        ("kilo", "kg"), ("kg", "kg"), ("gram", "gram"), ("litre", "litre"),
        ("packet", "packet"), ("dabba", "dabba"), ("nang", "piece"), ("piece", "piece"),
    ],
)
def test_units(word, unit):
    entry = lookup(word)
    assert entry.kind == "unit" and entry.id == unit


@pytest.mark.parametrize(
    "word, direction",
    [
        ("jama", "payment_in"), ("aapya", "payment_in"), ("apya", "payment_in"), ("aavya", "payment_in"),
        ("malya", "payment_in"), ("payment", "payment_in"), ("જમા", "payment_in"),
        ("udhaar", "credit"), ("udhar", "credit"), ("credit", "credit"), ("khate", "credit"),
        ("baaki ma", "credit"), ("ઉધાર", "credit"), ("उधार", "credit"),
    ],
)
def test_directions(word, direction):
    entry = lookup(word)
    assert entry.kind == "direction" and entry.id == direction


@pytest.mark.parametrize(
    "word, mode",
    [
        ("cash", "cash"), ("rokda", "cash"), ("રોકડા", "cash"), ("नकद", "cash"),
        ("gpay", "upi"), ("GPay", "upi"), ("phonepe", "upi"), ("paytm", "upi"), ("upi", "upi"), ("online", "upi"),
    ],
)
def test_modes(word, mode):
    entry = lookup(word)
    assert entry.kind == "mode" and entry.id == mode


def test_unknown_word():
    assert lookup("ghee") is None


def test_lookup_tokens_prefers_longest_phrase():
    tokens = normalize("2 peti tel baaki ma lakho").tokens
    assert lookup_tokens(tokens, 1)[0].id == "peti"
    entry, size = lookup_tokens(tokens, 3)
    assert entry.id == "credit" and size == 2
    assert lookup_tokens(tokens, 5) is None
