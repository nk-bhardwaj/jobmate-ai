from fastapi import APIRouter

from app.api.v1.endpoints import health
from app.modules.applications import router as applications_router
from app.modules.auth import router as auth_router
from app.modules.calendar import router as calendar_router
from app.modules.gmail import router as gmail_router
from app.modules.jobs import router as jobs_router
from app.modules.resumes import router as resumes_router
from app.modules.stats import router as stats_router

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth_router, prefix="/auth")
api_router.include_router(resumes_router, prefix="/resumes")
api_router.include_router(jobs_router, prefix="/jobs")
api_router.include_router(stats_router, prefix="/stats")
api_router.include_router(gmail_router, prefix="/gmail")
api_router.include_router(applications_router, prefix="/applications")
api_router.include_router(calendar_router, prefix="/calendar")
