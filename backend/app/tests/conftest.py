import boto3
import pytest
from moto import mock_aws

from app.config import get_settings
from app.ledger import repo


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Run each test with no OpenAI key, no .env values and no remembered provider failures."""
    from app.providers import router

    for name in ("OPENAI_API_KEY", "OPENAI_TRANSCRIPTION_MODEL", "OPENAI_LLM_MODEL", "STT_CHAIN", "LLM_CHAIN", "TTS_CHAIN"):
        monkeypatch.delenv(name, raising=False)
    from app.understand import dialog

    get_settings.cache_clear()
    router.reset_health()
    router.reset_log()
    dialog.reset()  # Person B: retries, working extractions and the session language (B4.2)
    yield
    get_settings.cache_clear()
    router.reset_health()
    router.reset_log()
    dialog.reset()


@pytest.fixture
def db():
    """An in-memory DynamoDB (moto). The table does not exist yet."""
    with mock_aws():
        repo.set_resource(boto3.resource("dynamodb", region_name="ap-south-1"))
        yield
        repo.set_resource(None)


@pytest.fixture
def seeded(db):
    """The table with the demo shop seed."""
    from app.ledger import seed

    seed.ensure_ready()
    yield


@pytest.fixture
def hero_draft():
    """Fixture #1 of PLAN.md section 6.2 as a Draft. Each call gets a fresh copy."""
    from pathlib import Path

    from app.contracts.models import Draft

    path = Path(__file__).resolve().parents[1] / "fixtures" / "hero_draft.json"
    return Draft.model_validate_json(path.read_text(encoding="utf-8"))


@pytest.fixture
def client(db):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:  # the lifespan runs ensure_ready()
        yield c
