
"""History repository for recommendation history operations."""

from typing import List, Dict, Any
from uuid import UUID

from app.services.vector_search_service import vector_search_service
from app.core.exceptions import DatabaseError
from app.core.logging import get_logger

logger = get_logger(__name__)


class HistoryRepository:
    """Repository for recommendation history operations."""

    async def get_user_history(self, user_id: UUID, page: int = 1, page_size: int = 20) -> Dict[str, Any]:
        """Get user's recommendation history."""
        return await vector_search_service.get_user_history(user_id, page, page_size)

    async def get_history_by_id(self, history_id: UUID, user_id: UUID) -> Dict[str, Any]:
        """Get a specific history record."""
        # This would require a custom query to Supabase
        # For now, use the general history method and filter
        result = await vector_search_service.get_user_history(user_id, page=1, page_size=100)
        for item in result.get("items", []):
            if item.get("id") == str(history_id):
                return item
        raise DatabaseError(detail="History record not found")

    async def get_recent_searches(self, user_id: UUID, limit: int = 10) -> List[Dict[str, Any]]:
        """Get user's recent searches."""
        result = await vector_search_service.get_user_history(user_id, page=1, page_size=limit)
        return result.get("items", [])


history_repository = HistoryRepository()