"""OpenAI transcription client (task A3.2). Called only through `providers.router`.

- The model comes from `OPENAI_TRANSCRIPTION_MODEL`, else `config.DEFAULT_TRANSCRIPTION_MODEL` (chosen in A3.3).
- The request carries the shop's customer names and product words as vocabulary. It never carries a
  phone number: every vocabulary entry goes through `strip_phones`.
- The text comes back as the model wrote it: no translation, no transliteration.
- Confidence comes from token log probabilities where the model returns them; otherwise it is None.
- The audio stays in memory for this one call. It is never written or logged.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable

import openai  # the SDK: imports are absolute, so this is not this module

from app.config import STT_TIMEOUT_S, Settings, get_settings
from app.providers.base import ProviderError
from app.providers.router import strip_phones

# Token probability below which a token is reported in `low_confidence_tokens`.
LOW_TOKEN_P = 0.5
# Send the language chip as the `language` value. A3.3 decides; off until the evaluation shows it helps.
SEND_LANGUAGE = False
MAX_VOCABULARY = 60  # names and product words; the prompt stays short
# No language is sent, so the model detects it, sentence by sentence and word by word.
#
# The prompt is NOT an instruction. A transcription model reads `prompt` as the text that came before
# the audio and copies its language, script and style (OpenAI: "the prompt should match the audio
# language"). The old prompt was English instructions ("…do not translate"), which pulled Gujarati and
# Hindi speech toward English words and Latin letters. This one is a sample of how this shop speaks:
# Gujarati, Hindi and the English shop words mixed, each in its own script, numbers as digits.
PROMPT = (
    "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar. "
    "રમેશભાઈ નું કેટલું બાકી છે? બે પેટી તેલ ઉધાર આપ્યું. પાંચ કિલો ચોખા આવ્યા. "
    "अमित भाई का 1000 रुपया जमा करो। दो पैकेट बिस्कुट उधार दिए। "
    "Aaj no total hisaab bataavo."
)

# language_hint from the browser (BCP 47) → ISO-639-1 for the API.
ISO_639_1 = {"gu": "gu", "gu-in": "gu", "hi": "hi", "hi-in": "hi", "en": "en", "en-in": "en"}


@dataclass
class Transcript:
    text: str
    language: str | None = None
    confidence: float | None = None
    low_confidence_tokens: list[str] = field(default_factory=list)


def supports_logprobs(model: str) -> bool:
    m = model.lower()
    return m.startswith(("gpt-4o-transcribe", "gpt-4o-mini-transcribe")) and "diarize" not in m


def supports_keywords(model: str) -> bool:
    return model.lower().startswith("gpt-transcribe")


def iso_language(hint: str | None) -> str | None:
    return ISO_639_1.get((hint or "").strip().lower())


def clean_vocabulary(words: Iterable[str]) -> list[str]:
    """Unique, phone-free, non-empty words, in order, capped at MAX_VOCABULARY."""
    out: list[str] = []
    seen: set[str] = set()
    for w in words:
        w = strip_phones(str(w or "")).strip()
        if w and w.lower() not in seen:
            seen.add(w.lower())
            out.append(w)
        if len(out) >= MAX_VOCABULARY:
            break
    return out


def _confidence(logprobs) -> tuple[float | None, list[str]]:
    values = [lp for lp in (logprobs or []) if lp.logprob is not None]
    if not values:
        return None, []
    mean = sum(lp.logprob for lp in values) / len(values)
    low = [lp.token.strip() for lp in values if math.exp(lp.logprob) < LOW_TOKEN_P and (lp.token or "").strip()]
    return round(min(1.0, max(0.0, math.exp(mean))), 3), low


def _client(settings: Settings) -> openai.OpenAI:
    # The router enforces the timeout as well; no SDK retries, so a dead network fails fast.
    return openai.OpenAI(api_key=settings.openai_api_key, timeout=STT_TIMEOUT_S, max_retries=0)


def request_args(model: str, vocabulary: list[str], language: str | None) -> dict:
    """The keyword arguments for `audio.transcriptions.create`, apart from the file and the model."""
    args: dict = {"response_format": "json"}
    if supports_keywords(model):
        if vocabulary:
            args["keywords"] = vocabulary
        if language:
            args["languages"] = [language]
    else:
        prompt = PROMPT
        if vocabulary:
            # The words alone, no English label: the prompt stays in the shop's own languages.
            prompt += " " + ", ".join(vocabulary) + "."
        args["prompt"] = prompt
        if language:
            args["language"] = language
    if supports_logprobs(model):
        args["include"] = ["logprobs"]
    return args


def transcribe(
    audio: bytes,
    filename: str,
    language_hint: str | None,
    vocabulary: Iterable[str],
    *,
    model: str | None = None,
    send_language: bool | None = None,
    settings: Settings | None = None,
) -> Transcript:
    """Transcribe one recording. Raises `ProviderError` on any failure. `model`/`send_language` are for A3.3."""
    s = settings or get_settings()
    if not s.openai_key_set:
        raise ProviderError("key_not_set")
    model = model or s.openai_transcription_model
    send = SEND_LANGUAGE if send_language is None else send_language
    language = iso_language(language_hint) if send else None
    args = request_args(model, clean_vocabulary(vocabulary), language)

    try:
        result = _client(s).audio.transcriptions.create(model=model, file=(filename, audio), **args)
    except Exception as exc:  # noqa: BLE001 — every SDK failure becomes a ProviderError
        if isinstance(exc, (openai.APITimeoutError, TimeoutError)):
            raise ProviderError("timeout", type(exc).__name__) from None
        raise ProviderError("provider_error", type(exc).__name__) from None

    text = (getattr(result, "text", None) or "").strip()
    if not text:
        raise ProviderError("provider_error", "empty transcript")
    confidence, low = _confidence(getattr(result, "logprobs", None))
    languages = getattr(result, "languages", None) or []
    detected = languages[0].code if languages else None
    return Transcript(text=text, language=detected, confidence=confidence, low_confidence_tokens=low)
