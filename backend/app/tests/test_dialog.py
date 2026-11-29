"""Dialog order (task B2.3). Pure: the drafts are built from the seed with no table."""

import pytest

from app.contracts.models import ExtractedCustomer, StockChange
from app.tests.test_draft_builder import STORES
from app.understand import dialog, draft_builder
from app.understand.normalize import normalize
from app.understand.rules_parser import parse


def decide(text: str, retries=None):
    extraction = parse(text)
    draft = draft_builder.build(extraction, text, stores=STORES)
    return dialog.decide(draft, extraction, retries), draft, extraction


def test_done_test_missing_items_asks_items():
    decision, _, _ = decide("Ramesh ne udhaar aapyu")
    assert (decision.action, decision.ask_field) == ("ask", "items")


@pytest.mark.parametrize("text", ["", "   ", "hmm", "umm uh", "e"])
def test_done_test_empty_or_noise_is_repeat(text):
    assert dialog.is_noise(normalize(text))


def test_low_stt_confidence_is_noise():
    assert dialog.is_noise(normalize("Ramesh e 500 aapya"), stt_confidence=0.4)
    assert not dialog.is_noise(normalize("Ramesh e 500 aapya"), stt_confidence=0.5)


def test_one_word_is_noise_without_a_draft_but_an_answer_with_one():
    assert dialog.is_noise(normalize("haan"))
    assert not dialog.is_noise(normalize("haan"), has_draft=True)
    assert not dialog.is_noise(normalize("૪૫૦"), has_draft=True)


def test_all_clear_confirms():
    decision, _, _ = decide("Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu")
    assert decision.action == "confirm" and decision.low_stock is None


def test_missing_asks_the_first_field_only():
    decision, draft, _ = decide("10 bori chokha aavya")
    assert draft.missing == ["pack_size:p_rice:bori"]
    assert (decision.action, decision.ask_field) == ("ask", "pack_size:p_rice:bori")


def _with_customer(text: str, customer: ExtractedCustomer):
    extraction = parse(text)
    missing = [m for m in extraction.missing if m != "customer"]
    extraction = extraction.model_copy(update={"customer": customer, "missing": missing})
    draft = draft_builder.build(extraction, text, stores=STORES)
    return dialog.decide(draft, extraction), draft


def test_ambiguous_customer_is_choose_never_a_pick():
    two = ExtractedCustomer(text="Ramesh", match_id=None, candidates=["c_ramesh", "c_ramesh_shah"])
    decision, draft = _with_customer("Ramesh e 500 aapya", two)
    assert draft.customer is None
    assert decision.action == "choose" and decision.candidates == ["c_ramesh", "c_ramesh_shah"]


def test_unknown_customer_is_new_customer():
    decision, _ = _with_customer("Kiran e 500 aapya", ExtractedCustomer(text="Kiran bhai"))
    assert decision.action == "new_customer"


def test_missing_comes_before_ambiguous():
    two = ExtractedCustomer(text="Ramesh", candidates=["c_ramesh", "c_ramesh_shah"])
    decision, _ = _with_customer("Ramesh ne udhaar aapyu", two)
    assert decision.ask_field == "items"


def test_uncertain_amount_asks():
    extraction = parse("Ramesh e saadhi aath so aapya")
    assert "payment.amount_paise" in extraction.uncertain
    draft = draft_builder.build(extraction, "x", stores=STORES)
    decision = dialog.decide(draft, extraction)
    assert (decision.action, decision.ask_field) == ("ask", "payment.amount_paise")


def test_stock_below_zero_warns_but_confirms():
    _, draft, extraction = decide("Mohan ne 3 packet dudh udhaar aapya")
    low = StockChange(product_id="p_milk", before=1, after=-2, unit="packet")
    decision = dialog.decide(draft.model_copy(update={"stock_changes": [low]}), extraction)
    assert decision.action == "confirm" and decision.low_stock == low


def test_after_two_asks_the_field_opens_for_typing():
    decision, _, _ = decide("Ramesh ne udhaar aapyu", retries={"items": 1})
    assert decision.action == "ask"
    decision, _, _ = decide("Ramesh ne udhaar aapyu", retries={"items": 2})
    assert (decision.action, decision.ask_field) == ("open_field_for_typing", "items")


def test_retry_counts_per_draft():
    dialog.reset()
    dialog.note_ask("d_1", "items")
    dialog.note_ask("d_1", "items")
    assert dialog.retries("d_1") == {"items": 2}
    assert dialog.retries("d_2") == {}
    dialog.forget("d_1")
    assert dialog.retries("d_1") == {}


def test_the_nine_checks_in_order():
    assert dialog.CHECKS == (
        "noise", "global_intent", "extract", "missing", "ambiguous_customer", "unknown_customer",
        "uncertain", "stock_below_zero", "confirm",
    )
