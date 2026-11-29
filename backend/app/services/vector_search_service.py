"""Vector search service for Supabase pgvector."""

import time
from typing import List, Optional, Dict, Any
from uuid import UUID

from supabase import create_client, Client

from app.core.config import get_settings
from app.core.exceptions import VectorSearchError, DatabaseError
from app.core.logging import get_logger

settings = get_settings()
logger = get_logger(__name__)


class VectorSearchService:
    """Service for vector similarity search using Supabase pgvector."""

    def __init__(self):
        self._client: Optional[Client] = None

    @property
    def client(self) -> Client:
        """Get Supabase client."""
        if self._client is None:
            self._client = create_client(
                settings.SUPABASE_URL,
                settings.SUPABASE_SERVICE_ROLE_KEY
            )
        return self._client

    async def search_similar(
        self,
        query_embedding: List[float],
        limit: int = 10,
        similarity_threshold: float = 0.60,
        status_filter: str = "active"
    ) -> List[Dict[str, Any]]:
        """
        Search for similar standards using vector similarity.

        Args:
            query_embedding: Query embedding vector
            limit: Maximum number of results
            similarity_threshold: Minimum similarity score
            status_filter: Filter by standard status

        Returns:
            List of matching standards with similarity scores
        """
        start_time = time.perf_counter()

        try:
            # Use RPC function for vector search
            result = self.client.rpc(
                "search_standards",
                {
                    "query_embedding": query_embedding,
                    "match_threshold": similarity_threshold,
                    "match_count": limit,
                    "status_filter": status_filter
                }
            ).execute()

            elapsed_ms = (time.perf_counter() - start_time) * 1000

            logger.info(
                "vector_search_completed",
                results_count=len(result.data) if result.data else 0,
                time_ms=round(elapsed_ms, 2),
                threshold=similarity_threshold
            )

            return result.data or []

        except Exception as e:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            logger.error(
                "vector_search_failed",
                time_ms=round(elapsed_ms, 2),
                error=str(e)
            )
            raise VectorSearchError(
                detail=f"Vector search failed: {str(e)}",
                extra={"error": str(e)}
            )

    async def get_standard_by_id(self, standard_id: UUID) -> Optional[Dict[str, Any]]:
        """Get a standard by ID."""
        try:
            result = self.client.table("standards").select("*").eq("id", str(standard_id)).single().execute()
            return result.data
        except Exception as e:
            logger.error("get_standard_failed", standard_id=str(standard_id), error=str(e))
            raise DatabaseError(detail=f"Failed to get standard: {str(e)}")

    async def get_standards(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        category: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get paginated list of standards.

        Returns:
            Dict with items, total, page, page_size, total_pages
        """
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            # Select only fields needed for list view (exclude large embeddings and clauses)
            select_fields = (
                "id,is_code,title,description,category,technical_keywords,"
                "edition,status,source_url,created_at,updated_at"
            )
            query = self.client.table("standards").select(select_fields, count="exact")

            if status:
                query = query.eq("status", status)
            if category:
                query = query.eq("category", category)

            # Apply pagination
            start = (page - 1) * page_size
            end = start + page_size - 1
            query = query.range(start, end).order("is_code")

            logger.info(f"get_standards query: page={page}, page_size={page_size}, status={status}, category={category}")
            result = query.execute()
            logger.info(f"get_standards result: count={result.count}, items={len(result.data or [])}")

            total = result.count or 0
            total_pages = (total + page_size - 1) // page_size

            return {
                "items": result.data or [],
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages
            }

        except Exception as e:
            logger.error(f"get_standards_failed: {str(e)}", exc_info=True)
            raise DatabaseError(detail=f"Failed to get standards: {str(e)}")

    async def create_standard(self, standard_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new standard record."""
        try:
            result = self.client.table("standards").insert(standard_data).execute()
            return result.data[0] if result.data else None
        except Exception as e:
            logger.error("create_standard_failed", error=str(e))
            raise DatabaseError(detail=f"Failed to create standard: {str(e)}")

    async def update_standard(
        self,
        standard_id: UUID,
        update_data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Update a standard record."""
        try:
            result = self.client.table("standards").update(update_data).eq("id", str(standard_id)).execute()
            return result.data[0] if result.data else None
        except Exception as e:
            logger.error("update_standard_failed", standard_id=str(standard_id), error=str(e))
            raise DatabaseError(detail=f"Failed to update standard: {str(e)}")

    async def delete_standard(self, standard_id: UUID) -> bool:
        """Soft delete a standard (mark as withdrawn)."""
        try:
            result = self.client.table("standards").update({"status": "withdrawn"}).eq("id", str(standard_id)).execute()
            return len(result.data) > 0
        except Exception as e:
            logger.error("delete_standard_failed", standard_id=str(standard_id), error=str(e))
            raise DatabaseError(detail=f"Failed to delete standard: {str(e)}")

    async def save_recommendation_history(
        self,
        user_id: UUID,
        requirement_text: str,
        result_count: int,
        decision: str,
        processing_time_ms: int,
        results: List[Dict[str, Any]]
    ) -> UUID:
        """Save recommendation history and results."""
        try:
            # Insert history record
            history_data = {
                "user_id": str(user_id),
                "requirement_text": requirement_text,
                "result_count": result_count,
                "decision": decision,
                "processing_time_ms": processing_time_ms
            }
            history_result = self.client.table("recommendation_history").insert(history_data).execute()

            if not history_result.data:
                raise DatabaseError("Failed to create history record")

            history_id = UUID(history_result.data[0]["id"])

            # Insert result records
            if results:
                results_data = [
                    {
                        "history_id": str(history_id),
                        "standard_id": str(r["standard_id"]),
                        "similarity_score": r["similarity_score"],
                        "rank": r["rank"],
                        "explanation": r["explanation"]
                    }
                    for r in results
                ]
                self.client.table("recommendation_results").insert(results_data).execute()

            return history_id

        except Exception as e:
            logger.error("save_history_failed", error=str(e))
            raise DatabaseError(detail=f"Failed to save history: {str(e)}")

    async def get_user_history(
        self,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """Get user's recommendation history."""
        try:
            query = self.client.table("recommendation_history").select(
                "*, recommendation_results(*, standards(is_code, title, category))",
                count="exact"
            ).eq("user_id", str(user_id)).order("created_at", desc=True)

            start = (page - 1) * page_size
            end = start + page_size - 1
            query = query.range(start, end)

            result = query.execute()

            total = result.count or 0
            total_pages = (total + page_size - 1) // page_size

            return {
                "items": result.data or [],
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages
            }

        except Exception as e:
            logger.error("get_history_failed", user_id=str(user_id), error=str(e))
            raise DatabaseError(detail=f"Failed to get history: {str(e)}")

    async def get_metrics(self) -> Dict[str, Any]:
        """Get system metrics."""
        try:
            # This would use RPC functions or direct queries
            # Simplified for now
            return {
                "total_requests": 0,
                "successful_requests": 0,
                "failed_requests": 0,
                "avg_response_time_ms": 0,
                "p95_response_time_ms": 0,
            }
        except Exception as e:
            logger.error("get_metrics_failed", error=str(e))
            raise DatabaseError(detail=f"Failed to get metrics: {str(e)}")


# Global instance
vector_search_service = VectorSearchService()