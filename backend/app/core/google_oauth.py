"""Google OAuth plumbing shared by Google Calendar (and similar integrations).

Only the pieces the calendar needs: a scoped consent URL, an authorization
code exchange, refresh-token minting, and a revoke call. Gmail keeps its own
implementation untouched; new Google integrations use this helper instead of
copying the token logic again.

Tokens are never logged and errors never carry token or code values.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
import jwt

from app.core.config import settings

logger = logging.getLogger(__name__)

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"

STATE_TTL_SECONDS = 600


class GoogleOAuthError(ValueError):
    """The Google OAuth flow could not be completed or configured."""


class GoogleNotConfiguredError(GoogleOAuthError):
    """Google client credentials are missing from the environment."""


class GoogleProviderError(GoogleOAuthError):
    """Google could not be reached or rejected the request."""


class GoogleAuthorizationRevokedError(GoogleOAuthError):
    """Google no longer honours the stored refresh token; reconnect required."""


class GoogleOAuth:
    def __init__(self, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(timeout=30.0)

    def require_config(self) -> tuple[str, str, str]:
        client_id = settings.gmail_client_id
        client_secret = settings.gmail_client_secret
        redirect_uri = settings.gmail_redirect_uri
        if not client_id or not client_secret or not redirect_uri:
            raise GoogleNotConfiguredError("Google OAuth is not configured")
        return client_id, client_secret, redirect_uri

    def authorization_url(
        self,
        user_id: str,
        *,
        scope: str,
        redirect_uri: str,
        purpose: str,
        extra_params: dict[str, str] | None = None,
    ) -> str:
        client_id, _, _ = self.require_config()
        params = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": scope,
            "access_type": "offline",
            "prompt": "consent",
            "state": self.create_state(user_id, purpose),
        }
        if extra_params:
            params.update(extra_params)
        return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"

    def create_state(self, user_id: str, purpose: str) -> str:
        now = datetime.now(UTC)
        payload = {
            "sub": user_id,
            "purpose": purpose,
            "iat": now,
            "exp": now + timedelta(seconds=STATE_TTL_SECONDS),
        }
        return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)

    def decode_state(self, state: str | None, purpose: str) -> str:
        if not state:
            raise GoogleOAuthError("Missing OAuth state")
        try:
            payload = jwt.decode(
                state, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
            )
        except jwt.PyJWTError as e:
            raise GoogleOAuthError("Invalid or expired OAuth state") from e
        user_id = payload.get("sub")
        if payload.get("purpose") != purpose or not user_id:
            raise GoogleOAuthError("Invalid OAuth state")
        return user_id

    def exchange_code(self, code: str, redirect_uri: str) -> dict:
        client_id, client_secret, _ = self.require_config()
        try:
            response = self._client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "code": code,
                    "grant_type": "authorization_code",
                    "redirect_uri": redirect_uri,
                },
            )
        except httpx.HTTPError as e:
            raise GoogleProviderError("Could not reach Google to complete the connection") from e
        if response.status_code != 200:
            raise GoogleProviderError("Google rejected the authorization code")
        payload = response.json()
        return payload if isinstance(payload, dict) else {}

    def refresh_access_token(self, refresh_token: str) -> str:
        """Mint a short-lived access token, raising on rejection."""

        client_id, client_secret, _ = self.require_config()
        try:
            response = self._client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
            )
        except httpx.HTTPError as e:
            raise GoogleProviderError("Could not reach Google to refresh the access token") from e

        try:
            payload = response.json()
        except ValueError:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}

        if response.status_code == 200:
            access_token = payload.get("access_token")
            if isinstance(access_token, str) and access_token:
                return access_token
            raise GoogleProviderError("Google returned no access token")

        if response.status_code in (400, 401) and payload.get("error") == "invalid_grant":
            raise GoogleAuthorizationRevokedError("Google authorization was revoked; reconnect")
        raise GoogleProviderError("Google rejected the token refresh")

    def revoke(self, refresh_token: str) -> None:
        try:
            self._client.post(GOOGLE_REVOKE_URL, data={"token": refresh_token})
        except httpx.HTTPError as e:
            raise GoogleProviderError("Could not reach Google to revoke access") from e
