"""Standards repository for database operations."""

from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime

from app.services.vector_search_service import vector_search_service
from app.schemas.standard import StandardCreate, StandardUpdate, StandardSearchParams
from app.core.exceptions import NotFoundError, DatabaseError
from app.core.logging import get_logger

logger = get_logger(__name__)


class StandardsRepository:
    """Repository for standards catalogue operations."""

    async def create(self, standard: StandardCreate) -> Dict[str, Any]:
        """Create a new standard."""
        data = standard.model_dump()
        data["created_at"] = datetime.utcnow().isoformat()
        data["updated_at"] = datetime.utcnow().isoformat()
        return await vector_search_service.create_standard(data)

    async def get_by_id(self, standard_id: UUID) -> Dict[str, Any]:
        """Get standard by ID."""
        result = await vector_search_service.get_standard_by_id(standard_id)
        if not result:
            raise NotFoundError(detail=f"Standard not found: {standard_id}", extra={"standard_id": str(standard_id)})
        return result

    async def get_all(self, params: StandardSearchParams) -> Dict[str, Any]:
        """Get paginated list of standards."""
        return await vector_search_service.get_standards(
            page=params.page,
            page_size=params.page_size,
            status=params.status,
            category=params.category
        )

    async def update(self, standard_id: UUID, update: StandardUpdate) -> Dict[str, Any]:
        """Update a standard."""
        data = update.model_dump(exclude_unset=True)
        if not data:
            return await self.get_by_id(standard_id)

        data["updated_at"] = datetime.utcnow().isoformat()
        result = await vector_search_service.update_standard(standard_id, data)
        if not result:
            raise NotFoundError(detail=f"Standard not found: {standard_id}", extra={"standard_id": str(standard_id)})
        return result

    async def delete(self, standard_id: UUID) -> bool:
        """Soft delete a standard (mark as withdrawn)."""
        return await vector_search_service.delete_standard(standard_id)

    async def search_by_text(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Search standards by text (uses vector search via service)."""
        # This would require embedding generation - typically done via recommendation service
        # For direct text search, we'd need to embed first
        raise NotImplementedError("Use recommendation service for text-based search")

    async def get_categories(self) -> List[str]:
        """Get all unique categories."""
        # This would require a custom query
        # For now, return empty list
        return []


standards_repository = StandardsRepository()