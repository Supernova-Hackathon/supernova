"""The 40-sentence test set validates (task B1.6).

Uses `contracts.models.ExtractionResult` (A1.1) when it exists; until then checks the shape of
PLAN.md section 6.1 by hand.
"""

import json
from collections import Counter
from pathlib import Path

import pytest

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "utterances.json"
ROWS = json.loads(FIXTURE.read_text(encoding="utf-8"))["utterances"]

INTENTS = {"payment", "credit_sale", "cash_sale", "mixed", "restock", "query_balance", "query_day", "query_stock"}
LANGUAGES = {"gu-Gujr", "gu-Latn", "hi", "en"}
UNITS = {"peti", "bori", "kg", "gram", "litre", "packet", "dabba", "piece"}

try:
    from contracts.models import ExtractionResult  # type: ignore
except ImportError:  # A1.1 not merged yet
    ExtractionResult = None


def test_counts():
    assert len(ROWS) == 40
    groups = Counter(r["group"] for r in ROWS)
    assert groups == {"gu-Latn": 10, "gu-Gujr": 10, "hi": 8, "en": 4, "mixed": 8}
    intents = Counter(r["expected"]["intent"] for r in ROWS)
    assert set(intents) == INTENTS
    assert min(intents.values()) >= 3


def test_ids_unique():
    assert len({r["id"] for r in ROWS}) == len(ROWS)


def test_plan_scenarios_present():
    scenarios = {r["scenario"] for r in ROWS if r["scenario"]}
    assert {1, 2, 3, 4, 5, 6, 7} <= scenarios


def test_hero_sentence_is_fixture_one():
    hero = next(r for r in ROWS if r["scenario"] == 3)["expected"]
    assert hero["customer"]["match_id"] == "c_ramesh"
    assert hero["payment"] == {"amount_paise": 45000, "mode": "cash", "confidence": 0.9}
    assert [(i["product_id"], i["qty"], i["unit"]) for i in hero["items"]] == [("p_oil", 2, "peti")]


def _check_shape(e: dict) -> None:
    assert set(e) == {
        "intent", "customer", "payment", "items", "stated_total_paise", "missing", "uncertain", "language", "parser",
    }
    assert e["intent"] in INTENTS
    assert e["language"] in LANGUAGES
    assert e["parser"] in {"rules", "bedrock"}
    if e["customer"] is not None:
        c = e["customer"]
        assert set(c) == {"text", "match_id", "candidates", "confidence"}
        assert c["match_id"] is None or c["match_id"].startswith("c_")
    if e["payment"] is not None:
        p = e["payment"]
        assert set(p) == {"amount_paise", "mode", "confidence"}
        assert p["amount_paise"] is None or type(p["amount_paise"]) is int
        assert p["mode"] in {None, "cash", "upi"}
    for it in e["items"]:
        assert set(it) == {"text", "product_id", "qty", "unit", "confidence"}
        assert it["product_id"] is None or it["product_id"].startswith("p_")
        assert it["qty"] is None or type(it["qty"]) is int
        assert it["unit"] is None or it["unit"] in UNITS
    assert e["stated_total_paise"] is None or type(e["stated_total_paise"]) is int
    assert isinstance(e["missing"], list) and isinstance(e["uncertain"], list)


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
def test_expected_validates(row):
    if ExtractionResult is not None:
        ExtractionResult.model_validate(row["expected"])
    else:
        _check_shape(row["expected"])
