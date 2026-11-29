"""Document text extraction service."""

import io
import re
from typing import List, Optional
from pathlib import Path

import fitz  # PyMuPDF
from docx import Document
from docx.opc.exceptions import PackageNotFoundError

from app.core.config import get_settings
from app.core.exceptions import (
    DocumentExtractionError,
    UnsupportedFileTypeError,
    FileSizeError,
)
from app.core.logging import get_logger
from app.utils.file_validation import validate_file_type, validate_file_size

settings = get_settings()
logger = get_logger(__name__)


class DocumentService:
    """Service for extracting text from PDF and DOCX documents."""

    def __init__(self):
        self.max_file_size = settings.max_file_size_bytes
        self.allowed_types = settings.ALLOWED_FILE_TYPES

    async def extract_text(self, file_content: bytes, filename: str, content_type: str) -> str:
        """
        Extract text from uploaded document.

        Args:
            file_content: Raw file bytes
            filename: Original filename
            content_type: MIME type

        Returns:
            Extracted text content

        Raises:
            UnsupportedFileTypeError: If file type is not supported
            FileSizeError: If file exceeds size limit
            DocumentExtractionError: If extraction fails
        """
        # Validate file
        validate_file_size(len(file_content), self.max_file_size)
        validate_file_type(content_type, self.allowed_types)

        logger.info(
            "document_extraction_started",
            filename=filename,
            content_type=content_type,
            file_size=len(file_content)
        )

        try:
            if content_type == "application/pdf":
                text = self._extract_from_pdf(file_content)
            elif content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
                text = self._extract_from_docx(file_content)
            else:
                raise UnsupportedFileTypeError(
                    detail=f"Unsupported file type: {content_type}",
                    extra={"content_type": content_type}
                )

            # Clean and normalize extracted text
            cleaned_text = self._clean_text(text)

            logger.info(
                "document_extraction_completed",
                filename=filename,
                extracted_length=len(cleaned_text)
            )

            return cleaned_text

        except (UnsupportedFileTypeError, FileSizeError):
            raise
        except Exception as e:
            logger.error(
                "document_extraction_failed",
                filename=filename,
                error=str(e),
                error_type=type(e).__name__
            )
            raise DocumentExtractionError(
                detail=f"Failed to extract text from {filename}: {str(e)}",
                extra={"filename": filename, "error": str(e)}
            )

    def _extract_from_pdf(self, file_content: bytes) -> str:
        """Extract text from PDF using PyMuPDF."""
        text_parts = []

        try:
            with fitz.open(stream=file_content, filetype="pdf") as doc:
                for page_num in range(len(doc)):
                    page = doc[page_num]
                    text = page.get_text()
                    if text.strip():
                        text_parts.append(text)

            return "\n\n".join(text_parts)

        except Exception as e:
            raise DocumentExtractionError(
                detail=f"PDF extraction failed: {str(e)}",
                extra={"error": str(e)}
            )

    def _extract_from_docx(self, file_content: bytes) -> str:
        """Extract text from DOCX using python-docx."""
        text_parts = []

        try:
            doc = Document(io.BytesIO(file_content))

            # Extract paragraphs
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)

            # Extract tables
            for table in doc.tables:
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        if cell.text.strip():
                            row_text.append(cell.text.strip())
                    if row_text:
                        text_parts.append(" | ".join(row_text))

            return "\n\n".join(text_parts)

        except PackageNotFoundError:
            raise DocumentExtractionError(
                detail="Invalid or corrupted DOCX file",
                extra={"error": "PackageNotFoundError"}
            )
        except Exception as e:
            raise DocumentExtractionError(
                detail=f"DOCX extraction failed: {str(e)}",
                extra={"error": str(e)}
            )

    def _clean_text(self, text: str) -> str:
        """Clean and normalize extracted text."""
        # Replace multiple whitespace with single space
        text = re.sub(r'\s+', ' ', text)

        # Remove control characters except newlines and tabs
        text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)

        # Normalize line endings
        text = text.replace('\r\n', '\n').replace('\r', '\n')

        # Trim
        text = text.strip()

        # Limit length
        if len(text) > settings.MAX_REQUIREMENT_LENGTH:
            text = text[:settings.MAX_REQUIREMENT_LENGTH]

        return text

    def identify_requirements(self, text: str) -> List[dict]:
        """
        Identify technical requirements from extracted text.

        This is a simple heuristic-based approach. In production,
        this could be enhanced with NLP models.
        """
        requirements = []

        # Split into sentences
        sentences = re.split(r'[.!?]+', text)

        # Technical keywords that indicate requirements
        technical_indicators = [
            'grade', 'type', 'class', 'specification', 'standard',
            'shall', 'must', 'required', 'minimum', 'maximum',
            'conforming to', 'comply with', 'as per', 'in accordance',
            'diameter', 'thickness', 'strength', 'capacity',
            'voltage', 'current', 'pressure', 'temperature',
            'material', 'composition', 'dimension', 'tolerance'
        ]

        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) < 20:
                continue

            # Check for technical indicators
            sentence_lower = sentence.lower()
            matched_keywords = [
                kw for kw in technical_indicators
                if kw in sentence_lower
            ]

            if matched_keywords:
                requirements.append({
                    "text": sentence,
                    "keywords": matched_keywords,
                    "confidence": min(0.5 + len(matched_keywords) * 0.1, 1.0)
                })

        # If no technical requirements found, return the whole text as one requirement
        if not requirements and text.strip():
            requirements.append({
                "text": text[:500],  # Limit preview
                "keywords": [],
                "confidence": 0.3
            })

        return requirements[:10]  # Limit to top 10