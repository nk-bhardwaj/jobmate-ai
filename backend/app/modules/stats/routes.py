"""Authenticated per-user stats endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.modules.stats.schemas import UserStatsResponse
from app.modules.stats.service import StatsService, stats_service

router = APIRouter(tags=["Stats"])

_stats_service = stats_service


def _get_service() -> StatsService:
    return _stats_service


def _get_require_auth():
    from app.core.middleware import require_auth

    return require_auth


@router.get("", response_model=UserStatsResponse)
async def get_user_stats(
    user_id: str = Depends(_get_require_auth()),
    service: StatsService = Depends(_get_service),
):
    """Return aggregate counters for the authenticated user."""

    try:
        data = service.get_user_stats(user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return UserStatsResponse(**data)
