"""User schemas."""

from typing import Optional, Literal
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from datetime import datetime
from uuid import UUID


class UserBase(BaseModel):
    """Base user schema."""

    model_config = ConfigDict(str_strip_whitespace=True)

    email: EmailStr = Field(..., description="User email")
    full_name: Optional[str] = Field(None, max_length=200, description="User full name")


class UserCreate(UserBase):
    """Schema for creating a user."""

    password: str = Field(..., min_length=8, max_length=100, description="User password")
    role: Literal["user", "admin"] = Field(default="user", description="User role")


class UserUpdate(BaseModel):
    """Schema for updating a user."""

    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: Optional[str] = Field(None, max_length=200)
    role: Optional[Literal["user", "admin"]] = None
    is_active: Optional[bool] = None


class UserResponse(UserBase):
    """Schema for user response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: Literal["user", "admin"]
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TokenResponse(BaseModel):
    """Token response schema."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenRefreshRequest(BaseModel):
    """Token refresh request."""

    refresh_token: str


class LoginRequest(BaseModel):
    """Login request schema."""

    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    """Registration request schema."""

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=100)
    full_name: Optional[str] = Field(None, max_length=200)