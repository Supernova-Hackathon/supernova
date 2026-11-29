"""Health and status routes. The status never returns a key value."""

from fastapi import APIRouter

from app.config import Settings, get_settings
from app.contracts.models import CapabilityStatus, StatusResponse

router = APIRouter(tags=["system"])

# Providers that need the OpenAI key. Every other provider is keyless.
KEYED = {"openai"}
KEYLESS_FALLBACK = {"stt": "browser", "llm": "rules", "tts": "browser"}


def _active(chain: tuple[str, ...], capability: str, key_set: bool) -> str:
    # A3.1 replaces this with the provider router. It also tracks provider health.
    for provider in chain:
        if provider not in KEYED or key_set:
            return provider
    return KEYLESS_FALLBACK[capability]


def build_status(settings: Settings) -> StatusResponse:
    key = "key set" if settings.openai_key_set else "key not set"

    def cap(name: str, chain: tuple[str, ...]) -> CapabilityStatus:
        return CapabilityStatus(active=_active(chain, name, settings.openai_key_set), chain=list(chain), openai=key)

    return StatusResponse(
        stt=cap("stt", settings.stt_chain),
        llm=cap("llm", settings.llm_chain),
        tts=cap("tts", settings.tts_chain),
        openai_key=key,
    )


@router.get("/health")
def health() -> dict:
    return {"ok": True}


@router.get("/status", response_model=StatusResponse)
def status() -> StatusResponse:
    return build_status(get_settings())
