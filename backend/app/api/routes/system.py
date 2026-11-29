"""Health and status routes. The status never returns a key value."""

from fastapi import APIRouter

from app.config import Settings, get_settings
from app.contracts.models import CapabilityStatus, StatusResponse
from app.providers import router as providers

router = APIRouter(tags=["system"])


def build_status(settings: Settings) -> StatusResponse:
    key = "key set" if settings.openai_key_set else "key not set"

    def cap(name: str) -> CapabilityStatus:
        return CapabilityStatus(
            active=providers.active(name, settings), chain=list(providers.chain(name, settings)), openai=key
        )

    return StatusResponse(stt=cap("stt"), llm=cap("llm"), tts=cap("tts"), openai_key=key)


@router.get("/health")
def health() -> dict:
    return {"ok": True}


@router.get("/status", response_model=StatusResponse)
def status() -> StatusResponse:
    return build_status(get_settings())
