"""Text processing and normalization service."""

import re
from typing import List, Set
from app.core.config import get_settings
from app.core.logging import get_logger

settings = get_settings()
logger = get_logger(__name__)


class TextProcessingService:
    """Service for text normalization and preprocessing."""

    # Common stop words to remove
    STOP_WORDS: Set[str] = {
        'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from',
        'has', 'he', 'in', 'is', 'it', 'its', 'of', 'on', 'that', 'the',
        'to', 'was', 'will', 'with', 'or', 'but', 'not', 'this', 'that',
        'these', 'those', 'we', 'you', 'your', 'our', 'their', 'his', 'her'
    }

    # Technical terms that should be preserved
    TECHNICAL_TERMS: Set[str] = {
        'is', 'opc', 'pc', 'rcc', 'mcc', 'dpc', 'grade', 'class', 'type',
        'mm', 'cm', 'm', 'kg', 'kn', 'mpa', 'kpa', 'pa', 'n', 'mm2',
        'ac', 'dc', 'hv', 'lv', 'mv', 'kw', 'kva', 'hp', 'rpm', 'hz',
        'ip', 'ik', 'iec', 'astm', 'bs', 'din', 'en', 'iso', 'api'
    }

    def __init__(self):
        self.max_length = settings.MAX_REQUIREMENT_LENGTH

    def normalize(self, text: str) -> str:
        """
        Normalize text for embedding generation.

        Args:
            text: Raw input text

        Returns:
            Normalized text
        """
        if not text or not text.strip():
            return ""

        # Convert to lowercase
        text = text.lower()

        # Replace special characters with spaces
        text = re.sub(r'[^\w\s\-\.\/\(\)]', ' ', text)

        # Normalize whitespace
        text = re.sub(r'\s+', ' ', text)

        # Handle common abbreviations
        text = self._expand_abbreviations(text)

        # Remove extra spaces
        text = text.strip()

        # Truncate if too long
        if len(text) > self.max_length:
            text = text[:self.max_length]

        return text

    def _expand_abbreviations(self, text: str) -> str:
        """Expand common technical abbreviations."""
        abbreviations = {
            r'\bopc\b': 'ordinary portland cement',
            r'\bppc\b': 'portland pozzolana cement',
            r'\brcc\b': 'reinforced cement concrete',
            r'\bpcc\b': 'plain cement concrete',
            r'\bmcc\b': 'motor control center',
            r'\bdpc\b': 'damp proof course',
            r'\bms\b': 'mild steel',
            r'\bhr\b': 'high rise',
            r'\bul\b': 'underwriters laboratories',
            r'\bis\b': 'indian standard',
            r'\bbis\b': 'bureau of indian standards',
            r'\bastm\b': 'american society for testing materials',
            r'\biso\b': 'international organization for standardization',
        }

        for pattern, replacement in abbreviations.items():
            text = re.sub(pattern, replacement, text)

        return text

    def extract_keywords(self, text: str, max_keywords: int = 20) -> List[str]:
        """
        Extract technical keywords from text.

        Args:
            text: Input text
            max_keywords: Maximum number of keywords to return

        Returns:
            List of extracted keywords
        """
        normalized = self.normalize(text)
        words = normalized.split()

        # Filter out stop words, keep technical terms
        keywords = [
            word for word in words
            if word not in self.STOP_WORDS
            and len(word) > 2
            and (word in self.TECHNICAL_TERMS or not word.isalpha() or len(word) > 4)
        ]

        # Count frequencies
        freq = {}
        for kw in keywords:
            freq[kw] = freq.get(kw, 0) + 1

        # Sort by frequency
        sorted_keywords = sorted(freq.keys(), key=lambda x: freq[x], reverse=True)

        return sorted_keywords[:max_keywords]

    def clean_for_display(self, text: str, max_length: int = 200) -> str:
        """
        Clean text for display purposes.

        Args:
            text: Input text
            max_length: Maximum length for display

        Returns:
            Cleaned text suitable for display
        """
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)

        # Remove control characters
        text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)

        # Trim
        text = text.strip()

        # Truncate with ellipsis
        if len(text) > max_length:
            text = text[:max_length - 3] + "..."

        return text

    def split_into_chunks(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """
        Split text into overlapping chunks for processing.

        Args:
            text: Input text
            chunk_size: Target chunk size in characters
            overlap: Overlap between chunks

        Returns:
            List of text chunks
        """
        if len(text) <= chunk_size:
            return [text]

        chunks = []
        start = 0

        while start < len(text):
            end = min(start + chunk_size, len(text))

            # Try to break at sentence boundary
            if end < len(text):
                # Look for sentence end within last 100 chars
                search_start = max(start + chunk_size - 100, start)
                sentence_end = text.rfind('.', search_start, end)
                if sentence_end != -1:
                    end = sentence_end + 1

            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)

            start = end - overlap
            if start >= len(text):
                break

        return chunks