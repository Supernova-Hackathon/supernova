"""The key and phone numbers never leak (task A3.5).

Done test: the fake key value does not appear in any response, log line or frontend file.
"""

import logging
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.providers import router
from app.providers.stt import openai as stt_openai

FAKE_KEY = "sk-test-FAKE0123456789abcdefLEAKCHECK"
REPO = Path(__file__).resolve().parents[3]
FRONTEND = REPO / "frontend"
KEY_PATTERN = re.compile(r"sk-[A-Za-z0-9_-]{16,}")


@pytest.fixture
def leaky_env(monkeypatch, db, caplog):
    """A fake key, every log level captured, and a client that turns server errors into 500s."""
    monkeypatch.setenv("OPENAI_API_KEY", FAKE_KEY)
    get_settings.cache_clear()
    caplog.set_level(logging.DEBUG)
    from app.main import app

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def all_logs(caplog) -> str:
    return "\n".join(f"{r.name} {r.getMessage()} {r.exc_text or ''}" for r in caplog.records)


def test_key_in_no_response_and_no_log(leaky_env, caplog, monkeypatch):
    c = leaky_env
    responses = [
        c.get("/api/status"),
        c.get("/api/health"),
        c.get("/api/no-such-route"),  # 404
        c.post("/api/status"),  # 405
        c.post("/api/transcribe"),  # 422: no audio
        c.post("/api/transcribe", files={"audio": ("a.txt", b"x", "text/plain")}),  # 400
        c.post("/api/transcribe", files={"audio": ("a.webm", b"0" * (10 * 1024 * 1024 + 1), "audio/webm")}),  # 413
        c.get("/api/customers/c_nobody"),
    ]

    # The OpenAI call fails with an error message that holds the key: the route must not repeat it.
    def leaky_client(settings):
        def create(**kwargs):
            raise RuntimeError(f"Incorrect API key provided: {settings.openai_api_key}")

        return SimpleNamespace(audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create)))

    monkeypatch.setattr(stt_openai, "_client", leaky_client)
    responses.append(c.post("/api/transcribe", files={"audio": ("a.webm", b"\x1a\x45\xdf\xa3", "audio/webm")}))

    # An unhandled error whose message holds the key: the 500 handler logs the type only.
    from app.api.routes import system

    def explode(settings):
        raise RuntimeError(f"boom {FAKE_KEY}")

    monkeypatch.setattr(system, "build_status", explode)
    responses.append(c.get("/api/status"))

    codes = [r.status_code for r in responses]
    assert codes == [200, 200, 404, 405, 422, 400, 413, 404, 200, 500]
    assert responses[8].json()["use_browser"] is True
    for r in responses:
        assert FAKE_KEY not in r.text
        assert FAKE_KEY not in str(r.headers)
    assert FAKE_KEY not in all_logs(caplog)
    assert "provider call capability=stt provider=openai result=provider_error:ProviderError" in all_logs(caplog)


def test_settings_repr_hides_the_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", FAKE_KEY)
    get_settings.cache_clear()
    assert FAKE_KEY not in repr(get_settings()) and FAKE_KEY not in str(get_settings())


@pytest.mark.parametrize(
    "line, masked",
    [
        ("customer phone 9876543210 saved", "customer phone 98XXXXXX10 saved"),
        ("call +91 98765 43210", "call 98XXXXXX10"),
        ("wa.me/919876543210", "wa.me/98XXXXXX10"),
        ("amount 45000 paise, qty 2", "amount 45000 paise, qty 2"),
    ],
)
def test_phone_numbers_are_masked_in_every_log_line(caplog, line, masked):
    router.install_log_masking()
    caplog.set_level(logging.INFO)
    logging.getLogger("khata.anything").info("%s", line)
    logging.getLogger("uvicorn.access").info(line)
    messages = [r.getMessage() for r in caplog.records]
    assert messages == [masked, masked]


def test_no_phone_number_goes_to_openai():
    """The transcription vocabulary and the LLM messages are stripped (see test_speech / test_llm_providers)."""
    assert router.strip_phones("Ramesh 9876543210 ne 450 aapya") == "Ramesh ne 450 aapya"
    assert stt_openai.clean_vocabulary(["Ramesh", "9876543210"]) == ["Ramesh"]


def _frontend_files() -> list[Path]:
    roots = [FRONTEND / "dist", FRONTEND / "build", FRONTEND / "src", FRONTEND / "public"]
    return [p for root in roots if root.is_dir() for p in root.rglob("*") if p.is_file()]


@pytest.mark.skipif(not FRONTEND.is_dir(), reason="no frontend/ yet (Person C)")
def test_frontend_files_hold_no_key():
    files = _frontend_files()
    assert files, "frontend/ exists but has no dist, build, src or public files"
    for path in files:
        text = path.read_bytes().decode("utf-8", errors="ignore")
        assert FAKE_KEY not in text, path
        assert "OPENAI_API_KEY" not in text, f"{path} names the key variable; the key stays in the backend"
        assert not KEY_PATTERN.search(text), f"{path} holds something that looks like an OpenAI key"
