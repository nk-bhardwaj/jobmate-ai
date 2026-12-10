"""Tests for the Gmail OAuth connection flow (no real Google calls)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.crypto import decrypt_token
from app.core.middleware import require_auth
from app.main import app
from app.modules.gmail.routes import _get_service
from app.modules.gmail.service import (
    GMAIL_SCOPE,
    GOOGLE_REVOKE_URL,
    GmailAuthorizationRevokedError,
    GmailNotConfiguredError,
    GmailNotConnectedError,
    GmailOAuthError,
    GmailOAuthService,
    GmailProviderError,
    gmail_oauth_service,
)

USER_ID = "11111111-1111-1111-1111-111111111111"
NOW = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.fixture(autouse=True)
def gmail_settings(monkeypatch):
    monkeypatch.setattr(settings, "gmail_client_id", "test-client-id")
    monkeypatch.setattr(settings, "gmail_client_secret", "test-client-secret")
    monkeypatch.setattr(
        settings,
        "gmail_redirect_uri",
        "http://localhost:8000/api/v1/gmail/callback",
    )
    monkeypatch.setattr(settings, "token_encryption_key", Fernet.generate_key().decode())


@pytest.fixture(autouse=True)
def override_auth():
    app.dependency_overrides[require_auth] = lambda: USER_ID
    yield
    app.dependency_overrides.pop(require_auth, None)


@pytest.fixture
def service():
    fake = MagicMock()
    app.dependency_overrides[_get_service] = lambda: fake
    yield fake
    app.dependency_overrides.pop(_get_service, None)


def _client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


def _fake_db(row):
    """Patch helper: context-manager connection whose cursor returns ``row``."""
    cursor = MagicMock()
    cursor.fetchone.return_value = row

    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cursor
    conn.cursor.return_value.__exit__.return_value = False

    ctx = MagicMock()
    ctx.__enter__.return_value = conn
    ctx.__exit__.return_value = False
    return ctx, cursor


def _token_response(payload: dict, status_code: int = 200):
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = payload
    return response


# --- authorization URL -------------------------------------------------------


def test_authorization_url_requests_offline_readonly_access():
    url = gmail_oauth_service.build_authorization_url(USER_ID)
    parsed = urlparse(url)
    params = parse_qs(parsed.query)

    assert f"{parsed.scheme}://{parsed.netloc}" == "https://accounts.google.com"
    assert params["scope"] == [GMAIL_SCOPE]
    assert params["access_type"] == ["offline"]
    assert params["prompt"] == ["consent"]
    assert params["response_type"] == ["code"]
    assert params["client_id"] == ["test-client-id"]
    assert params["redirect_uri"] == ["http://localhost:8000/api/v1/gmail/callback"]
    assert params["state"]


def test_authorization_url_never_contains_the_client_secret():
    url = gmail_oauth_service.build_authorization_url(USER_ID)

    assert "test-client-secret" not in url


def test_authorization_url_requires_credentials(monkeypatch):
    monkeypatch.setattr(settings, "gmail_client_id", None)

    with pytest.raises(GmailNotConfiguredError):
        gmail_oauth_service.build_authorization_url(USER_ID)


def test_state_token_is_bound_to_user_and_purpose():
    service = GmailOAuthService()
    state = service._create_state(USER_ID)

    assert service._decode_state(state) == USER_ID

    wrong_purpose = jwt.encode(
        {"sub": USER_ID, "purpose": "login"},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(GmailOAuthError, match="Invalid OAuth state"):
        service._decode_state(wrong_purpose)


# --- code exchange / persistence --------------------------------------------


def test_complete_connection_encrypts_refresh_token():
    ctx, cursor = _fake_db((GMAIL_SCOPE, NOW))
    response = _token_response({"refresh_token": "refresh-value", "scope": GMAIL_SCOPE})
    state = gmail_oauth_service._create_state(USER_ID)

    with (
        patch("app.modules.gmail.service.get_db_connection", return_value=ctx),
        patch.object(gmail_oauth_service._client, "post", return_value=response) as post,
    ):
        result = gmail_oauth_service.complete_connection(state=state, code="auth-code")

    assert result == {"connected": True, "scope": GMAIL_SCOPE, "connected_at": NOW}

    params = cursor.execute.call_args.args[1]
    assert params[0] == USER_ID
    assert params[1] != "refresh-value"
    assert decrypt_token(params[1]) == "refresh-value"

    exchange = post.call_args
    assert exchange.args[0] == "https://oauth2.googleapis.com/token"
    assert exchange.kwargs["data"]["grant_type"] == "authorization_code"
    assert exchange.kwargs["data"]["code"] == "auth-code"


def test_complete_connection_rejects_invalid_state():
    with pytest.raises(GmailOAuthError, match="Invalid or expired OAuth state"):
        gmail_oauth_service.complete_connection(state="not-a-jwt", code="auth-code")


def test_complete_connection_rejects_missing_code():
    state = gmail_oauth_service._create_state(USER_ID)

    with pytest.raises(GmailOAuthError, match="Missing authorization code"):
        gmail_oauth_service.complete_connection(state=state, code=None)


def test_complete_connection_requires_refresh_token():
    response = _token_response({"scope": GMAIL_SCOPE})
    state = gmail_oauth_service._create_state(USER_ID)

    with (
        patch.object(gmail_oauth_service._client, "post", return_value=response),
        pytest.raises(GmailOAuthError, match="refresh token"),
    ):
        gmail_oauth_service.complete_connection(state=state, code="auth-code")


def test_complete_connection_maps_google_rejection():
    response = _token_response({"error": "invalid_grant"}, status_code=400)
    state = gmail_oauth_service._create_state(USER_ID)

    with (
        patch.object(gmail_oauth_service._client, "post", return_value=response),
        pytest.raises(GmailProviderError),
    ):
        gmail_oauth_service.complete_connection(state=state, code="auth-code")


def test_complete_connection_maps_network_failure():
    state = gmail_oauth_service._create_state(USER_ID)

    with (
        patch.object(
            gmail_oauth_service._client,
            "post",
            side_effect=httpx.ConnectError("unreachable"),
        ),
        pytest.raises(GmailProviderError),
    ):
        gmail_oauth_service.complete_connection(state=state, code="auth-code")


# --- status ------------------------------------------------------------------


def test_status_reports_connected_connection():
    ctx, _ = _fake_db((GMAIL_SCOPE, NOW, None))

    with patch("app.modules.gmail.service.get_db_connection", return_value=ctx):
        status = gmail_oauth_service.get_status(USER_ID)

    assert status == {
        "connected": True,
        "scope": GMAIL_SCOPE,
        "connected_at": NOW,
        "revoked_at": None,
    }


def test_status_reports_missing_connection():
    ctx, _ = _fake_db(None)

    with patch("app.modules.gmail.service.get_db_connection", return_value=ctx):
        status = gmail_oauth_service.get_status(USER_ID)

    assert status == {
        "connected": False,
        "scope": None,
        "connected_at": None,
        "revoked_at": None,
    }


def test_status_reports_revoked_connection():
    ctx, _ = _fake_db((GMAIL_SCOPE, NOW, NOW))

    with patch("app.modules.gmail.service.get_db_connection", return_value=ctx):
        status = gmail_oauth_service.get_status(USER_ID)

    assert status["connected"] is False
    assert status["revoked_at"] == NOW


# --- access token refresh ----------------------------------------------------
def test_get_access_token_exchanges_refresh_token():
    ctx, cursor = _fake_db(("encrypted-refresh", None))
    response = _token_response({"access_token": "access-value"})

    with (
        patch("app.modules.gmail.service.get_db_connection", return_value=ctx),
        patch("app.modules.gmail.service.decrypt_token", return_value="refresh-value"),
        patch.object(gmail_oauth_service._client, "post", return_value=response) as post,
    ):
        token = gmail_oauth_service.get_access_token(USER_ID)

    assert token == "access-value"
    assert post.call_args.kwargs["data"]["grant_type"] == "refresh_token"
    assert post.call_args.kwargs["data"]["refresh_token"] == "refresh-value"
    assert cursor.execute.call_args.args[1] == (USER_ID,)


def test_get_access_token_requires_connection():
    ctx, _ = _fake_db(None)

    with (
        patch("app.modules.gmail.service.get_db_connection", return_value=ctx),
        pytest.raises(GmailNotConnectedError),
    ):
        gmail_oauth_service.get_access_token(USER_ID)


def test_get_access_token_rejects_known_revoked_connection():
    ctx, _ = _fake_db(("encrypted-refresh", NOW))

    with (
        patch("app.modules.gmail.service.get_db_connection", return_value=ctx),
        pytest.raises(GmailAuthorizationRevokedError),
    ):
        gmail_oauth_service.get_access_token(USER_ID)


def test_get_access_token_marks_connection_revoked_on_invalid_grant():
    ctx, _ = _fake_db(("encrypted-refresh", None))
    response = _token_response({"error": "invalid_grant"}, status_code=400)
    revoked_ctx, revoked_cursor = _fake_db(None)

    with (
        patch(
            "app.modules.gmail.service.get_db_connection",
            side_effect=[ctx, revoked_ctx],
        ),
        patch("app.modules.gmail.service.decrypt_token", return_value="refresh-value"),
        patch.object(gmail_oauth_service._client, "post", return_value=response),
        pytest.raises(GmailAuthorizationRevokedError),
    ):
        gmail_oauth_service.get_access_token(USER_ID)

    assert "revoked_at = COALESCE" in revoked_cursor.execute.call_args.args[0]


def test_get_access_token_maps_google_failure():
    ctx, _ = _fake_db(("encrypted-refresh", None))
    response = _token_response({"error": "server_error"}, status_code=500)

    with (
        patch("app.modules.gmail.service.get_db_connection", return_value=ctx),
        patch("app.modules.gmail.service.decrypt_token", return_value="refresh-value"),
        patch.object(gmail_oauth_service._client, "post", return_value=response),
        pytest.raises(GmailProviderError),
    ):
        gmail_oauth_service.get_access_token(USER_ID)


def test_get_access_token_requires_config(monkeypatch):
    ctx, _ = _fake_db(("encrypted-refresh", None))
    monkeypatch.setattr(settings, "gmail_client_id", None)

    with (
        patch("app.modules.gmail.service.get_db_connection", return_value=ctx),
        pytest.raises(GmailNotConfiguredError),
    ):
        gmail_oauth_service.get_access_token(USER_ID)


# --- disconnect --------------------------------------------------------------


def test_disconnect_revokes_refresh_token_and_deletes_connection():
    read_ctx, _ = _fake_db(("encrypted-refresh", None))
    delete_ctx, delete_cursor = _fake_db(None)
    response = _token_response({})

    with (
        patch(
            "app.modules.gmail.service.get_db_connection",
            side_effect=[read_ctx, delete_ctx],
        ),
        patch("app.modules.gmail.service.decrypt_token", return_value="refresh-value"),
        patch.object(gmail_oauth_service._client, "post", return_value=response) as post,
    ):
        gmail_oauth_service.disconnect(USER_ID)

    assert post.call_args.args[0] == GOOGLE_REVOKE_URL
    assert post.call_args.kwargs["data"] == {"token": "refresh-value"}
    assert "DELETE FROM gmail_connections" in delete_cursor.execute.call_args.args[0]


def test_disconnect_is_a_noop_without_a_connection():
    read_ctx, _ = _fake_db(None)

    with (
        patch("app.modules.gmail.service.get_db_connection", return_value=read_ctx),
        patch.object(gmail_oauth_service._client, "post") as post,
    ):
        gmail_oauth_service.disconnect(USER_ID)

    post.assert_not_called()


def test_disconnect_keeps_connection_when_google_is_unreachable():
    read_ctx, _ = _fake_db(("encrypted-refresh", None))

    with (
        patch(
            "app.modules.gmail.service.get_db_connection",
            return_value=read_ctx,
        ) as get_conn,
        patch("app.modules.gmail.service.decrypt_token", return_value="refresh-value"),
        patch.object(
            gmail_oauth_service._client,
            "post",
            side_effect=httpx.ConnectError("unreachable"),
        ),
        pytest.raises(GmailProviderError),
    ):
        gmail_oauth_service.disconnect(USER_ID)

    # Only the read connection was opened; the delete never ran.
    assert get_conn.call_count == 1


# --- routes ------------------------------------------------------------------


def test_connect_requires_authentication(service):
    app.dependency_overrides.pop(require_auth, None)

    response = _client().get("/api/v1/gmail/connect")

    assert response.status_code in (401, 403)
    service.build_authorization_url.assert_not_called()


def test_connect_returns_authorization_url(service):
    service.build_authorization_url.return_value = (
        "https://accounts.google.com/o/oauth2/v2/auth?x=1"
    )

    response = _client().get("/api/v1/gmail/connect")

    assert response.status_code == 200
    assert response.json() == {
        "authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?x=1"
    }
    service.build_authorization_url.assert_called_once_with(USER_ID)


def test_connect_returns_503_when_not_configured(service):
    service.build_authorization_url.side_effect = GmailNotConfiguredError(
        "Gmail OAuth is not configured"
    )

    response = _client().get("/api/v1/gmail/connect")

    assert response.status_code == 503


def test_callback_is_reachable_without_bearer_token(service):
    app.dependency_overrides.pop(require_auth, None)
    service.complete_connection.return_value = {
        "connected": True,
        "scope": GMAIL_SCOPE,
        "connected_at": NOW,
    }

    response = _client().get(
        "/api/v1/gmail/callback",
        params={"code": "x", "state": "s"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "http://localhost:3000/settings?gmail=connected"
    service.complete_connection.assert_called_once_with(state="s", code="x")


def test_callback_reports_denied_consent(service):
    response = _client().get(
        "/api/v1/gmail/callback",
        params={"error": "access_denied"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "http://localhost:3000/settings?gmail=error"
    service.complete_connection.assert_not_called()


def test_callback_returns_connection_status(service):
    service.complete_connection.return_value = {
        "connected": True,
        "scope": GMAIL_SCOPE,
        "connected_at": NOW,
    }

    response = _client().get(
        "/api/v1/gmail/callback",
        params={"code": "c", "state": "s"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "http://localhost:3000/settings?gmail=connected"
    service.complete_connection.assert_called_once_with(state="s", code="c")


def test_callback_maps_invalid_state_to_400(service):
    service.complete_connection.side_effect = GmailOAuthError("Invalid or expired OAuth state")

    response = _client().get("/api/v1/gmail/callback", params={"code": "c", "state": "s"})

    assert response.status_code == 400


def test_callback_maps_google_failure_to_502(service):
    service.complete_connection.side_effect = GmailProviderError("Google rejected")

    response = _client().get("/api/v1/gmail/callback", params={"code": "c", "state": "s"})

    assert response.status_code == 502


def test_status_requires_authentication(service):
    app.dependency_overrides.pop(require_auth, None)

    response = _client().get("/api/v1/gmail/status")

    assert response.status_code in (401, 403)


def test_disconnect_requires_authentication(service):
    app.dependency_overrides.pop(require_auth, None)

    response = _client().delete("/api/v1/gmail/connection")

    assert response.status_code in (401, 403)
    service.disconnect.assert_not_called()


def test_disconnect_returns_204(service):
    response = _client().delete("/api/v1/gmail/connection")

    assert response.status_code == 204
    service.disconnect.assert_called_once_with(USER_ID)


def test_disconnect_maps_google_failure_to_502(service):
    service.disconnect.side_effect = GmailProviderError("Google unreachable")

    response = _client().delete("/api/v1/gmail/connection")

    assert response.status_code == 502


def test_status_returns_connection_state(service):
    service.get_status.return_value = {
        "connected": False,
        "scope": None,
        "connected_at": None,
        "revoked_at": None,
    }

    response = _client().get("/api/v1/gmail/status")

    assert response.status_code == 200
    assert response.json() == {
        "connected": False,
        "scope": None,
        "connected_at": None,
        "revoked_at": None,
    }
    service.get_status.assert_called_once_with(USER_ID)
