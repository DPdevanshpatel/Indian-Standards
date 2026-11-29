"""Authentication endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.core.security import (
    create_access_token,
    create_refresh_token,
    verify_token,
    get_current_user,
)
from app.core.exceptions import AuthenticationError
from app.core.logging import get_logger
from app.schemas.user import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.vector_search_service import vector_search_service
from app.core.config import get_settings

logger = get_logger(__name__)
router = APIRouter(prefix="/auth")

settings = get_settings()


class RefreshTokenRequest(BaseModel):
    """Refresh token request body."""

    refresh_token: str


def _get_auth_client():
    """Get a Supabase client configured with the anon key for user auth operations."""
    from supabase import create_client

    return create_client(settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY)


def _issue_tokens(user_id: str, email: str, role: str = "user") -> TokenResponse:
    """Issue backend access and refresh tokens for an authenticated user."""
    access_token = create_access_token(
        data={"sub": user_id, "email": email, "role": role}
    )
    refresh_token = create_refresh_token(
        data={"sub": user_id, "email": email}
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/login", response_model=TokenResponse)
async def login(login_data: LoginRequest) -> TokenResponse:
    """Authenticate user with email and password, return access/refresh tokens."""
    try:
        auth_client = _get_auth_client()
        result = auth_client.auth.sign_in_with_password(
            {
                "email": login_data.email,
                "password": login_data.password,
            }
        )

        # Check if user exists in result (Supabase returns user on success, raises exception on failure)
        if not result.user:
            logger.warning("login_invalid_credentials", email=login_data.email)
            raise AuthenticationError(detail="Invalid email or password")

        user = result.user
        user_role = (user.user_metadata or {}).get("role", "user")
        logger.info("login_success", user_id=user.id, email=user.email)
        return _issue_tokens(user.id, user.email, user_role)

    except AuthenticationError:
        raise
    except Exception as e:
        logger.warning("login_failed", email=login_data.email, error=str(e))
        raise AuthenticationError(detail="Invalid email or password")


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(register_data: RegisterRequest) -> TokenResponse:
    """Register a new user account and return access/refresh tokens."""
    try:
        auth_client = _get_auth_client()
        result = auth_client.auth.sign_up(
            {
                "email": register_data.email,
                "password": register_data.password,
                "options": {
                    "data": {
                        "full_name": register_data.full_name or "",
                        "role": "user",
                    }
                },
            }
        )

        if result.error or not result.user:
            logger.warning(
                "registration_failed",
                email=register_data.email,
                error=getattr(result, "error", None),
            )
            raise AuthenticationError(detail="Registration failed")

        user = result.user
        logger.info("registration_success", user_id=user.id, email=user.email)

        # Issue backend tokens immediately so the frontend can authenticate
        return _issue_tokens(user.id, user.email, "user")

    except AuthenticationError:
        raise
    except Exception as e:
        logger.warning(
            "registration_failed",
            email=register_data.email,
            error=str(e),
        )
        raise AuthenticationError(detail="Registration failed")


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(refresh_data: RefreshTokenRequest) -> TokenResponse:
    """Issue a new access token using a valid refresh token."""
    try:
        payload = verify_token(refresh_data.refresh_token)
        if not payload:
            raise AuthenticationError(detail="Invalid or expired refresh token")

        if payload.get("type") != "refresh":
            raise AuthenticationError(detail="Invalid token type")

        user_id = payload.get("sub")
        email = payload.get("email", "")
        if not user_id:
            raise AuthenticationError(detail="Invalid token payload")

        logger.info("token_refresh_success", user_id=user_id)
        return _issue_tokens(user_id, email)

    except AuthenticationError:
        raise
    except Exception as e:
        logger.warning("token_refresh_failed", error=str(e))
        raise AuthenticationError(detail="Invalid or expired refresh token")


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(
    current_user: dict = Depends(get_current_user),
) -> UserResponse:
    """Return the profile of the currently authenticated user."""
    from datetime import datetime, timezone
    from uuid import UUID
    
    return UserResponse(
        id=UUID(current_user["user_id"]),
        email=current_user.get("email", ""),
        full_name=current_user.get("full_name"),
        role=current_user.get("role", "user"),
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
