import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def disable_redis(monkeypatch):
    """Prevent tests from attempting a live Redis connection."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "redis_url", None)


@pytest.fixture
def client():
    """Return a TestClient instance for the FastAPI app."""
    from app.main import app

    return TestClient(app)
