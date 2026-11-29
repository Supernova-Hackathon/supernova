import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.contracts import models as m

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_each_model_imports_and_has_schema():
    for model in m.ALL_MODELS:
        assert model.model_json_schema()["title"] == model.__name__


def test_fixture_1_draft_validates():
    draft = m.Draft.model_validate(load("hero_draft.json"))
    before = draft.customer.balance_before_paise
    payment = sum(line.amount_paise for line in draft.lines if line.kind == "payment")
    credit = sum(line.amount_paise for line in draft.lines if line.kind == "credit_sale")
    assert before - payment + credit == draft.balance_after_paise == 450000
    assert draft.stock_changes[0].after == 18


def test_extraction_example_validates():
    result = m.ExtractionResult.model_validate(load("hero_extraction.json"))
    assert result.parser == "rules"


def test_turn_and_transcribe_examples_validate():
    m.TurnRequest.model_validate(
        {
            "text": "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu",
            "language_hint": "gu-IN",
            "source": "voice",
            "stt_provider": "openai",
            "stt_confidence": 0.91,
            "low_confidence_tokens": [],
            "draft_id": None,
        }
    )
    m.TurnResponse.model_validate(
        {"action": "confirm", "language": "gu-Latn", "say": "Sahi chhe?", "draft": load("hero_draft.json")}
    )
    m.TranscribeResponse.model_validate(
        {
            "text": None,
            "language": None,
            "confidence": None,
            "low_confidence_tokens": [],
            "provider": "browser",
            "use_browser": True,
            "reason": "key_not_set",
        }
    )


@pytest.mark.parametrize("bad", [12.5, "45000", 450.0])
def test_money_must_be_integer(bad):
    data = load("hero_draft.json")
    data["balance_after_paise"] = bad
    with pytest.raises(ValidationError):
        m.Draft.model_validate(data)


def test_unknown_field_is_refused():
    with pytest.raises(ValidationError):
        m.TurnRequest.model_validate({"text": "haan", "extra": 1})


def test_parser_and_stt_provider_values():
    data = load("hero_draft.json")
    for parser, stt, ok in [("openai", "browser", True), ("ai", "typed", False), ("rules", "wispr", False)]:
        data["parser"], data["stt_provider"] = parser, stt
        if ok:
            m.Draft.model_validate(data)
        else:
            with pytest.raises(ValidationError):
                m.Draft.model_validate(data)


def test_confidence_range():
    with pytest.raises(ValidationError):
        m.ExtractedPayment.model_validate({"amount_paise": 100, "confidence": 1.5})


def test_schema_files_are_current():
    schema_dir = Path(m.__file__).parent / "schema"
    for model in m.ALL_MODELS:
        path = schema_dir / f"{model.__name__}.json"
        assert path.exists(), f"run python -m app.contracts.export_schema ({path.name} missing)"
        assert json.loads(path.read_text(encoding="utf-8")) == model.model_json_schema()
