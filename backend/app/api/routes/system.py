"""Health, status and admin log routes. The status never returns a key value."""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, StrictInt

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


# ---------------------------------------------------------------------------
# Admin log (A5.1). Read by the admin view (C5.4). Names and milliseconds only.
# ---------------------------------------------------------------------------


class ProviderCall(BaseModel):
    """One provider call. `result` is `ok`, `client_side` or `<reason>:<ErrorClass>`."""

    model_config = ConfigDict(extra="forbid")

    at: str
    capability: str
    provider: str
    model: str | None = None
    result: str
    ms: StrictInt


class TurnTimes(BaseModel):
    """The three stage times of one turn. A typed turn has no `stt_ms`; a turn not yet saved has no `commit_ms`."""

    model_config = ConfigDict(extra="forbid")

    at: str
    draft_id: str
    stt_provider: str | None = None
    stt_ms: StrictInt | None = None
    parse_ms: StrictInt | None = None
    commit_ms: StrictInt | None = None


class AdminLog(BaseModel):
    model_config = ConfigDict(extra="forbid")

    calls: list[ProviderCall]
    turns: list[TurnTimes]


@router.get("/admin/log", response_model=AdminLog)
def admin_log() -> AdminLog:
    """The last 100 provider calls and the last 100 turns, newest first. Kept in memory only."""
    return AdminLog.model_validate(providers.admin_log())
