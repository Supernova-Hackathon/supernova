"""OpenAI structured-output client and the rules provider (task A3.4). No network: the SDK client is faked."""

from types import SimpleNamespace

import httpx
import openai
import pytest
from pydantic import BaseModel, ConfigDict

from app.config import get_settings
from app.contracts.models import ExtractionResult
from app.providers import router
from app.providers.base import ProviderError
from app.providers.llm import openai as llm_openai
from app.providers.llm import rules as llm_rules

FAKE_KEY = "sk-test-FAKE0123456789abcdef"
HERO = "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"
REQUEST = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")


class Slots(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer: str
    amount_rupees: int


def completion(parsed=None, refusal=None):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(parsed=parsed, refusal=refusal))])


class FakeClient:
    def __init__(self, *results):
        self.calls: list[dict] = []
        self._results = list(results)
        self.chat = SimpleNamespace(completions=SimpleNamespace(parse=self._parse))

    def _parse(self, **kwargs):
        self.calls.append(kwargs)
        result = self._results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", FAKE_KEY)
    get_settings.cache_clear()
    llm_openai._NO_TEMPERATURE.clear()


@pytest.fixture
def fake_openai(monkeypatch, with_key):
    def install(*results):
        fake = FakeClient(*results)
        monkeypatch.setattr(llm_openai, "_client", lambda settings: fake)
        return fake

    return install


def test_valid_output_returns_the_model(fake_openai):
    fake = fake_openai(completion(Slots(customer="Ramesh", amount_rupees=450)))
    out = llm_openai.extract_structured("system", "user", Slots)
    assert out == Slots(customer="Ramesh", amount_rupees=450)
    call = fake.calls[0]
    assert call["response_format"] is Slots and call["temperature"] == 0
    assert call["model"] == get_settings().openai_llm_model


def test_model_env_variable_is_used(fake_openai, monkeypatch):
    monkeypatch.setenv("OPENAI_LLM_MODEL", "gpt-test-model")
    get_settings.cache_clear()
    fake = fake_openai(completion(Slots(customer="x", amount_rupees=1)))
    llm_openai.extract_structured("s", "u", Slots)
    assert fake.calls[0]["model"] == "gpt-test-model"


def test_temperature_rejected_is_retried_without_it(fake_openai):
    rejected = openai.BadRequestError(
        "Unsupported parameter: 'temperature'", response=httpx.Response(400, request=REQUEST), body=None
    )
    fake = fake_openai(rejected, completion(Slots(customer="x", amount_rupees=1)), completion(Slots(customer="y", amount_rupees=2)))
    llm_openai.extract_structured("s", "u", Slots)
    llm_openai.extract_structured("s", "u", Slots)
    assert [("temperature" in c) for c in fake.calls] == [True, False, False]


@pytest.mark.parametrize(
    "result, detail",
    [
        (completion(refusal="I can't help with that"), "refusal"),
        (completion(parsed=None), "no parsed output"),
        (completion(parsed={"customer": "x"}), "invalid output"),
        (openai.APIConnectionError(request=REQUEST), "APIConnectionError"),
        (openai.InternalServerError("boom", response=httpx.Response(500, request=REQUEST), body=None), "InternalServerError"),
    ],
)
def test_failures_raise_provider_error(fake_openai, result, detail):
    fake_openai(result)
    with pytest.raises(ProviderError) as e:
        llm_openai.extract_structured("s", "u", Slots)
    assert (e.value.reason, e.value.detail) == ("provider_error", detail)


def test_timeout_raises_timeout(fake_openai):
    fake_openai(openai.APITimeoutError(request=REQUEST))
    with pytest.raises(ProviderError) as e:
        llm_openai.extract_structured("s", "u", Slots)
    assert e.value.reason == "timeout"


def test_no_key_raises_key_not_set():
    with pytest.raises(ProviderError) as e:
        llm_openai.extract_structured("s", "u", Slots)
    assert e.value.reason == "key_not_set"


def test_phone_numbers_never_reach_openai(fake_openai):
    fake = fake_openai(completion(Slots(customer="x", amount_rupees=1)))
    llm_openai.extract_structured("Customers: Ramesh (9876543210)", "Ramesh +91 98765 43210 ne 450 aapya", Slots)
    sent = " ".join(m["content"] for m in fake.calls[0]["messages"])
    assert "9876543210" not in sent and "98765" not in sent and "450" in sent


def test_rules_provider_parses_and_never_fails(monkeypatch):
    assert llm_rules.extract(HERO).intent == "mixed"

    def broken(*args):
        raise RuntimeError("bug")

    monkeypatch.setattr(llm_rules.rules_parser, "parse", broken)
    out = llm_rules.extract(HERO)
    assert (out.intent, out.missing, out.parser) == (None, ["intent"], "rules")


def test_no_key_router_uses_rules():
    """Done test: with no key, the router uses rules."""
    out = router.run(
        "llm",
        {"openai": lambda: llm_openai.extract_structured("s", HERO, ExtractionResult), "rules": lambda: llm_rules.extract(HERO)},
    )
    assert out.provider == "rules" and out.value.parser == "rules"


def test_fake_key_and_no_network_falls_back_to_rules(fake_openai):
    """A3.1 done test: with a fake key and no network, a turn falls back to rules."""
    fake_openai(openai.APIConnectionError(request=REQUEST))
    out = router.run(
        "llm",
        {"openai": lambda: llm_openai.extract_structured("s", HERO, ExtractionResult), "rules": lambda: llm_rules.extract(HERO)},
    )
    assert out.provider == "rules" and out.failures == [("openai", "provider_error")]
    assert out.value.intent == "mixed"
