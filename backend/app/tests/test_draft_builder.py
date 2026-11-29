"""Draft builder (task B2.2). Reads the seed through plain functions: no table needed."""

import json
from pathlib import Path

import pytest

from app.contracts.models import ExtractionResult
from app.ledger import repo
from app.understand import draft_builder
from app.understand.rules_parser import parse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SEED = json.loads((FIXTURES / "seed.json").read_text(encoding="utf-8"))
CUSTOMERS = {c["id"]: repo.item_to_customer(repo.customer_to_item(c)) for c in SEED["customers"]}
PRODUCTS = {p["id"]: repo.item_to_product(repo.product_to_item(p)) for p in SEED["products"]}
STORES = draft_builder.Stores(get_customer=CUSTOMERS.get, get_product=PRODUCTS.get)


def build(text: str):
    return draft_builder.build(parse(text), text, stores=STORES)


def test_done_test_fixture_one():
    extraction = ExtractionResult.model_validate_json((FIXTURES / "hero_extraction.json").read_text(encoding="utf-8"))
    draft = draft_builder.build(extraction, "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu",
                                stores=STORES)
    expected = json.loads((FIXTURES / "hero_draft.json").read_text(encoding="utf-8"))
    assert draft.balance_after_paise == 450000
    assert [c.model_dump() for c in draft.stock_changes] == expected["stock_changes"]  # oil 20 → 18 peti
    assert [line.model_dump(exclude_none=True) for line in draft.lines] == expected["lines"]
    assert draft.customer.model_dump() == expected["customer"]
    assert draft.missing == [] and draft.uncertain == []
    assert draft.parser == "rules" and draft.draft_id.startswith("d_")


def test_payment_only():
    draft = build("Ramesh e 500 aapya")
    assert [(line.kind, line.amount_paise, line.mode) for line in draft.lines] == [("payment", 50000, None)]
    assert draft.balance_after_paise == 125000 - 50000
    assert draft.stock_changes == []


def test_advance_payment_goes_below_zero():
    draft = build("Suresh bhai e 300 jama karavya")
    assert draft.balance_after_paise == -30000


def test_credit_sale_in_sale_unit():
    draft = build("Mohan ne 3 packet dudh udhaar aapya")
    (line,) = draft.lines
    assert (line.kind, line.qty, line.unit, line.rate_paise, line.amount_paise) == ("credit_sale", 3, "packet", 3000, 9000)
    assert draft.balance_after_paise == 60000 + 9000
    assert [(c.before, c.after, c.unit) for c in draft.stock_changes] == [(40, 37, "packet")]


def test_cash_sale_has_mode_and_no_customer():
    draft = build("2 kilo khand cash ma vechya")
    (line,) = draft.lines
    assert (line.kind, line.mode, line.amount_paise) == ("cash_sale", "cash", 8800)
    assert draft.customer is None and draft.balance_after_paise is None


def test_restock_has_no_amount():
    draft = build("5 peti tel aavya")
    (line,) = draft.lines
    assert (line.kind, line.amount_paise, line.rate_paise) == ("restock", 0, None)
    assert [(c.before, c.after) for c in draft.stock_changes] == [(20, 25)]


def test_unknown_pack_size_is_missing():
    draft = build("10 bori chokha aavya")
    assert "pack_size:p_rice:bori" in draft.missing
    assert draft.lines == []


def test_missing_items_from_parser_stay_missing():
    draft = build("Ramesh ne udhaar aapyu")
    assert draft.missing[0] == "items"


def test_stated_amount_more_than_10_percent_off_is_uncertain():
    extraction = parse("Mohan ne 3 packet dudh udhaar aapya")  # 3 × ₹30 = ₹90
    off = extraction.model_copy(update={"stated_total_paise": 15000})
    assert "amount" in draft_builder.build(off, "x", stores=STORES).uncertain
    close = extraction.model_copy(update={"stated_total_paise": 9500})  # within 10%
    assert "amount" not in draft_builder.build(close, "x", stores=STORES).uncertain


def test_unknown_product_is_missing():
    extraction = parse("Mohan ne 3 packet dudh udhaar aapya")
    item = extraction.items[0].model_copy(update={"product_id": "p_ghee"})
    draft = draft_builder.build(extraction.model_copy(update={"items": [item]}), "x", stores=STORES)
    assert "items[0].product_id" in draft.missing


def test_keeps_given_draft_id_and_stt_provider():
    draft = draft_builder.build(parse("Ramesh e 500 aapya"), "Ramesh e 500 aapya", "browser",
                                draft_id="d_keep", stores=STORES)
    assert draft.draft_id == "d_keep" and draft.stt_provider == "browser"


def test_query_makes_no_draft():
    with pytest.raises(ValueError):
        draft_builder.build(parse("Ramesh bhai nu ketlu baaki chhe?"), "x", stores=STORES)
