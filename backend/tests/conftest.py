import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    """Return a TestClient instance for the FastAPI app."""
    from app.main import app

    return TestClient(app)
