"""OpenAI parser (task B3.3). The client is mocked: these tests pass with no key and no network."""

import json
import re
from pathlib import Path

import pytest

from app.config import get_settings
from app.contracts.models import ExtractionResult
from app.ledger import repo
from app.providers import router as providers
from app.providers.base import ProviderError
from app.providers.llm import openai as llm
from app.understand import compare, dialog, openai_parser
from app.understand.openai_parser import LlmExtraction, LlmItem
from app.understand.rules_parser import parse as rules_parse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SEED = json.loads((FIXTURES / "seed.json").read_text(encoding="utf-8"))
HERO = "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"
HERO_OUT = LlmExtraction(
    intent="mixed", customer_name="Ramesh bhai", payment_amount_rupees=450, payment_mode="cash",
    items=[LlmItem(text="2 peti tel", product_id="p_oil", qty=2, unit="peti")], stated_total_rupees=None,
)


def fake(out=None, error: Exception | None = None, seen: list | None = None):
    def call(system, user, schema, *, model=None, settings=None):
        if seen is not None:
            seen.append({"system": system, "user": user, "schema": schema, "model": model})
        if error:
            raise error
        return out
    return call


def test_done_test_hero_gives_the_same_extraction_as_rules(monkeypatch):
    monkeypatch.setattr(llm, "extract_structured", fake(HERO_OUT))
    got = openai_parser.parse(HERO, SEED["customers"], SEED["products"])
    assert got.parser == "openai"
    assert compare.same(got, rules_parse(HERO))
    expected = ExtractionResult.model_validate_json((FIXTURES / "hero_extraction.json").read_text(encoding="utf-8"))
    assert compare.same(got, expected)


def test_prompt_has_names_and_words_but_no_phone_balance_or_price(monkeypatch):
    seen = []
    monkeypatch.setattr(llm, "extract_structured", fake(HERO_OUT, seen=seen))
    customers = [dict(c, phone="9876543210") for c in SEED["customers"]]
    openai_parser.parse(HERO, customers, SEED["products"])
    system, user = seen[0]["system"], seen[0]["user"]
    assert user == HERO  # the original transcript, not translated
    assert "Ramesh Bhai" in system and "p_oil" in system and "તેલ" in system
    assert "X ne" in system and "payment from X" in system
    assert "9876543210" not in system
    shop_part = system.split("## The shop's customers", 1)[1]  # the part made from shop data
    numbers_in_prompt = set(re.findall(r"\d+", shop_part.replace(",", "")))
    money = [c["balancePaise"] for c in SEED["customers"]] + [p["pricePaise"] for p in SEED["products"]]
    for paise in (m for m in money if m):
        assert str(paise) not in numbers_in_prompt and str(paise // 100) not in numbers_in_prompt


def test_schema_is_strict():
    schema = LlmExtraction.model_json_schema()
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(LlmExtraction.model_fields)
    item = schema["$defs"]["LlmItem"]
    assert item["additionalProperties"] is False and set(item["required"]) == set(LlmItem.model_fields)
    assert not {"total", "balance", "balance_after"} & set(LlmExtraction.model_fields)


def test_name_runs_through_match_again(monkeypatch):
    out = HERO_OUT.model_copy(update={"customer_name": "Rames"})
    monkeypatch.setattr(llm, "extract_structured", fake(out))
    got = openai_parser.parse(HERO, SEED["customers"], SEED["products"])
    assert got.customer.match_id == "c_ramesh"


def test_unknown_product_id_is_matched_from_the_words(monkeypatch):
    out = HERO_OUT.model_copy(update={"items": [LlmItem(text="2 peti tel", product_id="p_cooking_oil", qty=2, unit="box")]})
    monkeypatch.setattr(llm, "extract_structured", fake(out))
    got = openai_parser.parse(HERO, SEED["customers"], SEED["products"])
    assert (got.items[0].product_id, got.items[0].unit) == ("p_oil", "peti")
    assert "items[0].product_id" in got.uncertain


def test_missing_fields_are_computed_by_code(monkeypatch):
    out = LlmExtraction(intent="credit_sale", customer_name="Ramesh", payment_amount_rupees=None, payment_mode=None,
                        items=[], stated_total_rupees=None)
    monkeypatch.setattr(llm, "extract_structured", fake(out))
    got = openai_parser.parse("Ramesh ne udhaar aapyu", SEED["customers"], SEED["products"])
    assert got.missing == ["items"]


@pytest.mark.parametrize("bad", [{"payment_amount_rupees": -5}, {"items": [LlmItem(text="x", product_id="p_oil", qty=0, unit=None)]}])
def test_impossible_values_raise(monkeypatch, bad):
    monkeypatch.setattr(llm, "extract_structured", fake(HERO_OUT.model_copy(update=bad)))
    with pytest.raises(ProviderError):
        openai_parser.parse(HERO, SEED["customers"], SEED["products"])


# --- through the turn route ------------------------------------------------------------------------


@pytest.fixture
def keyed(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    get_settings.cache_clear()
    providers.reset_health()
    dialog.reset()
    yield
    get_settings.cache_clear()
    providers.reset_health()


def test_with_a_key_the_turn_uses_openai(client, keyed, monkeypatch):
    monkeypatch.setattr(llm, "extract_structured", fake(HERO_OUT))
    body = client.post("/api/turn", json={"text": HERO}).json()
    assert body["action"] == "confirm" and body["draft"]["parser"] == "openai"
    assert body["draft"]["balance_after_paise"] == 450000  # the amounts are still code


@pytest.mark.parametrize("error", [ProviderError("provider_error", "invalid output"), ProviderError("timeout"), RuntimeError("boom")])
def test_done_test_a_broken_response_uses_rules(client, keyed, monkeypatch, error):
    monkeypatch.setattr(llm, "extract_structured", fake(error=error))
    body = client.post("/api/turn", json={"text": HERO}).json()
    assert body["action"] == "confirm" and body["draft"]["parser"] == "rules"


def test_with_no_key_openai_is_never_called(client, monkeypatch):
    seen = []
    monkeypatch.setattr(llm, "extract_structured", fake(HERO_OUT, seen=seen))
    body = client.post("/api/turn", json={"text": HERO}).json()
    assert body["draft"]["parser"] == "rules" and seen == []
    assert repo.get_customer("c_ramesh").balance_paise == 125000
