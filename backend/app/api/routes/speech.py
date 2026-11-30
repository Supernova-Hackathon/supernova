"""POST /api/transcribe (task A3.2, work-orders section 5.4).

One audio file in, text or `use_browser` out. With no key or a failed call the answer is HTTP 200 with
`{"use_browser": true, "reason": ...}`, so the browser falls back to Web Speech and then the text box.
The audio is kept in memory for the call only.
"""

from __future__ import annotations

import io
import logging
import time
import wave
from pathlib import PurePath

from fastapi import APIRouter, File, Form, UploadFile
from starlette.concurrency import run_in_threadpool

from app.config import get_settings
from app.contracts.errors import KhataError
from app.contracts.models import TranscribeResponse
from app.ledger import repo
from app.providers import router as providers
from app.providers.base import ProviderError
from app.providers.stt import openai as stt_openai
from app.providers.stt.browser import use_browser
from app.understand.normalize import normalize

router = APIRouter(tags=["speech"])
log = logging.getLogger("khata.speech")

MAX_BYTES = 10 * 1024 * 1024
MAX_SECONDS = 60
EXTENSIONS = {"webm", "ogg", "mp4", "m4a", "wav"}
CONTENT_TYPES = {
    "audio/webm": "webm",
    "video/webm": "webm",
    "audio/ogg": "ogg",
    "audio/mp4": "mp4",
    "video/mp4": "mp4",
    "audio/x-m4a": "m4a",
    "audio/m4a": "m4a",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/wave": "wav",
}


class AudioTooLargeError(KhataError):
    code = "audio_too_large"
    http_status = 413


class UnsupportedAudioError(KhataError):
    code = "unsupported_audio"
    http_status = 400


def audio_extension(filename: str | None, content_type: str | None) -> str:
    ext = PurePath(filename or "").suffix.lower().lstrip(".")
    if ext in EXTENSIONS:
        return ext
    base_type = (content_type or "").split(";")[0].strip().lower()
    if base_type in CONTENT_TYPES:
        return CONTENT_TYPES[base_type]
    raise UnsupportedAudioError("Send webm, ogg, mp4, m4a or wav audio.")


def wav_seconds(audio: bytes) -> float | None:
    try:
        with wave.open(io.BytesIO(audio)) as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except (wave.Error, EOFError):
        return None


def vocabulary() -> list[str]:
    """Product words, then customer names of the shop. Names and aliases only: never a phone number.

    Products come first: a shop has a few products and many customers, and the vocabulary is capped
    (MAX_VOCABULARY). With customers first, a real customer list filled the cap and no product word
    (tel, chokha, ખાંડ) ever reached the model.
    """
    words: list[str] = []
    try:
        for p in repo.list_products():
            words += [p.name, *p.aliases]
        for c in repo.list_customers():
            words += [c.name, *c.aliases]
    except Exception as exc:  # noqa: BLE001 — no vocabulary is better than no transcript
        log.warning("vocabulary unavailable: %s", type(exc).__name__)
    return words


@router.post("/transcribe", response_model=TranscribeResponse, response_model_exclude_none=False)
async def transcribe(
    audio: UploadFile = File(...),
    language_hint: str | None = Form(None),
    duration_ms: int | None = Form(None),
) -> TranscribeResponse:
    """Time the whole call as `stt_ms` of the next turn (A5.1). A refused upload has no STT time."""
    started = time.perf_counter()
    result = await _transcribe(audio, language_hint, duration_ms)
    providers.record_stt(int((time.perf_counter() - started) * 1000), result.provider)
    return result


async def _transcribe(audio: UploadFile, language_hint: str | None, duration_ms: int | None) -> TranscribeResponse:
    ext = audio_extension(audio.filename, audio.content_type)
    data = await audio.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise AudioTooLargeError("Audio over 10 MB. Record a shorter sentence.")
    seconds = wav_seconds(data) if ext == "wav" else None
    if seconds is None and duration_ms is not None:
        seconds = duration_ms / 1000
    if seconds is not None and seconds > MAX_SECONDS:
        raise AudioTooLargeError("Audio over 60 seconds. Record a shorter sentence.")
    if not data:
        return use_browser("provider_error")

    settings = get_settings()
    filename = f"audio.{ext}"  # the client's file name is not sent on
    words = await run_in_threadpool(vocabulary)

    def call_openai() -> stt_openai.Transcript:
        return stt_openai.transcribe(data, filename, language_hint, words, settings=settings)

    try:
        outcome = await run_in_threadpool(providers.run, "stt", {"openai": call_openai}, settings)
    except ProviderError as exc:
        return use_browser(exc.reason)

    if outcome.client_side:
        if outcome.failures:
            return use_browser(outcome.failures[-1][1])
        return use_browser(None if settings.openai_key_set else "key_not_set")

    t: stt_openai.Transcript = outcome.value
    return TranscribeResponse(
        text=t.text,
        # The model detects the spoken language itself (no language is sent). Most models do not
        # return it, so it is read from the text, as /api/turn does: gu-Gujr, gu-Latn, hi or en.
        language=t.language or normalize(t.text).language,
        confidence=t.confidence,
        low_confidence_tokens=t.low_confidence_tokens,
        provider="openai",
        use_browser=False,
    )
