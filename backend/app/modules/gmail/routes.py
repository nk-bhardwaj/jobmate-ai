import os

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse

from app.core.crypto import TokenEncryptionError
from app.modules.gmail.schemas import (
    GmailConnectionStatus,
    GmailConnectResponse,
    GmailSyncRunResponse,
    GmailSyncStatusResponse,
)
from app.modules.gmail.service import (
    GmailNotConfiguredError,
    GmailOAuthError,
    GmailOAuthService,
    GmailProviderError,
    gmail_oauth_service,
)
from app.modules.gmail.sync_service import (
    GmailSyncNotConnectedError,
    GmailSyncService,
    gmail_sync_service,
)
from app.workers.tasks.gmail import enqueue_gmail_sync

router = APIRouter(tags=["Gmail"])

_gmail_service = gmail_oauth_service
_sync_service = gmail_sync_service


def _get_service() -> GmailOAuthService:
    return _gmail_service


def _get_sync_service() -> GmailSyncService:
    return _sync_service


def _get_require_auth():
    from app.core.middleware import require_auth

    return require_auth


@router.get("/connect", response_model=GmailConnectResponse)
async def connect_gmail(
    user_id: str = Depends(_get_require_auth()),
    service: GmailOAuthService = Depends(_get_service),
):
    """Return the Google consent URL for the authenticated user."""
    try:
        authorization_url = service.build_authorization_url(user_id)
    except GmailNotConfiguredError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e

    return GmailConnectResponse(authorization_url=authorization_url)


@router.get("/callback")
async def gmail_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    service: GmailOAuthService = Depends(_get_service),
):
    """Google redirect target. Identity comes from the signed state value."""
    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")

    if error:
        return RedirectResponse(
            url=f"{frontend_url}/settings?gmail=error",
            status_code=303,
        )

    try:
        service.complete_connection(state=state, code=code)
    except GmailNotConfiguredError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except TokenEncryptionError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except GmailProviderError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e)) from e
    except GmailOAuthError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

    return RedirectResponse(
        url=f"{frontend_url}/settings?gmail=connected",
        status_code=303,
    )


@router.get("/status", response_model=GmailConnectionStatus)
async def gmail_status(
    user_id: str = Depends(_get_require_auth()),
    service: GmailOAuthService = Depends(_get_service),
):
    """Report whether the authenticated user has connected a Gmail account."""
    return GmailConnectionStatus(**service.get_status(user_id))


@router.delete("/connection", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_gmail(
    user_id: str = Depends(_get_require_auth()),
    service: GmailOAuthService = Depends(_get_service),
):
    """Revoke the caller's Gmail credentials and remove the connection."""
    try:
        service.disconnect(user_id)
    except GmailProviderError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e)) from e


@router.post(
    "/sync",
    response_model=GmailSyncRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_gmail_sync(
    user_id: str = Depends(_get_require_auth()),
    service: GmailSyncService = Depends(_get_sync_service),
):
    """Start (or return) a Gmail synchronization run for the caller.

    The single HTTP call is bounded: older mail and already-processed message
    ids are skipped, so repeated triggers are cheap.
    """

    try:
        data = service.request_sync(user_id)
    except GmailSyncNotConnectedError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    # The run row is the source of truth; a failed enqueue leaves it PENDING
    # and the next trigger re-publishes it.
    enqueue_gmail_sync(data["id"])
    return GmailSyncRunResponse(**data)


@router.get("/sync/status", response_model=GmailSyncStatusResponse)
async def gmail_sync_status(
    user_id: str = Depends(_get_require_auth()),
    service: GmailSyncService = Depends(_get_sync_service),
):
    """Return the caller's latest Gmail synchronization run, if any."""

    return GmailSyncStatusResponse(**service.get_sync_status(user_id))
