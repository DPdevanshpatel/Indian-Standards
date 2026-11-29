"""Recommendation history endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from uuid import UUID

from app.schemas.recommendation import RecommendationHistoryItem
from app.core.security import get_current_user
from app.core.logging import get_logger
from app.repositories.history_repository import history_repository

logger = get_logger(__name__)
router = APIRouter()


@router.get("/recommendations/history")
async def get_history(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    current_user: dict = Depends(get_current_user)
) -> dict:
    """Get user's recommendation history."""
    user_id = UUID(current_user["user_id"])
    result = await history_repository.get_user_history(user_id, page, page_size)
    return result


@router.get("/recommendations/history/recent")
async def get_recent_history(
    limit: int = Query(10, ge=1, le=50, description="Number of recent searches"),
    current_user: dict = Depends(get_current_user)
) -> list:
    """Get user's recent searches."""
    user_id = UUID(current_user["user_id"])
    return await history_repository.get_recent_searches(user_id, limit)