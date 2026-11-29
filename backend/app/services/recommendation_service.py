"""Recommendation service with guardrails and ranking."""

import time
import uuid
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from app.core.config import get_settings
from app.core.exceptions import NoConfidentMatchError, AmbiguousMatchError
from app.core.logging import get_logger, RecommendationLogger
from app.services.embedding_service import embedding_service
from app.services.vector_search_service import vector_search_service
from app.services.text_processing_service import TextProcessingService
from app.services.explanation_service import explanation_service

settings = get_settings()
logger = get_logger(__name__)
recommendation_logger = RecommendationLogger(logger)
text_processor = TextProcessingService()


@dataclass
class RecommendationResult:
    standard_id: str
    is_code: str
    title: str
    description: Optional[str]
    category: Optional[str]
    edition: Optional[str]
    status: str
    source_url: Optional[str]
    technical_keywords: List[str]
    similarity_score: float
    rank: int
    explanation: str


class RecommendationService:
    def __init__(self):
        self.similarity_threshold = settings.SIMILARITY_THRESHOLD
        self.ambiguity_threshold = settings.AMBIGUITY_THRESHOLD
        self.max_recommendations = settings.MAX_RECOMMENDATIONS

    async def recommend_from_text(self, requirement: str, user_id: str) -> Dict[str, Any]:
        request_id = str(uuid.uuid4())[:8]
        start_time = time.perf_counter()
        logger.info("recommendation_started", request_id=request_id, user_id=user_id, requirement_length=len(requirement))

        try:
            normalized_requirement = text_processor.normalize(requirement)
            extracted_requirements = text_processor.extract_keywords(normalized_requirement)

            embedding_start = time.perf_counter()
            query_embedding = embedding_service.generate_embedding(normalized_requirement)
            embedding_time_ms = int((time.perf_counter() - embedding_start) * 1000)

            search_start = time.perf_counter()
            candidates = await vector_search_service.search_similar(
                query_embedding=query_embedding,
                limit=self.max_recommendations * 3,
                similarity_threshold=self.similarity_threshold,
                status_filter="active"
            )
            vector_search_time_ms = int((time.perf_counter() - search_start) * 1000)

            recommendations = self._apply_guardrails_and_rank(candidates, normalized_requirement)

            for rec in recommendations:
                rec.explanation = explanation_service.generate_explanation(requirement=normalized_requirement, standard=rec)

            decision = self._determine_decision(recommendations)
            processing_time_ms = int((time.perf_counter() - start_time) * 1000)

            response = {
                "request_id": request_id, "decision": decision,
                "results": [{"is_code": r.is_code, "title": r.title, "description": r.description, "category": r.category, "edition": r.edition, "status": r.status, "source_url": r.source_url, "technical_keywords": r.technical_keywords, "similarity_score": round(r.similarity_score, 4), "rank": r.rank, "explanation": r.explanation} for r in recommendations],
                "extracted_requirements": [{"text": req, "keywords": [], "confidence": 0.8} for req in extracted_requirements[:5]],
                "processing_time_ms": processing_time_ms, "embedding_time_ms": embedding_time_ms, "vector_search_time_ms": vector_search_time_ms
            }

            recommendation_logger.log_recommendation(request_id=request_id, user_id=user_id, requirement_length=len(requirement), results_count=len(recommendations), decision=decision, processing_time_ms=processing_time_ms, embedding_time_ms=embedding_time_ms, vector_search_time_ms=vector_search_time_ms, similarity_scores=[r.similarity_score for r in recommendations])

            await vector_search_service.save_recommendation_history(user_id=uuid.UUID(user_id), requirement_text=requirement, result_count=len(recommendations), decision=decision, processing_time_ms=processing_time_ms, results=[{"standard_id": r.standard_id, "similarity_score": r.similarity_score, "rank": r.rank, "explanation": r.explanation} for r in recommendations])

            logger.info("recommendation_completed", request_id=request_id, decision=decision, results_count=len(recommendations), processing_time_ms=processing_time_ms)
            return response

        except (NoConfidentMatchError, AmbiguousMatchError) as e:
            processing_time_ms = int((time.perf_counter() - start_time) * 1000)
            decision = "no_confident_match" if isinstance(e, NoConfidentMatchError) else "ambiguous_match"
            response = {"request_id": request_id, "decision": decision, "results": [], "extracted_requirements": [], "processing_time_ms": processing_time_ms, "embedding_time_ms": 0, "vector_search_time_ms": 0}
            if isinstance(e, NoConfidentMatchError):
                recommendation_logger.log_no_match(request_id, user_id, requirement[:100])
            else:
                recommendation_logger.log_ambiguous_match(request_id, user_id, [])
            return response
        except Exception as e:
            processing_time_ms = int((time.perf_counter() - start_time) * 1000)
            logger.error("recommendation_failed", request_id=request_id, user_id=user_id, error=str(e), processing_time_ms=processing_time_ms)
            raise

    def _apply_guardrails_and_rank(self, candidates: List[Dict[str, Any]], requirement: str) -> List[RecommendationResult]:
        if not candidates:
            raise NoConfidentMatchError()
        eligible = [c for c in candidates if c.get("status") == "active" and c.get("is_code") and c.get("title")]
        if not eligible:
            raise NoConfidentMatchError()
        eligible.sort(key=lambda x: x.get("similarity", 0), reverse=True)
        if len(eligible) >= 2:
            top_score = eligible[0].get("similarity", 0)
            second_score = eligible[1].get("similarity", 0)
            if top_score - second_score < self.ambiguity_threshold:
                raise AmbiguousMatchError(extra={"top_score": top_score, "second_score": second_score})
        top_candidates = eligible[:self.max_recommendations]
        results = []
        for i, candidate in enumerate(top_candidates):
            results.append(RecommendationResult(standard_id=candidate["id"], is_code=candidate["is_code"], title=candidate["title"], description=candidate.get("description"), category=candidate.get("category"), edition=candidate.get("edition"), status=candidate.get("status", "active"), source_url=candidate.get("source_url"), technical_keywords=candidate.get("technical_keywords", []), similarity_score=candidate.get("similarity", 0), rank=i + 1, explanation=""))
        return results

    def _determine_decision(self, recommendations: List[RecommendationResult]) -> str:
        if not recommendations:
            return "no_confident_match"
        if recommendations[0].similarity_score >= self.similarity_threshold:
            if len(recommendations) >= 2:
                diff = recommendations[0].similarity_score - recommendations[1].similarity_score
                if diff < self.ambiguity_threshold:
                    return "ambiguous_match"
            return "matches_found"
        return "review_required"


recommendation_service = RecommendationService()