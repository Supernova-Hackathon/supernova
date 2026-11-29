"""Configuration. Every variable is optional. Work-orders section 5.8 lists them.

An empty value means "use the default". The OpenAI key is read here only and never leaves the backend.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache

# Defaults for empty model variables. Tasks A3.3 and A3.4 set these from an evaluation.
# Transcription: provisional (A3.2) until scripts/stt_eval.py runs; see docs/stt-eval.md.
DEFAULT_TRANSCRIPTION_MODEL = "gpt-4o-transcribe"
# LLM: kept until the B3.6 accuracy run; must support strict structured outputs.
DEFAULT_LLM_MODEL = "gpt-4o-mini"

# Timeouts are not environment variables (work-orders section 5.8).
STT_TIMEOUT_S = 15
LLM_TIMEOUT_S = 8

SHOP_ID = "demo"
DB_WAIT_S = 30


def _env(name: str, default: str) -> str:
    value = os.environ.get(name, "").strip()
    return value or default


def _chain(name: str, default: str) -> tuple[str, ...]:
    return tuple(p.strip() for p in _env(name, default).split(",") if p.strip())


@dataclass(frozen=True)
class Settings:
    openai_api_key: str = field(repr=False)
    openai_transcription_model: str
    openai_llm_model: str
    stt_chain: tuple[str, ...]
    llm_chain: tuple[str, ...]
    tts_chain: tuple[str, ...]
    dynamodb_endpoint: str
    table_name: str
    aws_region: str
    aws_access_key_id: str = field(repr=False)
    aws_secret_access_key: str = field(repr=False)
    shop_timezone: str
    port: int

    @property
    def openai_key_set(self) -> bool:
        return bool(self.openai_api_key)


def load_settings() -> Settings:
    return Settings(
        openai_api_key=_env("OPENAI_API_KEY", ""),
        openai_transcription_model=_env("OPENAI_TRANSCRIPTION_MODEL", DEFAULT_TRANSCRIPTION_MODEL),
        openai_llm_model=_env("OPENAI_LLM_MODEL", DEFAULT_LLM_MODEL),
        stt_chain=_chain("STT_CHAIN", "openai,browser"),
        llm_chain=_chain("LLM_CHAIN", "openai,rules"),
        tts_chain=_chain("TTS_CHAIN", "browser"),
        dynamodb_endpoint=_env("DYNAMODB_ENDPOINT", "http://dynamodb:8000"),
        table_name=_env("TABLE_NAME", "khata"),
        aws_region=_env("AWS_REGION", "ap-south-1"),
        aws_access_key_id=_env("AWS_ACCESS_KEY_ID", "dummy"),
        aws_secret_access_key=_env("AWS_SECRET_ACCESS_KEY", "dummy"),
        shop_timezone=_env("SHOP_TIMEZONE", "Asia/Kolkata"),
        port=int(_env("PORT", "8080")),
    )


@lru_cache
def get_settings() -> Settings:
    return load_settings()
