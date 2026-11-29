"""Schemas module initialization."""

from app.schemas.recommendation import (
    RequirementInput,
    DocumentUploadInput,
    ExtractedRequirement,
    StandardRecommendation,
    RecommendationResponse,
    RecommendationHistoryItem,
    HealthResponse,
)
from app.schemas.standard import (
    StandardBase,
    StandardCreate,
    StandardUpdate,
    StandardResponse,
    StandardListResponse,
    StandardSearchParams,
)
from app.schemas.user import (
    UserBase,
    UserCreate,
    UserUpdate,
    UserResponse,
    TokenResponse,
    TokenRefreshRequest,
    LoginRequest,
    RegisterRequest,
)
from app.schemas.metrics import (
    RecommendationMetrics,
    PerformanceMetrics,
    UsageMetrics,
    SystemMetrics,
    MetricsTimeSeries,
    LatencyBreakdown,
)

__all__ = [
    # Recommendation
    "RequirementInput",
    "DocumentUploadInput",
    "ExtractedRequirement",
    "StandardRecommendation",
    "RecommendationResponse",
    "RecommendationHistoryItem",
    "HealthResponse",
    # Standard
    "StandardBase",
    "StandardCreate",
    "StandardUpdate",
    "StandardResponse",
    "StandardListResponse",
    "StandardSearchParams",
    # User
    "UserBase",
    "UserCreate",
    "UserUpdate",
    "UserResponse",
    "TokenResponse",
    "TokenRefreshRequest",
    "LoginRequest",
    "RegisterRequest",
    # Metrics
    "RecommendationMetrics",
    "PerformanceMetrics",
    "UsageMetrics",
    "SystemMetrics",
    "MetricsTimeSeries",
    "LatencyBreakdown",
]