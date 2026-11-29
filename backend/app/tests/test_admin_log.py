"""A5.1: the provider call log and the stage times at GET /api/admin/log.

The turn route belongs to Person B. A stand-in route here does what it does: it saves a draft with
`repo.put_draft`. The parse timer and the put_draft hook then record `parse_ms` with no code in the route.
"""

import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import speech, system, transactions
from app.config import get_settings
from app.contracts.errors import KhataError
from app.ledger import repo
from app.main import khata_error
from app.providers import router as providers
from app.providers.base import ProviderError
from app.providers.stt import openai as stt_openai

FAKE_KEY = "sk-test-FAKE0123456789abcdef"
PHONE = "9876543210"


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", FAKE_KEY)
    get_settings.cache_clear()


@pytest.fixture
def app_client(seeded, hero_draft):
    """The real Person A routes and the parse timer, plus a stand-in for Person B's turn and edit routes."""
    app = FastAPI()
    app.add_middleware(providers.ParseTimer)
    app.add_exception_handler(KhataError, khata_error)
    for module in (system, transactions, speech):
        app.include_router(module.router, prefix="/api")

    @app.post("/api/turn")
    def turn(body: dict) -> dict:
        time.sleep(0.01)  # some parse work
        draft = hero_draft.model_copy(update={"draft_id": body["draft_id"], "stt_provider": body["stt_provider"]})
        repo.put_draft(draft)
        return {"draft_id": draft.draft_id}

    @app.post("/api/drafts/{draft_id}/edit")
    def edit(draft_id: str) -> dict:
        time.sleep(0.05)  # a slower parse than the first one
        draft = repo.get_draft(draft_id)
        repo.update_draft(draft.model_copy(update={"corrected": True}))
        return {"draft_id": draft_id}

    with TestClient(app) as c:
        yield c


def fake_transcribe(monkeypatch):
    def transcribe(*args, **kwargs):
        time.sleep(0.01)
        return stt_openai.Transcript(text=f"Ramesh {PHONE} 450 cash", language="gu", confidence=0.9)

    monkeypatch.setattr(stt_openai, "transcribe", transcribe)


def post_audio(c):
    return c.post("/api/transcribe", files={"audio": ("a.webm", b"\x1a\x45\xdf\xa3" * 10, "audio/webm")})


# ---------------------------------------------------------------------------
# The call log
# ---------------------------------------------------------------------------


def test_run_records_capability_provider_model_result_and_ms(with_key):
    providers.run("llm", {"openai": lambda: "ok"})
    [call] = providers.admin_log()["calls"]
    assert call["capability"] == "llm" and call["provider"] == "openai" and call["result"] == "ok"
    assert call["model"] == get_settings().openai_llm_model
    assert isinstance(call["ms"], int) and call["ms"] >= 0


def test_failed_call_and_fallback_are_both_recorded(with_key):
    def boom():
        raise ProviderError("provider_error", "down")

    providers.run("llm", {"openai": boom, "rules": lambda: "parsed"})
    calls = providers.admin_log()["calls"]  # newest first
    assert [(c["provider"], c["result"]) for c in calls] == [
        ("rules", "ok"),
        ("openai", "provider_error:ProviderError"),
    ]
    assert calls[0]["model"] is None  # the rules parser has no model


def test_client_side_provider_is_recorded():
    providers.run("stt", {})  # no key: the browser takes over
    [call] = providers.admin_log()["calls"]
    assert (call["provider"], call["result"], call["model"]) == ("browser", "client_side", None)


def test_log_keeps_the_last_100():
    for i in range(130):
        providers.record_call("llm", "rules", "ok", i)
        providers.record_parse(f"d_{i}", i)
    log = providers.admin_log()
    assert len(log["calls"]) == 100 and log["calls"][0]["ms"] == 129 and log["calls"][-1]["ms"] == 30
    assert len(log["turns"]) == 100 and log["turns"][0]["draft_id"] == "d_129"


# ---------------------------------------------------------------------------
# The stage times of a turn
# ---------------------------------------------------------------------------


def test_one_spoken_turn_shows_the_provider_and_three_times(app_client, with_key, monkeypatch):
    """The done test of A5.1."""
    fake_transcribe(monkeypatch)
    assert post_audio(app_client).json()["provider"] == "openai"
    app_client.post("/api/turn", json={"draft_id": "d_8f2c", "stt_provider": "openai"})
    res = app_client.post("/api/commit", json={"draft_id": "d_8f2c", "confirm_text": "haan", "source": "voice"})
    assert res.status_code == 200, res.text

    body = app_client.get("/api/admin/log").json()
    assert body["calls"][0]["capability"] == "stt" and body["calls"][0]["provider"] == "openai"
    [turn] = body["turns"]
    assert turn["draft_id"] == "d_8f2c" and turn["stt_provider"] == "openai"
    for stage in ("stt_ms", "parse_ms", "commit_ms"):
        assert isinstance(turn[stage], int), stage
    assert turn["stt_ms"] >= 10 and turn["parse_ms"] >= 10


def test_typed_turn_has_no_stt_time(app_client):
    app_client.post("/api/turn", json={"draft_id": "d_typed", "stt_provider": "typed"})
    [turn] = app_client.get("/api/admin/log").json()["turns"]
    assert turn["stt_ms"] is None and turn["stt_provider"] == "typed" and isinstance(turn["parse_ms"], int)
    assert turn["commit_ms"] is None


def test_browser_fallback_counts_as_the_stt_stage(app_client):
    assert post_audio(app_client).json()["use_browser"] is True  # no key
    app_client.post("/api/turn", json={"draft_id": "d_b", "stt_provider": "browser"})
    [turn] = app_client.get("/api/admin/log").json()["turns"]
    assert turn["stt_provider"] == "browser" and isinstance(turn["stt_ms"], int)


def test_a_transcription_is_claimed_by_one_turn_only(app_client):
    post_audio(app_client)
    app_client.post("/api/turn", json={"draft_id": "d_1", "stt_provider": "browser"})
    app_client.post("/api/turn", json={"draft_id": "d_2", "stt_provider": "typed"})
    turns = {t["draft_id"]: t for t in app_client.get("/api/admin/log").json()["turns"]}
    assert turns["d_1"]["stt_ms"] is not None and turns["d_2"]["stt_ms"] is None


def test_edit_updates_parse_time_and_keeps_stt(app_client):
    post_audio(app_client)
    app_client.post("/api/turn", json={"draft_id": "d_8f2c", "stt_provider": "browser"})
    first = app_client.get("/api/admin/log").json()["turns"][0]["parse_ms"]
    app_client.post("/api/drafts/d_8f2c/edit")
    [turn] = app_client.get("/api/admin/log").json()["turns"]
    assert turn["stt_ms"] is not None and turn["parse_ms"] >= 50 and turn["parse_ms"] != first


def test_draft_saved_outside_a_parse_request_records_nothing(seeded, hero_draft):
    repo.put_draft(hero_draft)
    assert providers.admin_log()["turns"] == []


def test_refused_commit_has_no_commit_time(app_client):
    app_client.post("/api/turn", json={"draft_id": "d_8f2c", "stt_provider": "typed"})
    assert app_client.post("/api/commit", json={"draft_id": "d_8f2c", "confirm_text": ""}).status_code == 409
    [turn] = app_client.get("/api/admin/log").json()["turns"]
    assert turn["commit_ms"] is None


def test_log_holds_no_text_phone_or_key(app_client, with_key, monkeypatch):
    fake_transcribe(monkeypatch)
    post_audio(app_client)
    app_client.post("/api/turn", json={"draft_id": "d_8f2c", "stt_provider": "openai"})
    text = app_client.get("/api/admin/log").text
    assert PHONE not in text and FAKE_KEY not in text and "Ramesh" not in text


def test_main_app_serves_the_log(client):
    body = client.get("/api/admin/log").json()
    assert set(body) == {"calls", "turns"}
