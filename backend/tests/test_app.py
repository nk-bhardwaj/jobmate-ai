from unittest.mock import patch

from app.main import app


def test_app_metadata_title():
    assert app.title == "JobMate AI"


def test_app_metadata_version():
    assert app.version == "0.1.0"


def test_app_metadata_debug_false_by_default():
    assert app.debug is False


def test_api_version_prefix(client):
    """Health endpoint must be reachable under /api/v1 prefix."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200


def test_api_version_prefix_not_under_root(client):
    """Direct access without /api/v1 prefix must return 404."""
    response = client.get("/health")
    assert response.status_code == 404


def test_cors_middleware_configured():
    """CORS middleware must be present with the configured origins."""
    from fastapi.middleware.cors import CORSMiddleware

    cors_middlewares = [m for m in app.user_middleware if m.cls is CORSMiddleware]
    assert len(cors_middlewares) == 1
    kwargs = cors_middlewares[0].kwargs
    assert kwargs["allow_origins"] == ["http://localhost:3000", "http://127.0.0.1:3000"]
    assert kwargs["allow_credentials"] is True
    assert kwargs["allow_methods"] == ["*"]
    assert kwargs["allow_headers"] == ["*"]


def test_database_health_endpoint(client):
    from app.core.database import db_pool

    with patch.object(
        db_pool,
        "health_check",
        return_value={"status": "healthy", "service": "jobmate-ai-db", "pgvector": True},
    ):
        response = client.get("/health/db")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
