"""Standards catalogue endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status
from uuid import UUID

from app.schemas.standard import StandardResponse, StandardListResponse, StandardSearchParams
from app.core.security import get_current_user
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.repositories.standards_repository import standards_repository

logger = get_logger(__name__)
router = APIRouter()


@router.get("/standards", response_model=StandardListResponse)
async def list_standards(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    status: Optional[str] = Query(None, description="Filter by status"),
    category: Optional[str] = Query(None, description="Filter by category"),
    current_user: dict = Depends(get_current_user)
) -> StandardListResponse:
    """Get paginated list of standards."""
    params = StandardSearchParams(page=page, page_size=page_size, status=status, category=category)
    result = await standards_repository.get_all(params)
    return StandardListResponse(**result)


@router.get("/standards/{standard_id}", response_model=StandardResponse)
async def get_standard(
    standard_id: UUID,
    current_user: dict = Depends(get_current_user)
) -> StandardResponse:
    """Get a standard by ID."""
    standard = await standards_repository.get_by_id(standard_id)
    return StandardResponse(**standard)