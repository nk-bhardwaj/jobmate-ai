"""Gmail OAuth 2.0 (Google Web Application flow) connection lifecycle.

Scope: the user's Gmail inbox, read-only. Only a refresh token is persisted,
encrypted at rest. No email is fetched here.
"""

from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
import jwt

from app.core.config import settings
from app.core.crypto import TokenEncryptionError, decrypt_token, encrypt_token
from app.core.database import get_db_connection

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
GMAIL_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"

# Signed state tokens are short-lived: they only need to survive the consent
# screen redirect.
STATE_TTL_SECONDS = 600

_UPSERT_CONNECTION = """
INSERT INTO gmail_connections (user_id, encrypted_refresh_token, scope)
VALUES (%s, %s, %s)
ON CONFLICT (user_id) DO UPDATE
SET encrypted_refresh_token = EXCLUDED.encrypted_refresh_token,
    scope = EXCLUDED.scope,
    revoked_at = NULL,
    last_synced_at = NULL,
    updated_at = now()
RETURNING scope, created_at
"""

_SELECT_CONNECTION = """
SELECT scope, created_at, revoked_at FROM gmail_connections WHERE user_id = %s
"""

_SELECT_REFRESH_TOKEN = """
SELECT encrypted_refresh_token, revoked_at FROM gmail_connections WHERE user_id = %s
"""

_MARK_REVOKED = """
UPDATE gmail_connections
SET revoked_at = COALESCE(revoked_at, now()), updated_at = now()
WHERE user_id = %s
"""

_DELETE_CONNECTION = """
DELETE FROM gmail_connections WHERE user_id = %s
"""


class GmailOAuthError(ValueError):
    """The OAuth flow could not be completed."""


class GmailNotConfiguredError(GmailOAuthError):
    """Google OAuth credentials are missing from the environment."""


class GmailProviderError(GmailOAuthError):
    """Google could not be reached or rejected the token exchange."""


class GmailNotConnectedError(GmailOAuthError):
    """The user has not connected a Gmail account."""


class GmailAuthorizationRevokedError(GmailOAuthError):
    """Google no longer honours the stored refresh token; reconnect required."""


class GmailOAuthService:
    def __init__(self) -> None:
        self._client = httpx.Client(timeout=30.0)

    def build_authorization_url(self, user_id: str) -> str:
        """Return the Google consent URL for this user.

        ``access_type=offline`` plus ``prompt=consent`` is what makes Google
        return a refresh token on every (re)connect.
        """
        client_id, _, redirect_uri = self._require_config()
        params = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": GMAIL_SCOPE,
            "access_type": "offline",
            "prompt": "consent",
            "state": self._create_state(user_id),
        }
        return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"

    def complete_connection(self, state: str | None, code: str | None) -> dict:
        """Verify the callback state, exchange the code, and persist the token."""
        user_id = self._decode_state(state)
        if not code:
            raise GmailOAuthError("Missing authorization code")

        tokens = self._exchange_code(code)
        refresh_token = tokens.get("refresh_token")
        if not refresh_token:
            raise GmailOAuthError(
                "Google did not return a refresh token; reconnect to grant offline access"
            )

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                _UPSERT_CONNECTION,
                (user_id, encrypt_token(refresh_token), tokens.get("scope") or GMAIL_SCOPE),
            )
            row = cur.fetchone()
            conn.commit()

        return {
            "connected": True,
            "scope": row[0] if row else GMAIL_SCOPE,
            "connected_at": row[1] if row else None,
        }

    def get_status(self, user_id: str) -> dict:
        """Return whether the user has a usable Gmail connection."""
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(_SELECT_CONNECTION, (user_id,))
            row = cur.fetchone()
            conn.commit()

        if row is None:
            return {"connected": False, "scope": None, "connected_at": None, "revoked_at": None}
        revoked_at = row[2]
        return {
            "connected": revoked_at is None,
            "scope": row[0],
            "connected_at": row[1],
            "revoked_at": revoked_at,
        }

    def get_access_token(self, user_id: str) -> str:
        """Exchange the stored refresh token for a short-lived access token.

        Raises ``GmailNotConnectedError`` when no connection exists and
        ``GmailAuthorizationRevokedError`` (marking the connection revoked)
        when Google reports ``invalid_grant``.
        """

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(_SELECT_REFRESH_TOKEN, (user_id,))
            row = cur.fetchone()
            conn.commit()

        if row is None:
            raise GmailNotConnectedError("Gmail is not connected")
        if row[1] is not None:
            raise GmailAuthorizationRevokedError("Gmail authorization was revoked; reconnect Gmail")

        client_id, client_secret, _ = self._require_config()
        try:
            response = self._client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "refresh_token": decrypt_token(row[0]),
                    "grant_type": "refresh_token",
                },
            )
        except httpx.HTTPError as e:
            raise GmailProviderError("Could not reach Google to refresh the Gmail token") from e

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
            raise GmailProviderError("Google returned no Gmail access token")

        if response.status_code in (400, 401) and payload.get("error") == "invalid_grant":
            self.mark_revoked(user_id)
            raise GmailAuthorizationRevokedError("Gmail authorization was revoked; reconnect Gmail")
        raise GmailProviderError("Google rejected the Gmail token refresh")

    def mark_revoked(self, user_id: str) -> None:
        """Flag the connection so the UI can ask the user to reconnect."""
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(_MARK_REVOKED, (user_id,))
            conn.commit()

    def disconnect(self, user_id: str) -> None:
        """Revoke the stored refresh token at Google, then delete the connection.

        Deleting the local row is what actually removes Northline's access; the
        Google revoke call is best effort and only aborts the request when Google
        is unreachable, so the user can retry without losing the stored token.
        """

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(_SELECT_REFRESH_TOKEN, (user_id,))
            row = cur.fetchone()

        if row is None:
            return

        try:
            refresh_token = decrypt_token(row[0])
        except TokenEncryptionError:
            # Undecryptable ciphertext is unusable; drop the row below.
            refresh_token = None

        if refresh_token:
            try:
                self._client.post(GOOGLE_REVOKE_URL, data={"token": refresh_token})
            except httpx.HTTPError as e:
                raise GmailProviderError(
                    "Could not reach Google to revoke the Gmail connection"
                ) from e

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(_DELETE_CONNECTION, (user_id,))
            conn.commit()

    def _require_config(self) -> tuple[str, str, str]:
        client_id = settings.gmail_client_id
        client_secret = settings.gmail_client_secret
        redirect_uri = settings.gmail_redirect_uri
        if not client_id or not client_secret or not redirect_uri:
            raise GmailNotConfiguredError("Gmail OAuth is not configured")
        return client_id, client_secret, redirect_uri

    def _create_state(self, user_id: str) -> str:
        now = datetime.now(UTC)
        payload = {
            "sub": user_id,
            "purpose": "gmail_oauth",
            "iat": now,
            "exp": now + timedelta(seconds=STATE_TTL_SECONDS),
        }
        return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)

    def _decode_state(self, state: str | None) -> str:
        if not state:
            raise GmailOAuthError("Missing OAuth state")
        try:
            payload = jwt.decode(
                state,
                settings.jwt_secret_key,
                algorithms=[settings.jwt_algorithm],
            )
        except jwt.PyJWTError as e:
            raise GmailOAuthError("Invalid or expired OAuth state") from e

        user_id = payload.get("sub")
        if payload.get("purpose") != "gmail_oauth" or not user_id:
            raise GmailOAuthError("Invalid OAuth state")
        return user_id

    def _exchange_code(self, code: str) -> dict:
        client_id, client_secret, redirect_uri = self._require_config()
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
            raise GmailProviderError("Could not reach Google to complete the connection") from e

        if response.status_code != 200:
            raise GmailProviderError("Google rejected the authorization code")
        return response.json()


gmail_oauth_service = GmailOAuthService()
