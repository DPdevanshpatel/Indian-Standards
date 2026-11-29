"""Standard schemas for catalogue management."""

from typing import List, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from uuid import UUID


class StandardBase(BaseModel):
    """Base schema for standard."""

    model_config = ConfigDict(str_strip_whitespace=True)

    is_code: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Indian Standard code (e.g., IS 8112, IS 1893 (Part 1):2016)",
        pattern=r"^IS\s*\d+(\s*\([^)]+\))?(?:\s*:\s*\d+)?$"
    )
    title: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Standard title"
    )
    description: Optional[str] = Field(
        None,
        max_length=5000,
        description="Standard description"
    )
    category: Optional[str] = Field(
        None,
        max_length=100,
        description="Material or industry category"
    )
    technical_keywords: List[str] = Field(
        default_factory=list,
        description="Relevant technical keywords"
    )
    edition: Optional[str] = Field(
        None,
        max_length=50,
        description="Edition or revision information"
    )
    status: Literal["active", "withdrawn", "superseded", "under_review"] = Field(
        default="active",
        description="Standard status"
    )
    source_url: Optional[str] = Field(
        None,
        max_length=500,
        description="Official source reference URL"
    )


class StandardCreate(StandardBase):
    """Schema for creating a standard."""

    pass


class StandardUpdate(BaseModel):
    """Schema for updating a standard."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = Field(None, max_length=5000)
    category: Optional[str] = Field(None, max_length=100)
    technical_keywords: Optional[List[str]] = None
    edition: Optional[str] = Field(None, max_length=50)
    status: Optional[Literal["active", "withdrawn", "superseded", "under_review"]] = None
    source_url: Optional[str] = Field(None, max_length=500)


class StandardResponse(StandardBase):
    """Schema for standard response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime
    embedding: Optional[List[float]] = Field(None, exclude=True, description="Vector embedding (excluded from response)")


class StandardListResponse(BaseModel):
    """Schema for paginated standard list."""

    items: List[StandardResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class StandardSearchParams(BaseModel):
    """Parameters for searching standards."""

    query: Optional[str] = Field(None, description="Search query")
    category: Optional[str] = None
    status: Optional[Literal["active", "withdrawn", "superseded", "under_review"]] = "active"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)