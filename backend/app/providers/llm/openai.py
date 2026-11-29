"""OpenAI structured-output client (task A3.4, work-orders section 5.7). Called only through the router.

    extract_structured(system, user, schema) -> BaseModel

Person B writes the prompt and the schema model. Person A writes only the call:
- strict JSON schema mode through the SDK `parse` helper, built from the Pydantic `schema` class;
- the model from `OPENAI_LLM_MODEL`, else `config.DEFAULT_LLM_MODEL`;
- temperature 0 where the model accepts it;
- `ProviderError` on a timeout, a refusal, an API error or an output that does not validate.
Every string sent goes through `strip_phones`: no phone number reaches OpenAI.
"""

from __future__ import annotations

from typing import TypeVar

import openai  # the SDK: imports are absolute, so this is not this module
from pydantic import BaseModel, ValidationError

from app.config import LLM_TIMEOUT_S, Settings, get_settings
from app.providers.base import ProviderError
from app.providers.router import strip_phones

T = TypeVar("T", bound=BaseModel)

# Models that refused `temperature` in this process; they are then called without it.
_NO_TEMPERATURE: set[str] = set()


def _client(settings: Settings) -> openai.OpenAI:
    return openai.OpenAI(api_key=settings.openai_api_key, timeout=LLM_TIMEOUT_S, max_retries=0)


def _rejects_temperature(exc: Exception) -> bool:
    return isinstance(exc, openai.BadRequestError) and "temperature" in str(exc).lower()


def _call(client: openai.OpenAI, model: str, messages: list[dict], schema: type[T], temperature: bool):
    kwargs = {"temperature": 0} if temperature else {}
    return client.chat.completions.parse(model=model, messages=messages, response_format=schema, **kwargs)


def extract_structured(
    system: str, user: str, schema: type[T], *, model: str | None = None, settings: Settings | None = None
) -> T:
    s = settings or get_settings()
    if not s.openai_key_set:
        raise ProviderError("key_not_set")
    model = model or s.openai_llm_model
    messages = [
        {"role": "system", "content": strip_phones(system)},
        {"role": "user", "content": strip_phones(user)},
    ]
    client = _client(s)
    try:
        try:
            completion = _call(client, model, messages, schema, temperature=model not in _NO_TEMPERATURE)
        except openai.BadRequestError as exc:
            if not _rejects_temperature(exc) or model in _NO_TEMPERATURE:
                raise
            _NO_TEMPERATURE.add(model)
            completion = _call(client, model, messages, schema, temperature=False)
    except (openai.APITimeoutError, TimeoutError) as exc:
        raise ProviderError("timeout", type(exc).__name__) from None
    except Exception as exc:  # noqa: BLE001 — API errors, length/content-filter stops, SDK parse errors
        raise ProviderError("provider_error", type(exc).__name__) from None

    message = completion.choices[0].message if completion.choices else None
    if message is None:
        raise ProviderError("provider_error", "no choice")
    if getattr(message, "refusal", None):
        raise ProviderError("provider_error", "refusal")
    if message.parsed is None:
        raise ProviderError("provider_error", "no parsed output")
    try:
        # Validate again with the caller's class: the SDK parse is not the last word.
        return schema.model_validate(message.parsed.model_dump() if isinstance(message.parsed, BaseModel) else message.parsed)
    except ValidationError:
        raise ProviderError("provider_error", "invalid output") from None
