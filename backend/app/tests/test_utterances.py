"""The 40-sentence test set validates against the ExtractionResult contract (task B1.6)."""

import json
from collections import Counter
from pathlib import Path

import pytest

from app.contracts.models import ExtractionResult

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "utterances.json"
ROWS = json.loads(FIXTURE.read_text(encoding="utf-8"))["utterances"]

INTENTS = {"payment", "credit_sale", "cash_sale", "mixed", "restock", "query_balance", "query_day", "query_stock"}
UNITS = {"peti", "bori", "kg", "gram", "litre", "packet", "dabba", "piece"}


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


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
def test_expected_validates(row):
    ExtractionResult.model_validate(row["expected"])
    units = {i["unit"] for i in row["expected"]["items"]} - {None}
    assert units <= UNITS
