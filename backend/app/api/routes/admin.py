"""Admin endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status
from uuid import UUID

from app.schemas.standard import StandardCreate, StandardUpdate, StandardResponse, StandardListResponse, StandardSearchParams
from app.schemas.metrics import SystemMetrics
from app.core.security import get_current_admin
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.repositories.standards_repository import standards_repository
from app.services.metrics_service import metrics_service

logger = get_logger(__name__)
router = APIRouter()


@router.post("/admin/standards", response_model=StandardResponse, status_code=status.HTTP_201_CREATED)
async def create_standard(
    standard: StandardCreate,
    current_user: dict = Depends(get_current_admin)
) -> StandardResponse:
    """Create a new standard (admin only)."""
    created = await standards_repository.create(standard)
    return StandardResponse(**created)


@router.put("/admin/standards/{standard_id}", response_model=StandardResponse)
async def update_standard(
    standard_id: UUID,
    update: StandardUpdate,
    current_user: dict = Depends(get_current_admin)
) -> StandardResponse:
    """Update a standard (admin only)."""
    updated = await standards_repository.update(standard_id, update)
    return StandardResponse(**updated)


@router.delete("/admin/standards/{standard_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_standard(
    standard_id: UUID,
    current_user: dict = Depends(get_current_admin)
) -> None:
    """Delete (withdraw) a standard (admin only)."""
    success = await standards_repository.delete(standard_id)
    if not success:
        raise NotFoundError(detail=f"Standard not found: {standard_id}", extra={"standard_id": str(standard_id)})


@router.get("/admin/standards", response_model=StandardListResponse)
async def admin_list_standards(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_admin)
) -> StandardListResponse:
    """List all standards with admin access (admin only)."""
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        params = StandardSearchParams(page=page, page_size=page_size, status=status, category=category)
        logger.info(f"Admin standards request: page={page}, page_size={page_size}, status={status}, category={category}, user={current_user.get('email')}")
        result = await standards_repository.get_all(params)
        logger.info(f"Admin standards success: {len(result.get('items', []))} items returned")
        return StandardListResponse(**result)
    except Exception as e:
        logger.error(f"Admin standards error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/admin/metrics", response_model=SystemMetrics)
async def get_metrics(
    current_user: dict = Depends(get_current_admin)
) -> SystemMetrics:
    """Get system metrics (admin only)."""
    return SystemMetrics(**metrics_service.get_system_metrics())