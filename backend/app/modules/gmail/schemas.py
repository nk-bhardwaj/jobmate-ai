from datetime import datetime

from pydantic import BaseModel


class GmailConnectResponse(BaseModel):
    """Google consent screen URL the user must visit to start the flow."""

    authorization_url: str


class GmailConnectionStatus(BaseModel):
    """Connection state only. Tokens and credentials are never returned."""

    connected: bool
    scope: str | None = None
    connected_at: datetime | None = None
