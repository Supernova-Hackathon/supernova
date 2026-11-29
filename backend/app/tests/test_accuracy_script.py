"""The accuracy script (task B3.6). Done test: it prints a percentage per parser and language form."""

import importlib.util
import io
import sys
from pathlib import Path

import pytest

from app.config import get_settings
from app.providers.base import ProviderError
from app.providers.llm import openai as llm

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "accuracy.py"


@pytest.fixture
def accuracy(monkeypatch):
    spec = importlib.util.spec_from_file_location("accuracy", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "accuracy", module)  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


def run(accuracy, *argv):
    out = io.StringIO()
    code = accuracy.main(list(argv), out=out)
    return code, out.getvalue()


def test_done_test_rules_percentage_per_language_form(accuracy):
    code, text = run(accuracy)
    assert code == 0
    assert "OPENAI_API_KEY not set" in text
    for form in ("gu-Latn", "gu-Gujr", "hi", "en", "mixed", "stt gu-Gujr"):
        assert any(line.startswith(form) and "%" in line for line in text.splitlines()), form
    assert "rules: 100% — meets the 85% target" in text


def test_with_a_key_each_model_gets_a_column(accuracy, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    get_settings.cache_clear()
    calls = []

    def broken(system, user, schema, *, model=None, settings=None):
        calls.append(model)
        raise ProviderError("timeout")

    monkeypatch.setattr(llm, "extract_structured", broken)
    try:
        code, text = run(accuracy, "--set", "utterances", "--model", "model-a", "--model", "model-b")
    finally:
        get_settings.cache_clear()
    header = text.splitlines()[0]
    assert "rules" in header and "openai model-a" in header and "openai model-b" in header
    assert "openai model-a: 0% — BELOW the 95% target" in text
    assert "error: ('timeout', '')" in text  # a failed call is a miss, not a silent fallback
    assert set(calls) == {"model-a", "model-b"} and len(calls) == 80


def test_fail_under(accuracy, monkeypatch):
    def worse(text, customers=None, products=None):
        from app.contracts.models import ExtractionResult
        return ExtractionResult(intent=None, missing=["intent"], language="gu-Latn", parser="rules")

    monkeypatch.setattr(accuracy.rules_parser, "parse", worse)
    code, text = run(accuracy, "--rules-only", "--fail-under", "85")
    assert code == 1 and "rules: 0% — BELOW" in text and "FAIL u01" in text


def test_score_rounds_half_up(accuracy):
    s = accuracy.Score("rules")
    case = accuracy.Case("x", "f", "t", {})
    s.add(case, True, {})
    s.add(case, False, {})
    s.add(case, False, {})
    assert s.pct() == 33
