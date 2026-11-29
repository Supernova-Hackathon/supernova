import boto3
import pytest
from moto import mock_aws

from app.config import get_settings
from app.ledger import repo


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Run each test with no OpenAI key and no .env values."""
    for name in ("OPENAI_API_KEY", "OPENAI_TRANSCRIPTION_MODEL", "OPENAI_LLM_MODEL", "STT_CHAIN", "LLM_CHAIN", "TTS_CHAIN"):
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def db():
    """An in-memory DynamoDB (moto). The table does not exist yet."""
    with mock_aws():
        repo.set_resource(boto3.resource("dynamodb", region_name="ap-south-1"))
        yield
        repo.set_resource(None)


@pytest.fixture
def client(db):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:  # the lifespan runs ensure_ready()
        yield c
