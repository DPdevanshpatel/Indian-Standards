"""Text cleaning utilities."""

import re
import html
from typing import List


def clean_html(text: str) -> str:
    """Remove HTML tags and decode entities."""
    # Remove HTML tags
    text = re.sub(r'<[^>]+>', '', text)
    # Decode HTML entities
    text = html.unescape(text)
    return text


def remove_control_chars(text: str) -> str:
    """Remove control characters except newlines and tabs."""
    return re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)


def normalize_whitespace(text: str) -> str:
    """Normalize whitespace to single spaces."""
    return re.sub(r'\s+', ' ', text)


def truncate_text(text: str, max_length: int, suffix: str = "...") -> str:
    """Truncate text to maximum length."""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def extract_sentences(text: str, max_sentences: int = 5) -> List[str]:
    """Extract first N sentences from text."""
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if s.strip()]
    return sentences[:max_sentences]


def sanitize_for_logging(text: str, max_length: int = 200) -> str:
    """Sanitize text for safe logging."""
    text = remove_control_chars(text)
    text = normalize_whitespace(text)
    return truncate_text(text, max_length)


def remove_pii(text: str) -> str:
    """Remove potential PII from text (basic patterns)."""
    # Email addresses
    text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL]', text)
    # Phone numbers (basic pattern)
    text = re.sub(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b', '[PHONE]', text)
    # Credit card numbers (basic pattern)
    text = re.sub(r'\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b', '[CARD]', text)
    return text


def normalize_is_code(text: str) -> str:
    """Normalize IS code format (e.g., 'IS 8112' -> 'IS 8112')."""
    # Match IS followed by numbers
    match = re.search(r'IS\s*(\d+(?:\s*\d+)?)', text, re.IGNORECASE)
    if match:
        return f"IS {match.group(1).replace(' ', '')}"
    return text