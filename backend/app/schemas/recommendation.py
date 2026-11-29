"""Recommendation schemas."""

from typing import List, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from uuid import UUID


class RequirementInput(BaseModel):
    """Input schema for requirement text."""

    model_config = ConfigDict(str_strip_whitespace=True)

    requirement: str = Field(
        ...,
        min_length=1,
        max_length=5000,
        description="Technical requirement or procurement specification text"
    )


class DocumentUploadInput(BaseModel):
    """Input schema for document upload (metadata only, file handled separately)."""

    filename: str = Field(..., description="Original filename")
    content_type: str = Field(..., description="MIME type of the file")
    file_size: int = Field(..., description="File size in bytes")


class ExtractedRequirement(BaseModel):
    """Extracted technical requirement from document."""

    text: str = Field(..., description="Extracted requirement text")
    keywords: List[str] = Field(default_factory=list, description="Identified technical keywords")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Extraction confidence")


class StandardRecommendation(BaseModel):
    """A single standard recommendation."""

    model_config = ConfigDict(from_attributes=True)

    is_code: str = Field(..., description="Indian Standard code (e.g., IS 8112)")
    title: str = Field(..., description="Standard title")
    description: Optional[str] = Field(None, description="Standard description")
    category: Optional[str] = Field(None, description="Material or industry category")
    edition: Optional[str] = Field(None, description="Edition or revision information")
    status: str = Field(..., description="Standard status (active, withdrawn, superseded, under_review)")
    source_url: Optional[str] = Field(None, description="Official source reference")
    similarity_score: float = Field(..., ge=0.0, le=1.0, description="Semantic similarity score")
    rank: int = Field(..., ge=1, le=3, description="Recommendation rank (1-3)")
    explanation: str = Field(..., description="Explanation for recommendation")
    technical_keywords: List[str] = Field(default_factory=list, description="Technical keywords from standard")


class RecommendationResponse(BaseModel):
    """Response schema for recommendation requests."""

    model_config = ConfigDict(from_attributes=True)

    request_id: str = Field(..., description="Unique request identifier")
    decision: Literal["matches_found", "no_confident_match", "ambiguous_match", "review_required"] = Field(
        ...,
        description="Recommendation decision"
    )
    results: List[StandardRecommendation] = Field(
        default_factory=list,
        description="List of recommended standards (up to 3)"
    )
    extracted_requirements: List[ExtractedRequirement] = Field(
        default_factory=list,
        description="Extracted technical requirements from input"
    )
    processing_time_ms: int = Field(..., description="Total processing time in milliseconds")
    embedding_time_ms: Optional[int] = Field(None, description="Embedding generation time")
    vector_search_time_ms: Optional[int] = Field(None, description="Vector search time")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Response timestamp")


class RecommendationHistoryItem(BaseModel):
    """History item for user's recommendation history."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    requirement_text: str
    result_count: int
    decision: str
    processing_time_ms: int
    created_at: datetime
    results: List[StandardRecommendation] = Field(default_factory=list)


class HealthResponse(BaseModel):
    """Health check response."""

    status: Literal["healthy", "degraded", "unhealthy"]
    version: str
    timestamp: datetime
    checks: dict = Field(default_factory=dict)