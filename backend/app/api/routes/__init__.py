"""API routes initialization."""

from app.api.routes.auth import router as auth_router
from app.api.routes.health import router as health_router
from app.api.routes.recommendations import router as recommendations_router
from app.api.routes.standards import router as standards_router
from app.api.routes.history import router as history_router
from app.api.routes.admin import router as admin_router

__all__ = [
    "auth_router",
    "health_router",
    "recommendations_router",
    "standards_router",
    "history_router",
    "admin_router",
]