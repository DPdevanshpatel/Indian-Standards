"""User repository for user management operations."""

from typing import Optional, Dict, Any
from uuid import UUID

from app.services.vector_search_service import vector_search_service
from app.core.exceptions import NotFoundError, DatabaseError
from app.core.logging import get_logger

logger = get_logger(__name__)


class UserRepository:
    """Repository for user operations."""

    async def get_by_id(self, user_id: UUID) -> Optional[Dict[str, Any]]:
        """Get user by ID from Supabase Auth."""
        # Supabase Auth manages users, not our database
        # This would use Supabase Admin API
        try:
            client = vector_search_service.client
            result = client.auth.admin.get_user_by_id(str(user_id))
            return result.user if result else None
        except Exception as e:
            logger.error("get_user_failed", user_id=str(user_id), error=str(e))
            return None

    async def get_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Get user by email from Supabase Auth."""
        try:
            client = vector_search_service.client
            # List users and filter (not efficient for large user bases)
            # In production, use Supabase Admin API with email filter
            result = client.auth.admin.list_users()
            for user in result:
                if user.email == email:
                    return user
            return None
        except Exception as e:
            logger.error("get_user_by_email_failed", email=email, error=str(e))
            return None

    async def create_profile(self, user_id: UUID, full_name: str, role: str = "user") -> Dict[str, Any]:
        """Create user profile in database."""
        try:
            client = vector_search_service.client
            data = {
                "id": str(user_id),
                "full_name": full_name,
                "role": role,
                "created_at": "now()",
                "updated_at": "now()"
            }
            result = client.table("profiles").insert(data).execute()
            return result.data[0] if result.data else None
        except Exception as e:
            logger.error("create_profile_failed", user_id=str(user_id), error=str(e))
            raise DatabaseError(detail=f"Failed to create profile: {str(e)}")

    async def update_profile(self, user_id: UUID, update_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Update user profile."""
        try:
            client = vector_search_service.client
            update_data["updated_at"] = "now()"
            result = client.table("profiles").update(update_data).eq("id", str(user_id)).execute()
            return result.data[0] if result.data else None
        except Exception as e:
            logger.error("update_profile_failed", user_id=str(user_id), error=str(e))
            raise DatabaseError(detail=f"Failed to update profile: {str(e)}")

    async def get_profile(self, user_id: UUID) -> Optional[Dict[str, Any]]:
        """Get user profile from database."""
        try:
            client = vector_search_service.client
            result = client.table("profiles").select("*").eq("id", str(user_id)).single().execute()
            return result.data
        except Exception as e:
            logger.error("get_profile_failed", user_id=str(user_id), error=str(e))
            return None

    async def is_admin(self, user_id: UUID) -> bool:
        """Check if user is admin."""
        profile = await self.get_profile(user_id)
        return profile and profile.get("role") == "admin"


user_repository = UserRepository()