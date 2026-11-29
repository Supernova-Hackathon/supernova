"""Speech-to-text forms the rule parser must read (task B3.5)."""

import json
from pathlib import Path

import pytest

from app.contracts.models import ExtractionResult
from app.understand.compare import diff
from app.understand.lexicon import lookup
from app.understand.normalize import normalize
from app.understand.numbers import parse_value
from app.understand.rules_parser import parse

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "transcripts.json"
ROWS = json.loads(FIXTURE.read_text(encoding="utf-8"))["transcripts"]


@pytest.mark.parametrize("row", ROWS, ids=[f'{r["id"]}-{r["form"]}' for r in ROWS])
def test_done_test_each_transcript_gives_the_expected_extraction(row):
    ExtractionResult.model_validate(row["expected"])
    got = parse(row["text"])
    assert diff(got, row["expected"]) == {}
    assert got.language == row["expected"]["language"]


# --- one test per form ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, value",
    [("ચારસો પચાસ", 450), ("chaarso pachaas", 450), ("पांचसौ", 500), ("behazaar", 2000), ("ત્રણસો", 300)],
)
def test_multiplier_glued_to_the_number(text, value):
    assert parse_value(text) == value


def test_glued_split_leaves_other_words_alone():
    assert normalize("paiso Ramesh so").tokens == ["paiso", "ramesh", "so"]


@pytest.mark.parametrize("text, value", [("દો પેટી", 2), ("बे हजार", 2000), ("તીન સૌ", 300)])
def test_number_word_written_in_the_other_script(text, value):
    assert parse_value(text) == value


@pytest.mark.parametrize("word", ["કેશ", "केश", "kesh"])
def test_cash_in_any_script(word):
    assert lookup(word).id == "cash"


@pytest.mark.parametrize("word", ["જીપે", "फोनपे", "પેટીએમ"])
def test_upi_apps_in_script(word):
    assert lookup(word).id == "upi"


def test_comma_and_danda_split_clauses():
    assert normalize("aapya, 2 peti tel").breaks == [1]
    assert normalize("जमा किए। 2 पेटी").breaks == [2]
    assert normalize("1,850 aapya").breaks == []  # a comma inside a number is not a break
    e = parse("Ramesh bhai e 450 cash aapya, 2 peti tel udhaar")
    assert e.intent == "mixed" and e.payment.amount_paise == 45000 and e.items[0].qty == 2


def test_gujarati_speech_in_devanagari_is_gujarati():
    assert normalize("रमेशभाई ए 450 रूपिया आप्या").language == "gu-Gujr"
    assert normalize("रमेश भाई ने 500 रुपये जमा किए").language == "hi"


@pytest.mark.parametrize("text", ["Rs. 500/-", "Rs.500", "₹ 500", "500/-", "INR 500"])
def test_money_marks(text):
    assert parse_value(text) == 500
