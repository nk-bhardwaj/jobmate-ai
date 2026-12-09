from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class GmailConnectResponse(BaseModel):
    """Google consent screen URL the user must visit to start the flow."""

    authorization_url: str


class GmailConnectionStatus(BaseModel):
    """Connection state only. Tokens and credentials are never returned."""

    connected: bool
    scope: str | None = None
    connected_at: datetime | None = None
    revoked_at: datetime | None = None


class GmailSyncStatus(StrEnum):
    """Lifecycle states for a Gmail synchronization run (mirrors discovery)."""

    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class GmailSyncRunResponse(BaseModel):
    id: str
    status: GmailSyncStatus
    messages_found: int = 0
    messages_processed: int = 0
    jobs_extracted: int = 0
    jobs_stored: int = 0
    matches_created: int = 0
    error: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


class GmailSyncStatusResponse(BaseModel):
    last_run: GmailSyncRunResponse | None = None
