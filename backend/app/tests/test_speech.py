"""POST /api/transcribe and the OpenAI transcription client (task A3.2). No network: the SDK client is faked."""

import io
import math
import wave
from types import SimpleNamespace

import pytest

from app.config import get_settings
from app.providers.stt import openai as stt_openai

FAKE_KEY = "sk-test-FAKE0123456789abcdef"
HERO = "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"


def wav_bytes(seconds: float, rate: int = 8000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(rate)
        w.writeframes(b"\x80" * int(seconds * rate))
    return buf.getvalue()


class FakeClient:
    """Stands in for openai.OpenAI. Records each create() call."""

    def __init__(self, result=None, error: Exception | None = None):
        self.calls: list[dict] = []
        self._result, self._error = result, error
        self.audio = SimpleNamespace(transcriptions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        return self._result


def lp(token: str, p: float):
    return SimpleNamespace(token=token, logprob=math.log(p), bytes=None)


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", FAKE_KEY)
    get_settings.cache_clear()


@pytest.fixture
def fake_openai(monkeypatch, with_key):
    def install(result=None, error=None):
        fake = FakeClient(result, error)
        monkeypatch.setattr(stt_openai, "_client", lambda settings: fake)
        return fake

    return install


def post(client, data: bytes = b"\x1a\x45\xdf\xa3 fake webm", name="clip.webm", **form):
    return client.post("/api/transcribe", files={"audio": (name, data, "audio/webm")}, data=form)


def test_no_key_returns_use_browser(seeded, client):
    res = post(client)
    assert res.status_code == 200
    assert res.json() == {
        "text": None, "language": None, "confidence": None, "low_confidence_tokens": [],
        "provider": "browser", "use_browser": True, "reason": "key_not_set",
    }


def test_too_large_is_413(seeded, client):
    res = post(client, data=b"0" * (10 * 1024 * 1024 + 1))
    assert res.status_code == 413 and res.json()["error"]["code"] == "audio_too_large"


def test_wav_over_60_seconds_is_413(seeded, client):
    res = post(client, data=wav_bytes(61), name="long.wav")
    assert res.status_code == 413


def test_client_duration_over_60_seconds_is_413(seeded, client):
    assert post(client, duration_ms="61000").status_code == 413


def test_unsupported_type_is_400(seeded, client):
    res = client.post("/api/transcribe", files={"audio": ("notes.txt", b"hello", "text/plain")})
    assert res.status_code == 400 and res.json()["error"]["code"] == "unsupported_audio"


def test_with_key_returns_text_and_confidence(seeded, client, fake_openai):
    fake = fake_openai(SimpleNamespace(text=HERO, logprobs=[lp("Ramesh", 0.95), lp(" 450", 0.3)], languages=None))
    res = post(client, language_hint="gu-IN")
    body = res.json()
    assert res.status_code == 200
    assert (body["text"], body["provider"], body["use_browser"]) == (HERO, "openai", False)
    assert body["confidence"] == pytest.approx(math.sqrt(0.95 * 0.3), abs=1e-3)
    assert body["low_confidence_tokens"] == ["450"]
    call = fake.calls[0]
    assert call["model"] == get_settings().openai_transcription_model
    assert call["file"][0] == "audio.webm"
    assert "Ramesh Bhai" in call["prompt"] and "language" not in call  # the chip is not sent until A3.3


def test_text_is_returned_as_written(seeded, client, fake_openai):
    gujarati = "રમેશભાઈએ ૪૫૦ આપ્યા"
    fake_openai(SimpleNamespace(text=gujarati, logprobs=None, languages=None))
    body = post(client).json()
    assert body["text"] == gujarati and body["confidence"] is None


def test_provider_error_returns_use_browser(seeded, client, fake_openai):
    fake_openai(error=ConnectionError("down"))
    body = post(client).json()
    assert (body["use_browser"], body["reason"]) == (True, "provider_error")


def test_timeout_returns_use_browser_timeout(seeded, client, fake_openai):
    import openai

    import httpx

    fake_openai(error=openai.APITimeoutError(request=httpx.Request("POST", "https://api.openai.com/v1/audio/transcriptions")))
    body = post(client).json()
    assert (body["use_browser"], body["reason"]) == (True, "timeout")


def test_model_env_variable_is_used(seeded, client, fake_openai, monkeypatch):
    monkeypatch.setenv("OPENAI_TRANSCRIPTION_MODEL", "whisper-1")
    get_settings.cache_clear()
    fake = fake_openai(SimpleNamespace(text="x", logprobs=None, languages=None))
    post(client)
    assert fake.calls[0]["model"] == "whisper-1" and "include" not in fake.calls[0]


def test_keyword_models_get_keywords_not_a_prompt():
    args = stt_openai.request_args("gpt-transcribe", ["Ramesh Bhai", "tel"], "gu")
    assert args == {"response_format": "json", "keywords": ["Ramesh Bhai", "tel"], "languages": ["gu"]}


def test_vocabulary_never_holds_a_phone_number():
    words = stt_openai.clean_vocabulary(["Ramesh Bhai", "Ramesh 9876543210", "+91 98765 43210", "tel"])
    assert words == ["Ramesh Bhai", "Ramesh", "tel"]


def test_language_is_detected_from_the_text_when_the_model_gives_none(seeded, client, fake_openai):
    """No language goes to the model, and none comes back: the route reads it from the text."""
    cases = {
        "મોહન ભાઈ કો દો પેકેટ દૂધ ઉધાર દિયા": "hi",  # Hindi speech written in Gujarati script
        "રમેશભાઈએ ૪૫૦ આપ્યા": "gu-Gujr",
        "Ramesh bhai ne 450 rupiya aapya": "gu-Latn",
        "Amit paid 1000 cash": "en",
    }
    for text, language in cases.items():
        fake = fake_openai(SimpleNamespace(text=text, logprobs=None, languages=None))
        body = post(client, language_hint="gu-IN").json()
        assert (body["text"], body["language"]) == (text, language)
        assert "language" not in fake.calls[0] and "languages" not in fake.calls[0]


def test_a_language_the_model_returns_is_kept(seeded, client, fake_openai):
    fake_openai(SimpleNamespace(text=HERO, logprobs=None, languages=[SimpleNamespace(code="gu")]))
    assert post(client).json()["language"] == "gu"


def test_the_prompt_is_a_sample_of_the_shops_speech_not_english_instructions(seeded, client, fake_openai):
    """A transcription model copies the prompt's language and script: it is not an instruction.
    English instructions pulled Gujarati and Hindi speech toward English; the prompt is now a code-mixed
    sample in Gujarati script, Devanagari and romanized words, with the shop's vocabulary."""
    fake = fake_openai(SimpleNamespace(text=HERO, logprobs=None, languages=None))
    post(client)
    prompt = fake.calls[0]["prompt"]
    assert any(0x0A80 <= ord(c) <= 0x0AFF for c in prompt)  # Gujarati script
    assert any(0x0900 <= ord(c) <= 0x097F for c in prompt)  # Devanagari
    assert "aapya" in prompt and "udhaar" in prompt  # romanized Gujarati
    for english_instruction in ("translate", "Speech may be", "Write each word", "Names and items"):
        assert english_instruction not in prompt
    assert "Ramesh Bhai" in prompt and "તેલ" in prompt  # the shop's names and product words
    assert "language" not in fake.calls[0]  # never forced: code-mixed speech is detected by the model
    assert stt_openai.request_args("gpt-4o-transcribe", [], None)["prompt"] == stt_openai.PROMPT


def test_product_words_come_before_customer_names(seeded):
    """A real shop has many customers and few products. Customers first filled the 60-word cap and no
    product word reached the model."""
    from app.api.routes.speech import vocabulary
    from app.ledger import repo

    for i in range(80):
        repo.create_customer(f"c_extra_{i}", f"Customer {i}", [f"customer {i}"])
    kept = stt_openai.clean_vocabulary(vocabulary())
    assert len(kept) == stt_openai.MAX_VOCABULARY
    for product_word in ("tel", "તેલ", "chokha", "ચોખા", "biscuit", "dudh", "दूध"):
        assert product_word in kept, product_word
