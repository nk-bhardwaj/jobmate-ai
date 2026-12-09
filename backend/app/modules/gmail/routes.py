from fastapi import APIRouter, Depends, HTTPException, status

from app.core.crypto import TokenEncryptionError
from app.modules.gmail.schemas import GmailConnectionStatus, GmailConnectResponse
from app.modules.gmail.service import (
    GmailNotConfiguredError,
    GmailOAuthError,
    GmailOAuthService,
    GmailProviderError,
    gmail_oauth_service,
)

router = APIRouter(tags=["Gmail"])

_gmail_service = gmail_oauth_service


def _get_service() -> GmailOAuthService:
    return _gmail_service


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


@router.get("/callback", response_model=GmailConnectionStatus)
async def gmail_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    service: GmailOAuthService = Depends(_get_service),
):
    """Google redirect target. Identity comes from the signed ``state`` value."""
    if error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google authorization was denied",
        )

    try:
        connection = service.complete_connection(state=state, code=code)
    except GmailNotConfiguredError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except TokenEncryptionError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except GmailProviderError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e)) from e
    except GmailOAuthError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

    return GmailConnectionStatus(**connection)


@router.get("/status", response_model=GmailConnectionStatus)
async def gmail_status(
    user_id: str = Depends(_get_require_auth()),
    service: GmailOAuthService = Depends(_get_service),
):
    """Report whether the authenticated user has connected a Gmail account."""
    return GmailConnectionStatus(**service.get_status(user_id))
