"""Job provider adapters."""

from app.modules.jobs.providers.base import JobPage, JobProvider, JobProviderError
from app.modules.jobs.providers.himalayas import HimalayasProvider
from app.modules.jobs.providers.jobicy import JobicyProvider

__all__ = [
    "HimalayasProvider",
    "JobPage",
    "JobProvider",
    "JobProviderError",
    "JobicyProvider",
]
