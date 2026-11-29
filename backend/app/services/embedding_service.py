"""Embedding generation service using FastEmbed."""

import time
from typing import List, Optional
from fastembed import TextEmbedding

from app.core.config import get_settings
from app.core.exceptions import EmbeddingError
from app.core.logging import get_logger

settings = get_settings()
logger = get_logger(__name__)


class EmbeddingService:
    """Service for generating text embeddings using FastEmbed."""

    _instance: Optional['EmbeddingService'] = None
    _model: Optional[TextEmbedding] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._model is None:
            self._initialize_model()

    def _initialize_model(self) -> None:
        """Initialize the embedding model."""
        try:
            logger.info(
                "embedding_model_loading",
                model=settings.EMBEDDING_MODEL,
                cache_dir=settings.EMBEDDING_CACHE_DIR
            )

            self._model = TextEmbedding(
                model_name=settings.EMBEDDING_MODEL,
                cache_dir=settings.EMBEDDING_CACHE_DIR
            )

            logger.info("embedding_model_loaded")

        except Exception as e:
            logger.error(
                "embedding_model_load_failed",
                error=str(e),
                model=settings.EMBEDDING_MODEL
            )
            raise EmbeddingError(
                detail=f"Failed to load embedding model: {str(e)}",
                extra={"model": settings.EMBEDDING_MODEL, "error": str(e)}
            )

    @property
    def model(self) -> TextEmbedding:
        """Get the embedding model instance."""
        if self._model is None:
            self._initialize_model()
        return self._model

    @property
    def dimensions(self) -> int:
        """Get embedding dimensions."""
        return settings.EMBEDDING_DIMENSIONS

    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for a single text.

        Args:
            text: Input text

        Returns:
            Embedding vector as list of floats
        """
        if not text or not text.strip():
            raise EmbeddingError(
                detail="Cannot generate embedding for empty text",
                extra={"error": "empty_text"}
            )

        start_time = time.perf_counter()

        try:
            # FastEmbed returns a generator, convert to list
            embeddings = list(self._model.embed([text]))

            if not embeddings or len(embeddings[0]) == 0:
                raise EmbeddingError(
                    detail="Generated empty embedding",
                    extra={"error": "empty_embedding"}
                )

            embedding = embeddings[0].tolist()

            elapsed_ms = (time.perf_counter() - start_time) * 1000

            logger.debug(
                "embedding_generated",
                text_length=len(text),
                dimensions=len(embedding),
                time_ms=round(elapsed_ms, 2)
            )

            return embedding

        except EmbeddingError:
            raise
        except Exception as e:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            logger.error(
                "embedding_generation_failed",
                text_length=len(text),
                time_ms=round(elapsed_ms, 2),
                error=str(e)
            )
            raise EmbeddingError(
                detail=f"Failed to generate embedding: {str(e)}",
                extra={"error": str(e), "text_length": len(text)}
            )

    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts.

        Args:
            texts: List of input texts

        Returns:
            List of embedding vectors
        """
        if not texts:
            return []

        # Filter empty texts
        valid_texts = [t for t in texts if t and t.strip()]
        if not valid_texts:
            raise EmbeddingError(
                detail="No valid texts to embed",
                extra={"error": "all_empty_texts"}
            )

        start_time = time.perf_counter()

        try:
            embeddings = list(self._model.embed(valid_texts))

            result = [emb.tolist() for emb in embeddings]

            elapsed_ms = (time.perf_counter() - start_time) * 1000

            logger.info(
                "batch_embeddings_generated",
                count=len(result),
                dimensions=len(result[0]) if result else 0,
                time_ms=round(elapsed_ms, 2)
            )

            return result

        except Exception as e:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            logger.error(
                "batch_embedding_generation_failed",
                count=len(valid_texts),
                time_ms=round(elapsed_ms, 2),
                error=str(e)
            )
            raise EmbeddingError(
                detail=f"Failed to generate batch embeddings: {str(e)}",
                extra={"error": str(e), "count": len(valid_texts)}
            )

    def cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        Calculate cosine similarity between two vectors.

        Args:
            vec1: First vector
            vec2: Second vector

        Returns:
            Cosine similarity score (0-1)
        """
        if len(vec1) != len(vec2):
            raise ValueError("Vectors must have same dimensions")

        if not vec1 or not vec2:
            return 0.0

        # Calculate dot product
        dot_product = sum(a * b for a, b in zip(vec1, vec2))

        # Calculate magnitudes
        mag1 = sum(a * a for a in vec1) ** 0.5
        mag2 = sum(b * b for b in vec2) ** 0.5

        if mag1 == 0 or mag2 == 0:
            return 0.0

        return dot_product / (mag1 * mag2)


# Global instance
embedding_service = EmbeddingService()