"""File validation utilities."""

from typing import List
from app.core.exceptions import FileSizeError, UnsupportedFileTypeError
from app.core.logging import get_logger

logger = get_logger(__name__)


def validate_file_size(file_size: int, max_size: int) -> None:
    """
    Validate file size against maximum allowed.

    Args:
        file_size: Size of file in bytes
        max_size: Maximum allowed size in bytes

    Raises:
        FileSizeError: If file exceeds maximum size
    """
    if file_size > max_size:
        logger.warning("file_size_exceeded", file_size=file_size, max_size=max_size)
        raise FileSizeError(
            detail=f"File size ({file_size} bytes) exceeds maximum allowed ({max_size} bytes)",
            extra={"file_size": file_size, "max_size": max_size}
        )


def validate_file_type(content_type: str, allowed_types: List[str]) -> None:
    """
    Validate file MIME type against allowed types.

    Args:
        content_type: MIME type of the file
        allowed_types: List of allowed MIME types

    Raises:
        UnsupportedFileTypeError: If file type is not allowed
    """
    if content_type not in allowed_types:
        logger.warning("unsupported_file_type", content_type=content_type, allowed_types=allowed_types)
        raise UnsupportedFileTypeError(
            detail=f"Unsupported file type: {content_type}. Allowed types: {', '.join(allowed_types)}",
            extra={"content_type": content_type, "allowed_types": allowed_types}
        )


def validate_filename(filename: str) -> bool:
    """
    Validate filename for safety.

    Args:
        filename: Original filename

    Returns:
        True if filename is safe
    """
    if not filename or filename.strip() == "":
        return False

    # Check for path traversal attempts
    if ".." in filename or "/" in filename or "\\" in filename:
        return False

    # Check length
    if len(filename) > 255:
        return False

    return True


def get_file_extension(filename: str) -> str:
    """Get file extension from filename."""
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


ALLOWED_EXTENSIONS = {"pdf", "docx"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
}


def is_allowed_file(filename: str, content_type: str) -> bool:
    """Check if file is allowed based on extension and MIME type."""
    ext = get_file_extension(filename)
    return ext in ALLOWED_EXTENSIONS and content_type in ALLOWED_MIME_TYPES