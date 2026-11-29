"""Reply strings (task B2.4)."""

import json
import re
import string
from pathlib import Path

import pytest

from app.contracts.models import Draft
from app.understand import replies

HERO = Path(__file__).resolve().parents[1] / "fixtures" / "hero_draft.json"


def test_done_test_hero_confirm():
    draft = Draft.model_validate(json.loads(HERO.read_text(encoding="utf-8")))
    assert replies.confirm(draft) == (
        "Ramesh bhai, ₹450 cash jama, 2 peti tel udhaar, ₹3,700. Baaki ₹4,500 thase. Sahi chhe?"
    )


@pytest.mark.parametrize(
    "paise, text",
    [
        (0, "₹0"), (45000, "₹450"), (370000, "₹3,700"), (450000, "₹4,500"), (125000, "₹1,250"),
        (12500000, "₹1,25,000"), (1000000000, "₹1,00,00,000"), (1250, "₹12.50"), (-20000, "-₹200"),
    ],
)
def test_money_indian_grouping(paise, text):
    assert replies.money(paise) == text


def test_every_template_has_four_forms():
    for key, forms in replies.T.items():
        assert set(forms) == set(replies.FORMS), key


def _filled(template: str) -> str:
    names = [f for _, f, _, _ in string.Formatter().parse(template) if f]
    return template.format(**{n: "₹1,25,000" if n in {"amount", "balance", "cash", "upi", "given", "collected"}
                              else "Ramesh bhai " for n in names})


def test_every_reply_is_under_20_words():
    for key, forms in replies.T.items():
        for lang, template in forms.items():
            words = len(re.findall(r"\S+", _filled(template)))
            assert words < 20, (key, lang, words)


def test_same_placeholders_in_every_form():
    for key, forms in replies.T.items():
        fields = {lang: {f for _, f, _, _ in string.Formatter().parse(t) if f} for lang, t in forms.items()}
        assert len({frozenset(v) for v in fields.values()}) == 1, (key, fields)


def test_confirm_in_each_form():
    draft = Draft.model_validate(json.loads(HERO.read_text(encoding="utf-8")))
    aliases = ["ramesh", "રમેશ", "રમેશભાઈ", "रमेश", "रमेश भाई"]
    gu = replies.confirm(draft.model_copy(update={"language": "gu-Gujr"}), aliases=aliases)
    assert gu.startswith("રમેશભાઈ, ₹450 રોકડા જમા, 2 પેટી તેલ ઉધાર, ₹3,700.") and "બાકી ₹4,500 થશે" in gu
    hi = replies.confirm(draft.model_copy(update={"language": "hi"}), aliases=aliases)
    assert hi.startswith("रमेश भाई, ₹450 नकद जमा, 2 पेटी तेल उधार") and hi.endswith("सही है?")
    en = replies.confirm(draft.model_copy(update={"language": "en"}))
    assert en == "Ramesh bhai, ₹450 in cash paid, 2 cartons oil on credit, ₹3,700. Balance will be ₹4,500. Is that right?"


def test_advance_and_low_stock():
    draft = Draft.model_validate(json.loads(HERO.read_text(encoding="utf-8")))
    advance = draft.model_copy(update={"balance_after_paise": -20000})
    assert replies.confirm(advance).endswith("₹200 advance jama thase. Sahi chhe?")
    assert replies.confirm(draft, low_stock=(1, "peti")).endswith("Stock ma 1 j peti chhe. Chhata save karu?")
    en = draft.model_copy(update={"language": "en"})
    assert replies.confirm(en, low_stock=(2, "peti")).endswith("Only 2 cartons in stock. Save anyway?")


def test_saved_and_balance_answers():
    assert replies.saved("gu-Latn", "Ramesh Bhai", 450000) == "Save thai gayu. Ramesh bhai nu baaki ₹4,500."
    assert replies.saved("gu-Latn") == "Save thai gayu."
    assert replies.balance_answer("Suresh Patel", 0, "gu-Latn") == "Suresh Patel nu kai baaki nathi."
    assert replies.balance_answer("Ramesh Bhai", 125000, "en") == "Ramesh bhai owes ₹1,250."


def test_questions():
    assert replies.ask("items", "gu-Latn", customer="Ramesh Bhai") == "Ramesh bhai ne kai item ane ketli quantity aapi?"
    assert replies.ask("pack_size:p_rice:bori", "gu-Latn", product="chokha", unit="bori", base_unit="g") == (
        "1 bori chokha ketla kilo?"
    )
    assert replies.ask("payment.amount_paise", "gu-Latn", amount_paise=45000) == "Tame ₹450 kidhu? Sachi rakam bolo."
    assert replies.choose(["Ramesh Patel", "Ramesh Shah"], "gu-Latn") == "Ramesh Patel ke Ramesh Shah?"


def test_unknown_language_falls_back_to_gujarati():
    assert replies.say("saved", None) == "Save thai gayu."
