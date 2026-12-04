import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import api_router
from app.core.config import settings
from app.core.database import db_pool
from app.core.exceptions import add_exception_handlers
from app.modules.resumes.service import resume_service

logger = logging.getLogger(__name__)
_recovery_tasks: set[asyncio.Task] = set()
_PARSE_RECOVERY_INTERVAL_SECONDS = 30


async def _resume_parsing_loop() -> None:
    """Periodically recover and process persisted resume parsing jobs.

    Uploads and manual parse requests schedule work immediately via FastAPI
    background tasks. This loop is the safety net: it picks up jobs whose
    in-process task was lost (for example after a restart) and resets stale
    ``PROCESSING`` rows back to ``PENDING``.
    """

    while True:
        try:
            resume_ids = await asyncio.to_thread(resume_service.recover_incomplete_jobs)
            for resume_id in resume_ids:
                await asyncio.to_thread(resume_service.parse_resume, resume_id)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Resume parsing recovery iteration failed")
        await asyncio.sleep(_PARSE_RECOVERY_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler.

    Startup:
        - Initialize the PostgreSQL connection pool
        - Ensure pgvector extension is available
        - Re-queue resume parsing jobs that were pending or interrupted

    Shutdown:
        - Stop the parsing recovery loop
        - Close all pooled connections
    """
    # Startup
    db_pool.startup()

    recovery_loop = asyncio.create_task(_resume_parsing_loop())
    _recovery_tasks.add(recovery_loop)
    recovery_loop.add_done_callback(_recovery_tasks.discard)

    try:
        yield
    finally:
        # Shutdown
        for task in list(_recovery_tasks):
            task.cancel()
        _recovery_tasks.clear()
        db_pool.shutdown()


app = FastAPI(
    title=settings.app_name,
    description="AI-powered job search and application assistant",
    version=settings.app_version,
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

add_exception_handlers(app)

app.include_router(api_router, prefix="/api/v1")


@app.get("/health/db", tags=["Health"])
async def database_health():
    """Database health check endpoint.

    Executes ``SELECT 1`` against the connection pool.
    Does not expose any credentials.
    """
    return db_pool.health_check()
