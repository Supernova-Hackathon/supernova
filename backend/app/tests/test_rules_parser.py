"""Rule parser (task B2.1). Done test: the Ramesh sentence gives the ExtractionResult of PLAN.md section 6.1."""

import json
from pathlib import Path

import pytest

from app.contracts.models import ExtractionResult
from app.understand.rules_parser import parse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
HERO_TEXT = "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"
ROWS = json.loads((FIXTURES / "utterances.json").read_text(encoding="utf-8"))["utterances"]


def _compared(e: dict) -> tuple:
    """The fields that the utterances.json notes say to compare."""
    customer = (e.get("customer") or {}).get("match_id")
    payment = e.get("payment") or {}
    items = [(i["product_id"], i["qty"], i["unit"]) for i in e["items"]]
    return e["intent"], customer, payment.get("amount_paise"), payment.get("mode"), items, sorted(e["missing"])


def test_hero_sentence_is_fixture_one():
    hero = ExtractionResult.model_validate_json((FIXTURES / "hero_extraction.json").read_text(encoding="utf-8"))
    assert parse(HERO_TEXT) == hero


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
def test_utterance(row):
    got = parse(row["text"])
    assert got.parser == "rules"
    assert got.language == row["expected"]["language"]
    assert _compared(got.model_dump()) == _compared(row["expected"])


def test_empty_sentence_asks_again():
    r = parse("   ")
    assert r.intent is None and r.missing == ["intent"]


def test_credit_with_no_items_asks_for_items():
    r = parse("Ramesh ne udhaar aapyu")
    assert (r.intent, r.customer.match_id, r.missing) == ("credit_sale", "c_ramesh", ["items"])


def test_credit_amount_without_goods_is_a_stated_total():
    r = parse("Ramesh ne 500 udhaar")
    assert (r.intent, r.stated_total_paise, r.missing) == ("credit_sale", 50000, ["items"])


def test_unknown_customer_is_missing():
    r = parse("Kishor ne 500 aapya")
    assert r.intent == "payment" and r.customer is None and r.missing == ["customer"]


def test_confusable_number_is_uncertain():
    r = parse("Ramesh ne saat so aapya")
    assert "payment.amount_paise" in r.uncertain


def test_fraction_qty_is_missing_not_rounded():
    r = parse("Ramesh ne dodh kilo khand udhaar")
    assert r.items[0].qty is None and "items[0].qty" in r.missing


def test_misspelled_product_is_matched_and_flagged():
    r = parse("Ramesh ne 2 kilo shakkarr udhaar")
    assert [(i.product_id, i.qty) for i in r.items] == [("p_sugar", 2)]
    assert "items[0].product_id" in r.uncertain


def test_two_goods_clauses_join_in_order():
    r = parse("Mohan bhai ne 2 kilo chokha ane 1 peti tel udhaar")
    assert r.intent == "credit_sale"
    assert [(i.product_id, i.qty, i.unit) for i in r.items] == [("p_rice", 2, "kg"), ("p_oil", 1, "peti")]


def test_customers_argument_replaces_the_seed():
    r = parse("Kishor ne 500 aapya", customers=[{"id": "c_kishor", "name": "Kishor", "aliases": []}])
    assert r.customer.match_id == "c_kishor"
