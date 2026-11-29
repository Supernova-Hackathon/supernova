"""Provider router (task A3.1). It picks the provider for a call. It never decides what to save.

Each capability has a chain from the environment (work-orders section 5.8):

    STT_CHAIN=openai,browser   LLM_CHAIN=openai,rules   TTS_CHAIN=browser

Rules:
- `openai` is skipped when `OPENAI_API_KEY` is empty. The last provider of each chain needs no key.
- A call that raises or runs past the timeout (15 s STT, 8 s LLM) moves to the next provider.
  A provider that failed is skipped for `COOLDOWN_S`, so a dead network does not cost 8 s on every turn.
- A provider with no server-side call (`browser` for speech in and out) is a client-side provider:
  the router stops there and the caller tells the browser to take over.
- One log line for each call: capability, provider, result and milliseconds. Never a key, audio or text.

Phone numbers (task A3.5): every log line has each phone number masked as `98XXXXXX10`
(`install_log_masking`), and `strip_phones` removes them from any text that goes to OpenAI.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

from app.config import LLM_TIMEOUT_S, STT_TIMEOUT_S, Settings, get_settings

from .base import ProviderError

Capability = Literal["stt", "llm", "tts"]

KEYED = frozenset({"openai"})
KEYLESS_FALLBACK: dict[str, str] = {"stt": "browser", "llm": "rules", "tts": "browser"}
TIMEOUTS: dict[str, float] = {"stt": STT_TIMEOUT_S, "llm": LLM_TIMEOUT_S, "tts": STT_TIMEOUT_S}
COOLDOWN_S = 30.0

log = logging.getLogger("khata.providers")

_executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="provider")
_lock = threading.Lock()
_down_until: dict[tuple[str, str], float] = {}


# ---------------------------------------------------------------------------
# Phone numbers (A3.5)
# ---------------------------------------------------------------------------

# An Indian mobile number: optional +91 / 91 / 0, then 10 digits starting 6–9, optionally split 5+5.
PHONE = re.compile(r"(?<![\d+])(?:(?:\+|00)?91[\s-]?|0)?([6-9]\d{4})[\s-]?(\d{5})(?!\d)")


def mask_phones(text: str) -> str:
    """`9876543210` → `98XXXXXX10`. The country code is dropped."""
    return PHONE.sub(lambda m: m.group(1)[:2] + "XXXXXX" + m.group(2)[-2:], text)


def strip_phones(text: str) -> str:
    """Remove each phone number. Used on every string that goes to OpenAI."""
    return re.sub(r"\s{2,}", " ", PHONE.sub("", text)).strip()


_base_factory = logging.getLogRecordFactory()


def _masking_factory(*args, **kwargs) -> logging.LogRecord:
    record = _base_factory(*args, **kwargs)
    try:
        message = record.getMessage()
    except Exception:  # noqa: BLE001 — a bad format string must not break logging
        return record
    masked = mask_phones(message)
    if masked != message:
        record.msg, record.args = masked, ()
    return record


def install_log_masking() -> None:
    """Mask phone numbers in every log record, whichever handler prints it. Safe to call twice."""
    if logging.getLogRecordFactory() is not _masking_factory:
        logging.setLogRecordFactory(_masking_factory)


@dataclass
class Outcome:
    """What `run` returns. `client_side` means the browser must do the work; `value` is then None."""

    provider: str
    value: Any = None
    failures: list[tuple[str, str]] = field(default_factory=list)  # (provider, reason) in call order
    client_side: bool = False


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


def _is_down(capability: str, provider: str) -> bool:
    with _lock:
        return _down_until.get((capability, provider), 0.0) > time.monotonic()


def _mark(capability: str, provider: str, ok: bool) -> None:
    with _lock:
        if ok:
            _down_until.pop((capability, provider), None)
        else:
            _down_until[(capability, provider)] = time.monotonic() + COOLDOWN_S


def reset_health() -> None:
    """Forget every failure. Tests call it; nothing else needs to."""
    with _lock:
        _down_until.clear()


# ---------------------------------------------------------------------------
# Chains
# ---------------------------------------------------------------------------


def chain(capability: Capability, settings: Settings | None = None) -> tuple[str, ...]:
    s = settings or get_settings()
    return {"stt": s.stt_chain, "llm": s.llm_chain, "tts": s.tts_chain}[capability]


def eligible(capability: Capability, settings: Settings | None = None) -> list[str]:
    """The providers a call would try now, in order. Never empty."""
    s = settings or get_settings()
    providers = chain(capability, s)
    out: list[str] = []
    for i, p in enumerate(providers):
        last = i == len(providers) - 1
        if p in KEYED and not s.openai_key_set:
            continue
        if not last and _is_down(capability, p):
            continue
        out.append(p)
    return out or [KEYLESS_FALLBACK[capability]]


def active(capability: Capability, settings: Settings | None = None) -> str:
    """The provider the next call would use first. `/api/status` shows it."""
    return eligible(capability, settings)[0]


def log_call(capability: str, provider: str, result: str, ms: int) -> None:
    log.info("provider call capability=%s provider=%s result=%s ms=%d", capability, provider, result, ms)


# ---------------------------------------------------------------------------
# Calls
# ---------------------------------------------------------------------------


def _reason(exc: Exception) -> str:
    if isinstance(exc, ProviderError):
        return exc.reason
    if isinstance(exc, (FutureTimeout, TimeoutError)):
        return "timeout"
    return "provider_error"


def run(capability: Capability, calls: dict[str, Callable[[], Any]], settings: Settings | None = None) -> Outcome:
    """Try each eligible provider. `calls` maps a provider name to a zero-argument function.

    A provider in the chain with no entry in `calls` is client-side: the router stops there.
    Raises the last `ProviderError` when every provider failed.
    """
    s = settings or get_settings()
    failures: list[tuple[str, str]] = []
    timeout = TIMEOUTS[capability]
    for provider in eligible(capability, s):
        fn = calls.get(provider)
        if fn is None:
            log_call(capability, provider, "client_side", 0)
            return Outcome(provider, None, failures, client_side=True)
        started = time.perf_counter()
        try:
            value = _executor.submit(fn).result(timeout=timeout)
        except Exception as exc:  # noqa: BLE001 — any failure moves to the next provider
            ms = int((time.perf_counter() - started) * 1000)
            reason = _reason(exc)
            # The class name only: an exception message can hold user text or a key.
            log_call(capability, provider, f"{reason}:{type(exc).__name__}", ms)
            failures.append((provider, reason))
            _mark(capability, provider, ok=False)
            continue
        ms = int((time.perf_counter() - started) * 1000)
        log_call(capability, provider, "ok", ms)
        _mark(capability, provider, ok=True)
        return Outcome(provider, value, failures)
    raise ProviderError(failures[-1][1] if failures else "provider_error", "all providers failed")
