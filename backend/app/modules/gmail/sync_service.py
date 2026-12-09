"""Gmail ingestion orchestration: fetch -> classify -> extract -> store -> match.

The run row in PostgreSQL is the source of truth (same atomic claim/recovery
pattern as discovery and resume parsing), so duplicate task deliveries are
harmless. Per-message ids are recorded in ``gmail_processed_messages`` so a
re-sync never classifies or stores the same email twice.

Incremental syncs narrow the Gmail query with ``after:`` (last successful sync
minus one hour of overlap, deduplicated by message id) while the 30-day
lookback cap always applies. Only the connected user's mailbox is read, with
the ``gmail.readonly`` scope; nothing is ever sent, modified, or deleted.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from psycopg import InterfaceError, OperationalError

from app.ai import ai_client
from app.ai.exceptions import AIError, AIStructuredOutputError
from app.core.config import settings
from app.core.database import get_db_connection
from app.modules.gmail.extraction import (
    EmailCategory,
    analyze_email,
    looks_job_related,
    to_normalized_jobs,
)
from app.modules.gmail.schemas import GmailSyncStatus
from app.modules.gmail.service import (
    GmailAuthorizationRevokedError,
    GmailNotConnectedError,
    GmailOAuthService,
    GmailProviderError,
    gmail_oauth_service,
)
from app.modules.jobs.matching import match_jobs_for_user
from app.modules.jobs.providers.gmail import (
    GmailApiError,
    GmailAuthorizationError,
    GmailProvider,
    build_search_query,
)
from app.modules.jobs.repository import JobRepository, job_repository

logger = logging.getLogger(__name__)

_STALE_PROCESSING_INTERVAL = "15 minutes"

_RUN_COLUMNS = (
    "id, status, messages_found, messages_processed, jobs_extracted, jobs_stored, "
    "matches_created, error, created_at, started_at, completed_at"
)


class GmailSyncError(ValueError):
    """The sync request cannot be started."""


class GmailSyncNotConnectedError(GmailSyncError):
    """No usable Gmail connection exists for this user."""


@dataclass(frozen=True)
class _Counters:
    messages_found: int = 0
    messages_processed: int = 0
    jobs_extracted: int = 0
    jobs_stored: int = 0


def _run_dict(row) -> dict:
    return {
        "id": str(row[0]),
        "status": row[1],
        "messages_found": int(row[2] or 0),
        "messages_processed": int(row[3] or 0),
        "jobs_extracted": int(row[4] or 0),
        "jobs_stored": int(row[5] or 0),
        "matches_created": int(row[6] or 0),
        "error": row[7][:500] if isinstance(row[7], str) else None,
        "created_at": row[8],
        "started_at": row[9],
        "completed_at": row[10],
    }


class GmailSyncService:
    """Runs one bounded Gmail synchronization for one user."""

    def __init__(
        self,
        *,
        provider: GmailProvider | None = None,
        repository: JobRepository | None = None,
        oauth_service: GmailOAuthService | None = None,
        ai=None,
        max_messages: int | None = None,
        max_pages: int | None = None,
        sync_days: int | None = None,
        max_attempts: int | None = None,
    ) -> None:
        self._provider = provider
        self._repository = repository or job_repository
        self._oauth = oauth_service or gmail_oauth_service
        self._ai = ai or ai_client
        self._max_messages = (
            max_messages if max_messages is not None else settings.gmail_sync_max_messages
        )
        self._max_pages = max_pages if max_pages is not None else settings.gmail_sync_max_pages
        self._sync_days = sync_days if sync_days is not None else settings.gmail_sync_days
        self._max_attempts = (
            max_attempts if max_attempts is not None else settings.gmail_sync_max_attempts
        )

    # ------------------------------------------------------------------
    # Public API (routes and Celery task)
    # ------------------------------------------------------------------

    def request_sync(self, user_id: str) -> dict:
        """Return the active run, or create one. Raises when not connected."""

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT revoked_at FROM gmail_connections WHERE user_id = %s", (user_id,))
            connection = cur.fetchone()
            if connection is None:
                raise GmailSyncNotConnectedError("Gmail is not connected")
            if connection[0] is not None:
                raise GmailSyncNotConnectedError("Gmail authorization was revoked; reconnect Gmail")

            cur.execute(
                f"""
                SELECT {_RUN_COLUMNS}
                FROM gmail_sync_runs
                WHERE user_id = %s AND status IN (%s, %s)
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (user_id, GmailSyncStatus.PENDING.value, GmailSyncStatus.PROCESSING.value),
            )
            active = cur.fetchone()
            if active is not None:
                conn.commit()
                return _run_dict(active)

            cur.execute(
                f"""
                INSERT INTO gmail_sync_runs (user_id, status)
                SELECT %s, %s
                WHERE NOT EXISTS (
                    SELECT 1 FROM gmail_sync_runs
                    WHERE user_id = %s AND status IN (%s, %s)
                )
                RETURNING {_RUN_COLUMNS}
                """,
                (
                    user_id,
                    GmailSyncStatus.PENDING.value,
                    user_id,
                    GmailSyncStatus.PENDING.value,
                    GmailSyncStatus.PROCESSING.value,
                ),
            )
            created = cur.fetchone()
            conn.commit()

        if created is not None:
            return _run_dict(created)

        # Lost a creation race with another request: return the winner.
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT {_RUN_COLUMNS}
                FROM gmail_sync_runs
                WHERE user_id = %s AND status IN (%s, %s)
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (user_id, GmailSyncStatus.PENDING.value, GmailSyncStatus.PROCESSING.value),
            )
            active = cur.fetchone()
        if active is None:
            raise GmailSyncError("Could not create a Gmail sync run")
        return _run_dict(active)

    def get_sync_status(self, user_id: str) -> dict:
        """Return the latest run for this user (or ``None``)."""

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT {_RUN_COLUMNS}
                FROM gmail_sync_runs
                WHERE user_id = %s
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (user_id,),
            )
            row = cur.fetchone()

        return {"last_run": _run_dict(row) if row is not None else None}

    def run_sync(self, sync_run_id: str) -> dict | None:
        """Execute one claimed run.

        Returns a summary on completion and ``None`` when the run is not
        claimable or failed permanently. Transient failures (Gmail API, AI,
        database) reset the run to ``PENDING`` and raise so Celery retries;
        revoked authorization is permanent and marks the connection revoked.
        """

        claimed = self._claim_run(sync_run_id)
        if claimed is None:
            logger.info("Gmail sync run %s is not claimable; skipping", sync_run_id)
            return None

        user_id, attempts, run_created_at = claimed

        try:
            access_token = self._oauth.get_access_token(user_id)
            counters = self._ingest(user_id, access_token)

            # Reuse the existing AI matching pipeline. It picks the user's
            # newest parsed resume and evaluates jobs stored during this run.
            matches = match_jobs_for_user(user_id, since=run_created_at)

            self._mark_completed(sync_run_id, counters, matches)
            self._touch_last_synced(user_id)
            logger.info(
                "Gmail sync run %s completed: %d email(s) processed, %d job(s) stored, "
                "%d match(es) created",
                sync_run_id,
                counters.messages_processed,
                counters.jobs_stored,
                matches,
            )
            return {
                "gmail_sync_run_id": sync_run_id,
                "status": GmailSyncStatus.COMPLETED.value,
                "messages_processed": counters.messages_processed,
                "jobs_stored": counters.jobs_stored,
                "matches_created": matches,
            }

        except (GmailNotConnectedError, GmailAuthorizationRevokedError) as exc:
            self._mark_failed(sync_run_id, str(exc))
            return None
        except GmailAuthorizationError:
            self._oauth.mark_revoked(user_id)
            self._mark_failed(sync_run_id, "Gmail authorization was rejected; reconnect Gmail")
            return None
        except (
            AIError,
            GmailApiError,
            GmailProviderError,
            OperationalError,
            InterfaceError,
        ) as exc:
            if attempts >= self._max_attempts:
                self._mark_failed(sync_run_id, f"Failed after {attempts} attempt(s): {exc}")
                return None
            self._reset_to_pending(sync_run_id)
            raise
        except ValueError as exc:
            self._mark_failed(sync_run_id, f"{type(exc).__name__}: {exc}")
            return None

    # ------------------------------------------------------------------
    # Ingestion
    # ------------------------------------------------------------------

    def _get_provider(self) -> GmailProvider:
        if self._provider is None:
            # Lazily created so importing the service opens no HTTP client.
            self._provider = GmailProvider()
        return self._provider

    def _ingest(self, user_id: str, access_token: str) -> _Counters:
        provider = self._get_provider()
        query = build_search_query(self._sync_days, after=self._sync_lower_bound(user_id))
        message_ids = self._collect_message_ids(provider, access_token, query)

        processed = 0
        extracted = 0
        stored = 0
        for message_id in message_ids:
            if self._is_processed(user_id, message_id):
                continue
            job_count, stored_count = self._process_message(
                user_id, message_id, access_token, provider
            )
            processed += 1
            extracted += job_count
            stored += stored_count

        return _Counters(
            messages_found=len(message_ids),
            messages_processed=processed,
            jobs_extracted=extracted,
            jobs_stored=stored,
        )

    def _sync_lower_bound(self, user_id: str) -> datetime:
        """Incremental start: last sync minus an overlap hour, capped at N days."""

        window_start = datetime.now(UTC) - timedelta(days=self._sync_days)
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT last_synced_at FROM gmail_connections WHERE user_id = %s", (user_id,)
            )
            row = cur.fetchone()

        last_synced = row[0] if row is not None else None
        if last_synced is not None and last_synced > window_start:
            return max(window_start, last_synced - timedelta(hours=1))
        return window_start

    def _collect_message_ids(
        self, provider: GmailProvider, access_token: str, query: str
    ) -> list[str]:
        ids: list[str] = []
        seen: set[str] = set()
        page_token: str | None = None
        pages = 0

        while pages < self._max_pages and len(ids) < self._max_messages:
            remaining = self._max_messages - len(ids)
            batch, page_token = provider.list_message_ids(
                access_token,
                query,
                page_token=page_token,
                max_results=min(100, remaining),
            )
            for message_id in batch:
                if message_id not in seen and len(ids) < self._max_messages:
                    seen.add(message_id)
                    ids.append(message_id)
            pages += 1
            if not page_token:
                break

        return ids

    def _process_message(
        self,
        user_id: str,
        message_id: str,
        access_token: str,
        provider: GmailProvider,
    ) -> tuple[int, int]:
        """Return ``(jobs extracted, jobs stored)`` for one message."""

        email = provider.get_message(access_token, message_id)
        if email is None:
            self._mark_processed(user_id, message_id, EmailCategory.OTHER, 0)
            return 0, 0

        # Cheap keyword guard: obvious non-job mail never reaches Groq.
        if not looks_job_related(email.subject, email.body):
            self._mark_processed(user_id, message_id, EmailCategory.OTHER, 0)
            return 0, 0

        try:
            analysis = analyze_email(email, self._ai)
        except AIStructuredOutputError:
            # The email itself is unusable (unclassifiable output). Record it
            # so it is not retried forever; do not fail the whole run.
            logger.warning("Skipping unclassifiable Gmail message %s", message_id)
            self._mark_processed(user_id, message_id, EmailCategory.OTHER, 0)
            return 0, 0

        jobs = to_normalized_jobs(email, analysis)
        stored = self._repository.store_jobs(jobs).stored if jobs else 0
        self._mark_processed(user_id, message_id, analysis.category, len(jobs))
        return len(jobs), stored

    # ------------------------------------------------------------------
    # Per-message and run state in PostgreSQL
    # ------------------------------------------------------------------

    def _is_processed(self, user_id: str, message_id: str) -> bool:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM gmail_processed_messages WHERE user_id = %s AND message_id = %s",
                (user_id, message_id),
            )
            return cur.fetchone() is not None

    def _mark_processed(
        self,
        user_id: str,
        message_id: str,
        category: EmailCategory,
        jobs_extracted: int,
    ) -> None:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO gmail_processed_messages (
                    user_id, message_id, classification, jobs_extracted
                ) VALUES (%s, %s, %s, %s)
                ON CONFLICT (user_id, message_id) DO NOTHING
                """,
                (user_id, message_id, category.value, jobs_extracted),
            )
            conn.commit()

    def _touch_last_synced(self, user_id: str) -> None:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE gmail_connections SET last_synced_at = now() WHERE user_id = %s",
                (user_id,),
            )
            conn.commit()

    def _claim_run(self, sync_run_id: str) -> tuple[str, int, datetime] | None:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                UPDATE gmail_sync_runs
                SET status = %s,
                    attempts = attempts + 1,
                    error = NULL,
                    started_at = now()
                WHERE id = %s
                  AND (status = %s
                       OR (status = %s AND started_at < now() - interval '{_STALE_PROCESSING_INTERVAL}'))
                RETURNING user_id, attempts, created_at
                """,
                (
                    GmailSyncStatus.PROCESSING.value,
                    sync_run_id,
                    GmailSyncStatus.PENDING.value,
                    GmailSyncStatus.PROCESSING.value,
                ),
            )
            row = cur.fetchone()
            conn.commit()

        if row is None:
            return None
        return str(row[0]), int(row[1]), row[2]

    def _mark_completed(self, sync_run_id: str, counters: _Counters, matches: int) -> None:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE gmail_sync_runs
                SET status = %s,
                    messages_found = %s,
                    messages_processed = %s,
                    jobs_extracted = %s,
                    jobs_stored = %s,
                    matches_created = %s,
                    error = NULL,
                    completed_at = now()
                WHERE id = %s
                """,
                (
                    GmailSyncStatus.COMPLETED.value,
                    counters.messages_found,
                    counters.messages_processed,
                    counters.jobs_extracted,
                    counters.jobs_stored,
                    matches,
                    sync_run_id,
                ),
            )
            conn.commit()

    def _mark_failed(self, sync_run_id: str, error: str) -> None:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE gmail_sync_runs SET status = %s, error = %s WHERE id = %s",
                (GmailSyncStatus.FAILED.value, error[:2000], sync_run_id),
            )
            conn.commit()

    def _reset_to_pending(self, sync_run_id: str) -> None:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE gmail_sync_runs
                SET status = %s, error = NULL, started_at = NULL
                WHERE id = %s
                """,
                (GmailSyncStatus.PENDING.value, sync_run_id),
            )
            conn.commit()


gmail_sync_service = GmailSyncService()
