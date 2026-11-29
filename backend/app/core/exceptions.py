"""Custom exceptions for the application."""

from typing import Any, Dict, Optional
from fastapi import HTTPException, status


class AppException(HTTPException):
    """Base application exception."""

    def __init__(
        self,
        status_code: int,
        detail: str,
        error_code: str,
        headers: Optional[Dict[str, str]] = None,
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.error_code = error_code
        self.extra = extra or {}


class ValidationError(AppException):
    """Validation error."""

    def __init__(
        self,
        detail: str = "Validation failed",
        error_code: str = "VALIDATION_ERROR",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail,
            error_code=error_code,
            extra=extra
        )


class AuthenticationError(AppException):
    """Authentication error."""

    def __init__(
        self,
        detail: str = "Authentication failed",
        error_code: str = "AUTHENTICATION_ERROR",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            error_code=error_code,
            headers={"WWW-Authenticate": "Bearer"},
            extra=extra
        )


class AuthorizationError(AppException):
    """Authorization error."""

    def __init__(
        self,
        detail: str = "Insufficient permissions",
        error_code: str = "AUTHORIZATION_ERROR",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
            error_code=error_code,
            extra=extra
        )


class NotFoundError(AppException):
    """Resource not found error."""

    def __init__(
        self,
        detail: str = "Resource not found",
        error_code: str = "NOT_FOUND",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail,
            error_code=error_code,
            extra=extra
        )


class ConflictError(AppException):
    """Resource conflict error."""

    def __init__(
        self,
        detail: str = "Resource conflict",
        error_code: str = "CONFLICT",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
            error_code=error_code,
            extra=extra
        )


class RateLimitError(AppException):
    """Rate limit exceeded error."""

    def __init__(
        self,
        detail: str = "Rate limit exceeded",
        error_code: str = "RATE_LIMIT_EXCEEDED",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            error_code=error_code,
            extra=extra
        )


class FileUploadError(AppException):
    """File upload error."""

    def __init__(
        self,
        detail: str = "File upload failed",
        error_code: str = "FILE_UPLOAD_ERROR",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail,
            error_code=error_code,
            extra=extra
        )


class FileSizeError(FileUploadError):
    """File size exceeds limit."""

    def __init__(
        self,
        detail: str = "File size exceeds maximum allowed size",
        error_code: str = "FILE_SIZE_EXCEEDED",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(detail=detail, error_code=error_code, extra=extra)


class UnsupportedFileTypeError(FileUploadError):
    """Unsupported file type."""

    def __init__(
        self,
        detail: str = "Unsupported file type",
        error_code: str = "UNSUPPORTED_FILE_TYPE",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(detail=detail, error_code=error_code, extra=extra)


class DocumentExtractionError(AppException):
    """Document text extraction error."""

    def __init__(
        self,
        detail: str = "Failed to extract text from document",
        error_code: str = "DOCUMENT_EXTRACTION_ERROR",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=detail,
            error_code=error_code,
            extra=extra
        )


class EmbeddingError(AppException):
    """Embedding generation error."""

    def __init__(
        self,
        detail: str = "Failed to generate embedding",
        error_code: str = "EMBEDDING_ERROR",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=detail,
            error_code=error_code,
            extra=extra
        )


class VectorSearchError(AppException):
    """Vector search error."""

    def __init__(
        self,
        detail: str = "Vector search failed",
        error_code: str = "VECTOR_SEARCH_ERROR",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=detail,
            error_code=error_code,
            extra=extra
        )


class DatabaseError(AppException):
    """Database operation error."""

    def __init__(
        self,
        detail: str = "Database operation failed",
        error_code: str = "DATABASE_ERROR",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=detail,
            error_code=error_code,
            extra=extra
        )


class ExternalServiceError(AppException):
    """External service error."""

    def __init__(
        self,
        detail: str = "External service unavailable",
        error_code: str = "EXTERNAL_SERVICE_ERROR",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=detail,
            error_code=error_code,
            extra=extra
        )


class NoConfidentMatchError(AppException):
    """No confident match found for requirement."""

    def __init__(
        self,
        detail: str = "No confident match found for the given requirement",
        error_code: str = "NO_CONFIDENT_MATCH",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_200_OK,
            detail=detail,
            error_code=error_code,
            extra=extra
        )


class AmbiguousMatchError(AppException):
    """Ambiguous match - top results too close."""

    def __init__(
        self,
        detail: str = "Top recommendations are too similar to distinguish reliably",
        error_code: str = "AMBIGUOUS_MATCH",
        extra: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status.HTTP_200_OK,
            detail=detail,
            error_code=error_code,
            extra=extra
        )