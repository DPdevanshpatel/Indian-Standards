"""API module initialization."""

from app.api.routes import (
    auth_router,
    health_router,
    recommendations_router,
    standards_router,
    history_router,
    admin_router,
)

__all__ = [
    "auth_router",
    "health_router",
    "recommendations_router",
    "standards_router",
    "history_router",
    "admin_router",
]