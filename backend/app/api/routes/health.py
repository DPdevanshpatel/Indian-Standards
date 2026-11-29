"""Health check endpoint."""

from fastapi import APIRouter
from app.schemas.recommendation import HealthResponse
from app.core.config import get_settings
from app.services.embedding_service import embedding_service
from app.services.vector_search_service import vector_search_service
from app.core.logging import get_logger
from datetime import datetime

settings = get_settings()
logger = get_logger(__name__)
router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health check endpoint."""
    checks = {
        "embedding_model": "loaded" if embedding_service._model else "not_loaded",
        "environment": settings.ENVIRONMENT,
    }

    # Check database connectivity by querying Supabase/pgvector
    try:
        vector_search_service.client.table("standards").select("id", count="exact").limit(1).execute()
        checks["database"] = "connected"
    except Exception as e:
        logger.error("health_db_check_failed", error=str(e))
        checks["database"] = "disconnected"

    # Determine overall status
    status = "healthy"
    if checks["embedding_model"] != "loaded":
        status = "degraded"
    if checks.get("database") != "connected":
        status = "degraded"

    return HealthResponse(
        status=status,
        version=settings.APP_VERSION,
        timestamp=datetime.utcnow(),
        checks=checks
    )


@router.get("/ready")
async def readiness_check() -> dict:
    """Readiness check for Kubernetes/load balancers."""
    # Check if embedding model is loaded
    if embedding_service._model is None:
        return {"ready": False, "reason": "embedding_model_not_loaded"}

    # Check database connectivity
    try:
        vector_search_service.client.table("standards").select("id", count="exact").limit(1).execute()
    except Exception as e:
        logger.error("readiness_db_check_failed", error=str(e))
        return {"ready": False, "reason": "database_unreachable"}

    return {"ready": True}