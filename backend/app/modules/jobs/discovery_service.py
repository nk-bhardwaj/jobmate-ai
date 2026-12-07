"""Database-backed job discovery orchestration.

Wires the earlier parts into one background workflow:

    atomically claim the run (PENDING -> PROCESSING)
    -> load the run's resume ``parsed_data`` (ownership validated)
    -> generate provider-neutral search queries (existing AI module)
    -> persist the generated queries on the run
    -> fetch jobs per provider (page or cursor pagination, capped)
    -> store jobs through the shared repository (deduped upserts)
    -> COMPLETED (at least one provider OK) or FAILED

PostgreSQL is the source of truth (same pattern as resume parsing). A
conditional ``UPDATE`` claims the run, so duplicate task deliveries are
harmless: only one worker can flip a claimable run to ``PROCESSING``.

``jobs_found`` definition: the number of unique job listings
(``(provider, external_id)``) upserted into the shared ``jobs`` table across
all providers for this run (``inserted + updated`` from the repository).
A re-fetched listing counts once; within one run each listing is stored once
per provider.

Provider-level failures are recorded per provider (query -> error) as a JSON
object in the run's ``error`` column. One provider's failure never discards
results already stored by another; the run completes when at least one
provider succeeds and fails only when every attempted provider fails.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from psycopg import InterfaceError, OperationalError
from psycopg.types.json import Jsonb

from app.ai.exceptions import AIError
from app.core.config import settings
from app.core.database import get_db_connection
from app.modules.jobs.providers.base import JobProvider, JobProviderError
from app.modules.jobs.query_generation import (
    GeneratedSearchQueries,
    InsufficientResumeDataError,
    generate_search_queries,
)
from app.modules.jobs.repository import JobRepository, job_repository
from app.modules.jobs.schemas import DiscoveryStatus, NormalizedJob
from app.modules.resumes.schemas import ParseStatus

logger = logging.getLogger(__name__)

# Same staleness window as resume parsing recovery: a PROCESSING run whose
# worker died (no chance to reset to PENDING) becomes claimable again.
_STALE_PROCESSING_INTERVAL = "15 minutes"

# Jobicy tag constraints (documented at jobicy.com/jobs-rss-feed): 2-140
# characters, comma separates OR alternatives (so a phrase must not contain one).
_JOBIKY_TAG_MIN = 2
_JOBIKY_TAG_MAX = 140


@dataclass(frozen=True)
class _ProviderOutcome:
    """Aggregated result of the provider fan-out for one run."""

    jobs_found: int
    provider_errors: dict[str, dict[str, str]]
    providers_attempted: int
    providers_succeeded: int


class JobDiscoveryService:
    """Orchestrates one job discovery run end to end."""

    def __init__(
        self,
        *,
        providers: list[JobProvider] | None = None,
        repository: JobRepository | None = None,
        max_queries: int | None = None,
        max_pages: int | None = None,
        max_jobs_per_provider: int | None = None,
        max_attempts: int | None = None,
    ) -> None:
        self._providers = providers
        self._repository = repository or job_repository
        # Conservative caps (configurable via settings) bound provider fan-out:
        # API calls per run <= len(providers) * max_queries * max_pages.
        self._max_queries = (
            max_queries if max_queries is not None else settings.discovery_max_queries
        )
        self._max_pages = max_pages if max_pages is not None else settings.discovery_max_pages
        self._max_jobs_per_provider = (
            max_jobs_per_provider
            if max_jobs_per_provider is not None
            else settings.discovery_max_jobs_per_provider
        )
        self._max_attempts = (
            max_attempts if max_attempts is not None else settings.discovery_max_attempts
        )

    # ------------------------------------------------------------------
    # Public entry point (called by the Celery task)
    # ------------------------------------------------------------------

    def run_discovery(self, discovery_run_id: str) -> dict | None:
        """Run one discovery run end to end.

        Returns a small result summary on completion and ``None`` when the run
        could not be claimed (already PROCESSING/COMPLETED/FAILED) or failed
        permanently. Transient infrastructure failures (AI provider, database
        connectivity) reset the run to ``PENDING`` and raise so the Celery
        task retries; once ``max_attempts`` is exhausted they are recorded as
        FAILED. Permanent errors (insufficient resume data, ownership
        problems) are marked FAILED without retrying.
        """

        claimed = self._claim_run(discovery_run_id)
        if claimed is None:
            logger.info("Discovery run %s is not claimable; skipping", discovery_run_id)
            return None

        user_id, resume_id, attempts = claimed

        try:
            parsed_data = self._load_resume_parsed_data(resume_id, user_id)
            queries = generate_search_queries(parsed_data)
            self._save_queries(discovery_run_id, queries)

            outcome = self._run_providers(queries)

            if outcome.providers_attempted == 0:
                self._mark_failed(discovery_run_id, "No usable search queries for any provider")
                return None

            if outcome.providers_succeeded == 0:
                message = "All providers failed: " + ", ".join(sorted(outcome.provider_errors))
                self._mark_failed(discovery_run_id, message, outcome.provider_errors)
                logger.error("Discovery run %s failed: %s", discovery_run_id, message)
                return None

            self._mark_completed(discovery_run_id, outcome.jobs_found, outcome.provider_errors)
            logger.info(
                "Discovery run %s completed with %d job(s) stored",
                discovery_run_id,
                outcome.jobs_found,
            )
            return {
                "discovery_run_id": str(discovery_run_id),
                "status": DiscoveryStatus.COMPLETED.value,
                "jobs_found": outcome.jobs_found,
            }

        except (InsufficientResumeDataError, ValueError) as exc:
            # Permanent: unusable or inaccessible resume data. No retry.
            self._mark_failed(discovery_run_id, f"{type(exc).__name__}: {exc}")
            return None
        except (AIError, OperationalError, InterfaceError) as exc:
            # Transient: let Celery retry by re-claiming, until the attempt
            # budget runs out. Keep it <= the task's Celery max_retries.
            if attempts >= self._max_attempts:
                self._mark_failed(discovery_run_id, f"Failed after {attempts} attempt(s): {exc}")
                return None
            self._reset_to_pending(discovery_run_id)
            raise

    # ------------------------------------------------------------------
    # Provider fan-out
    # ------------------------------------------------------------------

    def _get_providers(self) -> list[JobProvider]:
        if self._providers is None:
            # Imported lazily so the httpx clients exist only when a run executes.
            from app.modules.jobs.providers.himalayas import HimalayasProvider
            from app.modules.jobs.providers.jobicy import JobicyProvider

            self._providers = [HimalayasProvider(), JobicyProvider()]
        return self._providers

    def _run_providers(self, queries: GeneratedSearchQueries) -> _ProviderOutcome:
        """Search every provider, storing each provider's jobs as soon as they
        are fetched so one provider's failure cannot discard another's results."""

        provider_jobs: dict[str, int] = {}
        provider_errors: dict[str, dict[str, str]] = {}
        attempted = 0
        succeeded = 0

        for provider in self._get_providers():
            phrases = self._phrases_for_provider(queries, provider)
            if not phrases:
                logger.warning("No usable queries for provider %s; skipping", provider.name)
                continue
            attempted += 1

            jobs, errors = self._search_provider(provider, phrases)
            if errors:
                provider_errors[provider.name] = errors

            if errors and len(errors) == len(phrases):
                # Every query for this provider failed: the provider failed.
                logger.error("Provider %s failed all %d query(ies)", provider.name, len(phrases))
            else:
                succeeded += 1
                if jobs:
                    stats = self._repository.store_jobs(jobs)
                    provider_jobs[provider.name] = stats.stored
                else:
                    provider_jobs[provider.name] = 0

        return _ProviderOutcome(
            jobs_found=sum(provider_jobs.values()),
            provider_errors=provider_errors,
            providers_attempted=attempted,
            providers_succeeded=succeeded,
        )

    def _phrases_for_provider(
        self, queries: GeneratedSearchQueries, provider: JobProvider
    ) -> list[str]:
        """Translate provider-neutral queries into this provider's search phrases.

        Job titles are the primary signal; skill queries fill the remaining
        slots. The total is capped at ``max_queries``. Provider-specific
        documented constraints are applied here: Jobicy's ``tag`` must be
        2-140 characters and must not contain a comma (commas mean OR).
        """

        phrases = list(queries.job_titles) + list(queries.skill_queries)
        if provider.name == "jobicy":
            phrases = [
                phrase
                for phrase in phrases
                if _JOBIKY_TAG_MIN <= len(phrase) <= _JOBIKY_TAG_MAX and "," not in phrase
            ]
        return phrases[: self._max_queries]

    def _search_provider(
        self, provider: JobProvider, phrases: list[str]
    ) -> tuple[list[NormalizedJob], dict[str, str]]:
        """Fetch up to ``max_jobs_per_provider`` jobs for ``phrases``.

        Handles both pagination models: Himalayas is page-numbered (``page``
        increments while ``has_more``), Jobicy is cursor-based (``cursor``
        follows ``JobPage.next_cursor``). ``max_pages`` caps iterations for
        both. A failing query is recorded and the remaining queries continue.
        """

        jobs: list[NormalizedJob] = []
        errors: dict[str, str] = {}

        for phrase in phrases:
            if len(jobs) >= self._max_jobs_per_provider:
                break

            cursor: str | None = None
            page = 1
            while page <= self._max_pages and len(jobs) < self._max_jobs_per_provider:
                try:
                    if provider.name == "jobicy":
                        result = provider.search_jobs(phrase, cursor=cursor)
                    else:
                        result = provider.search_jobs(phrase, page=page)
                except JobProviderError as exc:
                    errors[phrase] = str(exc)
                    break

                jobs.extend(result.jobs)
                if len(jobs) > self._max_jobs_per_provider:
                    # Truncate to the cap; the provider keeps listing but we
                    # do not consume more pages than the cap allows.
                    jobs = jobs[: self._max_jobs_per_provider]
                    break
                if not result.has_more:
                    break
                if provider.name == "jobicy":
                    cursor = result.next_cursor
                    if cursor is None:
                        break  # has_more without a usable cursor: stop defensively
                # ``page`` doubles as the iteration counter for cursor
                # providers, so max_pages bounds both pagination models.
                page += 1

        return jobs, errors

    # ------------------------------------------------------------------
    # Run state in PostgreSQL
    # ------------------------------------------------------------------

    def _claim_run(self, discovery_run_id: str) -> tuple[str, str | None, int] | None:
        """Atomically transition a claimable run to ``PROCESSING``.

        Claimable: ``PENDING``, or ``PROCESSING`` left stale by a dead worker
        (same 15-minute window as resume parsing recovery). Fresh
        PROCESSING, COMPLETED, and FAILED runs are never re-claimed.
        """

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"""
                UPDATE job_discovery_runs
                SET status = %s,
                    attempts = attempts + 1,
                    error = NULL,
                    started_at = now()
                WHERE id = %s
                  AND (status = %s
                       OR (status = %s AND started_at < now() - interval '{_STALE_PROCESSING_INTERVAL}'))
                RETURNING user_id, resume_id, attempts
                """,
                (
                    DiscoveryStatus.PROCESSING.value,
                    discovery_run_id,
                    DiscoveryStatus.PENDING.value,
                    DiscoveryStatus.PROCESSING.value,
                ),
            )
            row = cur.fetchone()
            conn.commit()

        if row is None:
            return None
        return str(row[0]), (str(row[1]) if row[1] is not None else None), int(row[2])

    def _load_resume_parsed_data(self, resume_id: str | None, user_id: str) -> dict:
        """Load the run's resume parsed_data, validating ownership.

        Raises ``ValueError`` (treated as a permanent failure by the caller)
        when the resume is missing, owned by a different user, or has no
        parsed data yet.
        """

        if resume_id is None:
            raise ValueError("Discovery run has no resume")

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT user_id, parsed_data FROM resumes WHERE id = %s",
                (resume_id,),
            )
            row = cur.fetchone()

        if row is None:
            raise ValueError("Resume not found or access denied")
        if str(row[0]) != user_id:
            raise ValueError("Resume is not owned by the user of this discovery run")

        parsed_data = row[1]
        if isinstance(parsed_data, str):
            try:
                parsed_data = json.loads(parsed_data)
            except json.JSONDecodeError:
                parsed_data = None
        if not parsed_data:
            raise ValueError("Resume has no parsed data; parse the resume before running discovery")

        return parsed_data

    def _save_queries(self, discovery_run_id: str, queries: GeneratedSearchQueries) -> None:
        """Persist the full generated query set (the set the run was capped
        from) in the run's ``queries`` JSONB column."""

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE job_discovery_runs SET queries = %s WHERE id = %s",
                (
                    Jsonb(
                        {
                            "job_titles": queries.job_titles,
                            "skill_queries": queries.skill_queries,
                        }
                    ),
                    discovery_run_id,
                ),
            )
            conn.commit()

    def _mark_completed(
        self,
        discovery_run_id: str,
        jobs_found: int,
        provider_errors: dict[str, dict[str, str]],
    ) -> None:
        error = self._provider_error_json(provider_errors)
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE job_discovery_runs
                SET status = %s,
                    jobs_found = %s,
                    error = %s,
                    completed_at = now()
                WHERE id = %s
                """,
                (DiscoveryStatus.COMPLETED.value, jobs_found, error, discovery_run_id),
            )
            conn.commit()

    def _mark_failed(
        self,
        discovery_run_id: str,
        error: str,
        provider_errors: dict[str, dict[str, str]] | None = None,
    ) -> None:
        if provider_errors:
            error = json.dumps({"providers": provider_errors, "message": error}, ensure_ascii=False)
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE job_discovery_runs
                SET status = %s,
                    error = %s
                WHERE id = %s
                """,
                (DiscoveryStatus.FAILED.value, error[:2000], discovery_run_id),
            )
            conn.commit()

    def _reset_to_pending(self, discovery_run_id: str) -> None:
        """Return a run to ``PENDING`` so a Celery retry can re-claim it."""

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE job_discovery_runs
                SET status = %s,
                    error = NULL,
                    started_at = NULL
                WHERE id = %s
                """,
                (DiscoveryStatus.PENDING.value, discovery_run_id),
            )
            conn.commit()

    def recover_pending_runs(self, stale_minutes: int = 5) -> list[str]:
        """Return ids of ``PENDING`` runs old enough to be re-enqueued.

        A run is left ``PENDING`` when it was created but its enqueue failed.
        The age filter gives the creating parse task's own retry the first
        chance, so the periodic sweep does not race a fresh task.
        """

        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id FROM job_discovery_runs
                WHERE status = %s
                  AND created_at < now() - %s * interval '1 minute'
                ORDER BY created_at
                """,
                (DiscoveryStatus.PENDING.value, stale_minutes),
            )
            return [str(row[0]) for row in cur.fetchall()]

    @staticmethod
    def _provider_error_json(provider_errors: dict[str, dict[str, str]]) -> str | None:
        if not provider_errors:
            return None
        return json.dumps({"providers": provider_errors}, ensure_ascii=False)


def ensure_discovery_run_for_resume(resume_id: str) -> str | None:
    """Return the discovery run id to enqueue for a parsed resume.

    Creates one ``PENDING`` run per resume if none exists yet. Returns the id
    of an existing ``PENDING`` run so a failed enqueue self-heals on the next
    parse task delivery; returns ``None`` when the resume is missing, not
    ``COMPLETED``, or already has a PROCESSING/COMPLETED/FAILED run.
    """

    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT user_id, parse_status FROM resumes WHERE id = %s", (resume_id,))
        row = cur.fetchone()
        if row is None or row[1] != ParseStatus.COMPLETED.value:
            return None

        user_id = str(row[0])
        # One run per resume, enforced in SQL so duplicate task deliveries and
        # the recovery sweep cannot create a second row.
        cur.execute(
            """
            INSERT INTO job_discovery_runs (user_id, resume_id, status)
            SELECT %s, %s, %s
            WHERE NOT EXISTS (
                SELECT 1 FROM job_discovery_runs WHERE resume_id = %s
            )
            RETURNING id
            """,
            (user_id, resume_id, DiscoveryStatus.PENDING.value, resume_id),
        )
        inserted = cur.fetchone()
        conn.commit()

        if inserted is not None:
            return str(inserted[0])

        cur.execute(
            "SELECT id FROM job_discovery_runs WHERE resume_id = %s AND status = %s",
            (resume_id, DiscoveryStatus.PENDING.value),
        )
        pending = cur.fetchone()
        return str(pending[0]) if pending is not None else None


discovery_service = JobDiscoveryService()
