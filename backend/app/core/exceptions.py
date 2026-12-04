from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.config import settings


async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler for unhandled exceptions."""
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


async def http_exception_handler(request: Request, exc: Exception):
    """Global handler for HTTPException."""
    status_code = getattr(exc, "status_code", 500)
    detail = getattr(exc, "detail", "Internal server error")
    return JSONResponse(
        status_code=status_code,
        content={"detail": detail},
    )


def add_exception_handlers(app: FastAPI) -> None:
    """Add global exception handlers to the FastAPI app."""
    from fastapi.exceptions import HTTPException

    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(Exception, global_exception_handler)