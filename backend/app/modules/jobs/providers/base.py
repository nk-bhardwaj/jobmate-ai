"""Provider-agnostic job search interface.

Every provider adapter (Himalayas, Jobicy, ...) implements :class:`JobProvider`
and returns normalized :class:`NormalizedJob` objects. Adapters contain no
database writes, AI calls, or scheduling — those live in the discovery
orchestration (a later part).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from app.modules.jobs.schemas import NormalizedJob


class JobProviderError(Exception):
    """Raised when a provider request fails or returns unprocessable data."""


@dataclass(frozen=True)
class JobPage:
    """One page of normalized provider results.

    Page-numbered providers (Himalayas) set ``total_count``; cursor providers
    (Jobicy) set ``next_cursor`` instead. Callers loop while ``has_more``:
    re-call with ``page + 1`` or with ``cursor=<next_cursor>``.
    """

    jobs: list[NormalizedJob]
    total_count: int | None = None
    has_more: bool = False
    next_cursor: str | None = None


class JobProvider(ABC):
    """Common interface for job provider adapters.

    ``search_jobs`` fetches a single page so callers can cap how many pages
    they consume. Adapters must skip malformed individual records but raise
    :class:`JobProviderError` for transport-level or response-level failures.
    """

    #: Provider identifier used as ``NormalizedJob.provider``.
    name: str = ""

    @abstractmethod
    def search_jobs(self, query: str, *, page: int = 1, **params: Any) -> JobPage:
        """Fetch one page of search results for ``query``.

        ``params`` carries provider-specific search parameters (for example
        ``country`` for Himalayas, ``cursor`` for Jobicy). Page-numbered
        providers use ``page`` (1-based); cursor providers ignore it and use
        the ``cursor`` param together with the returned ``next_cursor``.
        """
