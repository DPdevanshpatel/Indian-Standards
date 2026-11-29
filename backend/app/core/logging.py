"""Structured logging configuration."""

import sys
import logging
from typing import Any, Dict
import structlog
from app.core.config import get_settings

settings = get_settings()


def configure_logging() -> None:
    """Configure structured logging for the application."""
    # Standard library logging configuration
    log_handlers = [
        logging.StreamHandler(sys.stdout),
    ]
    
    # Add file handler for error logs
    file_handler = logging.FileHandler("logs/error.log")
    file_handler.setLevel(logging.ERROR)
    file_handler.setFormatter(logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s"))
    log_handlers.append(file_handler)
    
    # Add file handler for all logs
    file_handler_all = logging.FileHandler("logs/app.log")
    file_handler_all.setLevel(logging.INFO)
    file_handler_all.setFormatter(logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s"))
    log_handlers.append(file_handler_all)

    logging.basicConfig(
        format="%(message)s",
        handlers=log_handlers,
        level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    )

    # Structlog configuration
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer() if settings.LOG_FORMAT == "json"
            else structlog.dev.ConsoleRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.BoundLogger:
    """Get a structured logger instance."""
    return structlog.get_logger(name)


class RequestLogger:
    """Logger for HTTP requests with context."""

    def __init__(self, logger: structlog.BoundLogger):
        self.logger = logger

    def log_request(
        self,
        method: str,
        path: str,
        status_code: int,
        duration_ms: float,
        user_id: str = None,
        request_id: str = None,
        **kwargs
    ) -> None:
        """Log an HTTP request."""
        self.logger.info(
            "http_request",
            method=method,
            path=path,
            status_code=status_code,
            duration_ms=duration_ms,
            user_id=user_id,
            request_id=request_id,
            **kwargs
        )

    def log_error(
        self,
        method: str,
        path: str,
        error: Exception,
        user_id: str = None,
        request_id: str = None,
        **kwargs
    ) -> None:
        """Log an HTTP error."""
        self.logger.error(
            "http_error",
            method=method,
            path=path,
            error_type=type(error).__name__,
            error_message=str(error),
            user_id=user_id,
            request_id=request_id,
            **kwargs
        )


class RecommendationLogger:
    """Logger for recommendation operations."""

    def __init__(self, logger: structlog.BoundLogger):
        self.logger = logger

    def log_recommendation(
        self,
        request_id: str,
        user_id: str,
        requirement_length: int,
        results_count: int,
        decision: str,
        processing_time_ms: float,
        embedding_time_ms: float = None,
        vector_search_time_ms: float = None,
        similarity_scores: list = None,
        **kwargs
    ) -> None:
        """Log a recommendation request."""
        self.logger.info(
            "recommendation",
            request_id=request_id,
            user_id=user_id,
            requirement_length=requirement_length,
            results_count=results_count,
            decision=decision,
            processing_time_ms=processing_time_ms,
            embedding_time_ms=embedding_time_ms,
            vector_search_time_ms=vector_search_time_ms,
            similarity_scores=similarity_scores,
            **kwargs
        )

    def log_no_match(
        self,
        request_id: str,
        user_id: str,
        requirement_preview: str,
        **kwargs
    ) -> None:
        """Log a no-match result."""
        self.logger.info(
            "recommendation_no_match",
            request_id=request_id,
            user_id=user_id,
            requirement_preview=requirement_preview[:100],
            **kwargs
        )

    def log_ambiguous_match(
        self,
        request_id: str,
        user_id: str,
        top_scores: list,
        **kwargs
    ) -> None:
        """Log an ambiguous match result."""
        self.logger.warning(
            "recommendation_ambiguous",
            request_id=request_id,
            user_id=user_id,
            top_scores=top_scores,
            **kwargs
        )