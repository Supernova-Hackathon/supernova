"""Provider router (task A3.1)."""

import logging
import time

import pytest

from app.config import get_settings
from app.providers import router
from app.providers.base import ProviderError

FAKE_KEY = "sk-test-FAKE0123456789abcdef"


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", FAKE_KEY)
    get_settings.cache_clear()


def test_default_chains():
    s = get_settings()
    assert (s.stt_chain, s.llm_chain, s.tts_chain) == (("openai", "browser"), ("openai", "rules"), ("browser",))


def test_no_key_status_is_keyless(client):
    body = client.get("/api/status").json()
    assert [body[c]["active"] for c in ("stt", "llm", "tts")] == ["browser", "rules", "browser"]
    assert body["llm"]["chain"] == ["openai", "rules"]


def test_key_status_is_openai(client, with_key):
    body = client.get("/api/status").json()
    assert [body[c]["active"] for c in ("stt", "llm", "tts")] == ["openai", "openai", "browser"]


def test_no_key_skips_openai_without_calling_it():
    called = []
    out = router.run("llm", {"openai": lambda: called.append(1), "rules": lambda: "rules-result"})
    assert (out.provider, out.value, called) == ("rules", "rules-result", [])


def test_error_falls_back_to_rules(with_key):
    """Done test: with a fake key and no network, a turn falls back to rules."""

    def no_network():
        raise ConnectionError("network is down")

    out = router.run("llm", {"openai": no_network, "rules": lambda: "parsed"})
    assert (out.provider, out.value, out.failures) == ("rules", "parsed", [("openai", "provider_error")])


def test_timeout_falls_back(with_key, monkeypatch):
    monkeypatch.setitem(router.TIMEOUTS, "llm", 0.05)
    out = router.run("llm", {"openai": lambda: time.sleep(0.5), "rules": lambda: "parsed"})
    assert out.provider == "rules" and out.failures == [("openai", "timeout")]


def test_failed_provider_cools_down(with_key):
    calls = []

    def broken():
        calls.append(1)
        raise ProviderError("provider_error")

    router.run("llm", {"openai": broken, "rules": lambda: "x"})
    assert router.active("llm") == "rules"
    router.run("llm", {"openai": broken, "rules": lambda: "x"})
    assert len(calls) == 1  # the second turn did not wait on the dead provider
    router.reset_health()
    assert router.active("llm") == "openai"


def test_client_side_provider_stops_the_chain():
    out = router.run("stt", {"openai": lambda: "text"})
    assert out.provider == "browser" and out.client_side and out.value is None


def test_last_provider_is_kept_when_it_fails(with_key, monkeypatch):
    monkeypatch.setenv("LLM_CHAIN", "openai")
    get_settings.cache_clear()

    def broken():
        raise ProviderError("timeout")

    with pytest.raises(ProviderError) as e:
        router.run("llm", {"openai": broken})
    assert e.value.reason == "timeout"
    assert router.active("llm") == "openai"  # the last provider is never cooled down out of the chain


def test_keyed_only_chain_without_key_uses_the_keyless_fallback(monkeypatch):
    monkeypatch.setenv("LLM_CHAIN", "openai")
    get_settings.cache_clear()
    assert router.active("llm") == "rules"


def test_one_log_line_per_call(with_key, caplog):
    caplog.set_level(logging.INFO, logger="khata.providers")

    def broken():
        raise RuntimeError(f"bad key {FAKE_KEY}")

    router.run("llm", {"openai": broken, "rules": lambda: "x"})
    lines = [r.getMessage() for r in caplog.records if r.name == "khata.providers"]
    assert len(lines) == 2
    assert "capability=llm provider=openai result=provider_error:RuntimeError ms=" in lines[0]
    assert "capability=llm provider=rules result=ok ms=" in lines[1]
    assert all(FAKE_KEY not in line for line in lines)
