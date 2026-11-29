"""Parser parity (task B3.4): the same ExtractionResult gives the same dialog action in both paths.

This protects the design: the model extracts, code decides. If the OpenAI path and the rule path give
the same extraction, the next question, the confirm and the amounts must be the same too.
"""

import json
from pathlib import Path

import pytest

from app.contracts.models import ExtractionResult
from app.tests.test_draft_builder import STORES
from app.understand import compare, dialog, draft_builder, openai_parser
from app.understand.openai_parser import LlmExtraction, LlmItem
from app.understand.rules_parser import parse as rules_parse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SEED = json.loads((FIXTURES / "seed.json").read_text(encoding="utf-8"))
ROWS = json.loads((FIXTURES / "utterances.json").read_text(encoding="utf-8"))["utterances"]


def fake_client_output(expected: dict) -> LlmExtraction:
    """What a perfect model returns for this sentence: the expected extraction in the model's shape."""
    e = ExtractionResult.model_validate(expected)
    pay = e.payment
    return LlmExtraction(
        intent=e.intent,
        customer_name=e.customer.text if e.customer else None,
        payment_amount_rupees=pay.amount_paise // 100 if pay and pay.amount_paise else None,
        payment_mode=pay.mode if pay else None,
        items=[LlmItem(text=i.text, product_id=i.product_id, qty=i.qty, unit=i.unit) for i in e.items],
        stated_total_rupees=e.stated_total_paise // 100 if e.stated_total_paise else None,
    )


def action(e: ExtractionResult) -> tuple:
    """The dialog's answer to one extraction, plus the draft numbers it reads back."""
    if e.intent is None:
        return ("repeat",)
    if e.intent.startswith("query_"):
        return ("answer", e.intent)
    draft = draft_builder.build(e, "x", stores=STORES, draft_id="d_parity")
    d = dialog.decide(draft, e)
    lines = [(l.kind, l.amount_paise, l.product_id, l.qty, l.unit) for l in draft.lines]
    return (d.action, d.ask_field, tuple(d.candidates), draft.balance_after_paise, tuple(lines))


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
def test_done_test_same_extraction_same_action(row):
    by_openai = openai_parser.to_extraction(fake_client_output(row["expected"]), row["text"],
                                            SEED["customers"], SEED["products"])
    by_rules = rules_parse(row["text"])
    assert by_openai.parser == "openai" and by_rules.parser == "rules"
    # The fake model is perfect, and so is the rule parser on this set: one extraction, two labels.
    assert compare.same(by_openai, row["expected"]), compare.diff(by_openai, row["expected"])
    assert compare.same(by_rules, row["expected"]), compare.diff(by_rules, row["expected"])
    assert action(by_openai) == action(by_rules)


def test_the_parser_label_never_changes_the_action():
    for row in ROWS:
        e = rules_parse(row["text"])
        assert action(e) == action(e.model_copy(update={"parser": "openai"}))
