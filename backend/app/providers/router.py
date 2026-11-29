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

Call log and stage times (task A5.1): the last 100 provider calls and the last 100 turns are kept in
memory for `GET /api/admin/log`. A record holds names and milliseconds only: never text, audio or a key.
They do not survive a restart.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections import OrderedDict, deque
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime, timezone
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


def log_call(capability: str, provider: str, result: str, ms: int, model: str | None = None) -> None:
    log.info("provider call capability=%s provider=%s result=%s ms=%d", capability, provider, result, ms)
    record_call(capability, provider, result, ms, model)


def _model(capability: str, provider: str, settings: Settings) -> str | None:
    """The model name of a server-side call. `browser` and `rules` have no model."""
    if provider != "openai":
        return None
    if capability == "stt":
        return settings.openai_transcription_model
    if capability == "llm":
        return settings.openai_llm_model
    return None


# ---------------------------------------------------------------------------
# Call log and stage times (A5.1) — in memory, the last 100 of each
# ---------------------------------------------------------------------------

LOG_SIZE = 100
STT_CLAIM_S = 120.0  # a transcription belongs to the next turn that starts within 2 minutes

_log_lock = threading.Lock()
_calls: deque[dict] = deque(maxlen=LOG_SIZE)
_turns: OrderedDict[str, dict] = OrderedDict()
_pending_stt: tuple[int, str, float] | None = None  # (ms, provider, monotonic time)
_turn_started: ContextVar[float | None] = ContextVar("turn_started", default=None)

# The routes that parse a sentence into a draft. Person B owns them; the timer needs no code there.
PARSE_ROUTES = ("/api/turn", "/api/drafts/")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def record_call(capability: str, provider: str, result: str, ms: int, model: str | None = None) -> None:
    with _log_lock:
        _calls.append(
            {"at": _now(), "capability": capability, "provider": provider, "model": model, "result": result, "ms": int(ms)}
        )


def record_stt(ms: int, provider: str) -> None:
    """One `/api/transcribe` call. The next turn claims it as its `stt_ms`."""
    global _pending_stt
    with _log_lock:
        _pending_stt = (int(ms), provider, time.monotonic())


def _turn_row(draft_id: str) -> dict:
    """The row of a turn, created if new. Call with `_log_lock` held."""
    row = _turns.get(draft_id)
    if row is None:
        row = {"at": _now(), "draft_id": draft_id, "stt_provider": None, "stt_ms": None, "parse_ms": None, "commit_ms": None}
        _turns[draft_id] = row
        while len(_turns) > LOG_SIZE:
            _turns.popitem(last=False)
    else:
        _turns.move_to_end(draft_id)
    return row


def record_parse(draft_id: str, ms: int, stt_provider: str | None = None) -> None:
    """The parse time of a turn. A new turn claims the last unclaimed transcription, if it is recent.

    A second parse of the same draft (an edit) replaces `parse_ms` and keeps the transcription.
    """
    global _pending_stt
    with _log_lock:
        new = draft_id not in _turns
        row = _turn_row(draft_id)
        row["parse_ms"] = int(ms)
        if new:
            pending, _pending_stt = _pending_stt, None
            if pending is not None and time.monotonic() - pending[2] <= STT_CLAIM_S:
                row["stt_ms"], row["stt_provider"] = pending[0], pending[1]
            else:
                row["stt_provider"] = stt_provider


def record_commit(draft_id: str, ms: int) -> None:
    with _log_lock:
        _turn_row(draft_id)["commit_ms"] = int(ms)


def admin_log() -> dict:
    """The last 100 provider calls and the last 100 turns, newest first."""
    with _log_lock:
        return {"calls": [dict(c) for c in reversed(_calls)], "turns": [dict(t) for t in reversed(_turns.values())]}


def reset_log() -> None:
    """Forget every record. Tests call it; nothing else needs to."""
    global _pending_stt
    with _log_lock:
        _calls.clear()
        _turns.clear()
        _pending_stt = None


def parse_elapsed_ms() -> int | None:
    """Milliseconds since the current parse request began, or None outside a parse request."""
    started = _turn_started.get()
    return None if started is None else int((time.perf_counter() - started) * 1000)


class ParseTimer:
    """Pure ASGI middleware: marks the start of each parse request (`POST /api/turn`, a draft edit).

    `repo.put_draft` reads the mark when the draft is saved and records `parse_ms`. A pure ASGI
    middleware (not `BaseHTTPMiddleware`) keeps the context variable visible to the route's thread.
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http" and scope.get("method") == "POST" and _is_parse_path(scope.get("path", "")):
            token = _turn_started.set(time.perf_counter())
            try:
                await self.app(scope, receive, send)
            finally:
                _turn_started.reset(token)
            return
        await self.app(scope, receive, send)


def _is_parse_path(path: str) -> bool:
    return path == PARSE_ROUTES[0] or (path.startswith(PARSE_ROUTES[1]) and path.endswith("/edit"))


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
        model = _model(capability, provider, s)
        if fn is None:
            log_call(capability, provider, "client_side", 0, model)
            return Outcome(provider, None, failures, client_side=True)
        started = time.perf_counter()
        try:
            value = _executor.submit(fn).result(timeout=timeout)
        except Exception as exc:  # noqa: BLE001 — any failure moves to the next provider
            ms = int((time.perf_counter() - started) * 1000)
            reason = _reason(exc)
            # The class name only: an exception message can hold user text or a key.
            log_call(capability, provider, f"{reason}:{type(exc).__name__}", ms, model)
            failures.append((provider, reason))
            _mark(capability, provider, ok=False)
            continue
        ms = int((time.perf_counter() - started) * 1000)
        log_call(capability, provider, "ok", ms, model)
        _mark(capability, provider, ok=True)
        return Outcome(provider, value, failures)
    raise ProviderError(failures[-1][1] if failures else "provider_error", "all providers failed")
