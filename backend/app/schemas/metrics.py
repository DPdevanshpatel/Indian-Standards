"""Metrics schemas."""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from uuid import UUID


class RecommendationMetrics(BaseModel):
    """Recommendation quality metrics."""

    model_config = ConfigDict(from_attributes=True)

    top_1_accuracy: float = Field(..., ge=0.0, le=1.0)
    precision_at_3: float = Field(..., ge=0.0, le=1.0)
    recall_at_3: float = Field(..., ge=0.0, le=1.0)
    mrr: float = Field(..., ge=0.0, le=1.0)
    no_match_false_recommendation_rate: float = Field(..., ge=0.0, le=1.0)
    withdrawn_standard_leakage: int = Field(..., ge=0)


class PerformanceMetrics(BaseModel):
    """Application performance metrics."""

    model_config = ConfigDict(from_attributes=True)

    total_requests: int
    successful_requests: int
    failed_requests: int
    error_rate: float = Field(..., ge=0.0, le=1.0)
    avg_response_time_ms: float
    p95_response_time_ms: float
    avg_embedding_time_ms: float
    avg_vector_search_time_ms: float
    cold_start_count: int
    avg_cold_start_time_ms: Optional[float] = None


class UsageMetrics(BaseModel):
    """Usage metrics."""

    model_config = ConfigDict(from_attributes=True)

    total_users: int
    active_users_24h: int
    active_users_7d: int
    total_recommendations: int
    recommendations_today: int
    recommendations_this_week: int
    no_match_count: int
    ambiguous_match_count: int
    document_uploads: int


class SystemMetrics(BaseModel):
    """Combined system metrics."""

    recommendation_metrics: Optional[RecommendationMetrics] = None
    performance_metrics: Optional[PerformanceMetrics] = None
    usage_metrics: Optional[UsageMetrics] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class MetricsTimeSeries(BaseModel):
    """Time series metric data point."""

    timestamp: datetime
    value: float
    labels: Dict[str, str] = Field(default_factory=dict)


class LatencyBreakdown(BaseModel):
    """Latency breakdown for a request."""

    request_id: str
    model: str
    embedding_time_ms: float
    vector_search_time_ms: float
    total_time_ms: float
    results_count: int
    decision: str
    http_status: int