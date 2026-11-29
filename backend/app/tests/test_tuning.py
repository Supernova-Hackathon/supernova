"""Rule-parser tuning (task B5.1): forms found by probing messy typed sentences, kept from coming back."""

import pytest

from app.understand.rules_parser import parse

ITEMS = [
    # the product named before its quantity and unit
    ("atta 10 kg aavyo", "restock", [("p_atta", 10, "kg")]),
    ("chokha 25 kilo aavya", "restock", [("p_rice", 25, "kg")]),
    ("dudh na 10 packet aavya", "restock", [("p_milk", 10, "packet")]),
    ("Mohan ne biskit na 4 packet aapya udhaar ma", "credit_sale", [("p_biscuit", 4, "packet")]),
    ("tel 2 peti Ramesh ne udhaar", "credit_sale", [("p_oil", 2, "peti")]),
    ("Suresh ne khand 2 kilo ane dudh 3 packet udhaar", "credit_sale", [("p_sugar", 2, "kg"), ("p_milk", 3, "packet")]),
    # short forms and spelling slips
    ("mohan ne 3 pkt dudh udhar", "credit_sale", [("p_milk", 3, "packet")]),
    ("2 ltr tel cash ma vechyu", "cash_sale", [("p_oil", 2, "litre")]),
    ("ramesh ne 2 dabba tel udhar aapyo", "credit_sale", [("p_oil", 2, "dabba")]),
    ("Mohan bhai ne 1 thelo chokha khate", "credit_sale", [("p_rice", 1, "bori")]),
]


@pytest.mark.parametrize("text, intent, items", ITEMS, ids=[i[0] for i in ITEMS])
def test_items(text, intent, items):
    e = parse(text)
    assert e.intent == intent
    assert [(i.product_id, i.qty, i.unit) for i in e.items] == items
    assert not [m for m in e.missing if m.startswith("items")]


def test_a_unit_is_never_taken_from_the_next_product():
    e = parse("khand tel 2 peti aavya")
    assert [(i.product_id, i.qty) for i in e.items] == [("p_sugar", None), ("p_oil", 2)]
    assert e.missing == ["items[0].qty"]  # asked, not guessed


@pytest.mark.parametrize(
    "text, amount, mode",
    [
        ("Rameshbhai e 500 rs apya", 50000, None),
        ("amit e gpay thi 300 moklya", 30000, "upi"),
        ("Ramesh bhai pase thi 450 malya", 45000, None),
        ("Ramesh e paytm karya 250", 25000, "upi"),
    ],
)
def test_payments(text, amount, mode):
    e = parse(text)
    assert e.intent == "payment" and (e.payment.amount_paise, e.payment.mode) == (amount, mode)
