"""Recommendation endpoints."""

import time
import uuid
from typing import List
from fastapi import APIRouter, Depends, File, UploadFile, Form, HTTPException, status

from app.schemas.recommendation import RequirementInput, RecommendationResponse
from app.core.security import get_current_user
from app.core.exceptions import ValidationError, FileSizeError, UnsupportedFileTypeError, DocumentExtractionError
from app.core.logging import get_logger
from app.services.document_service import DocumentService
from app.services.recommendation_service import recommendation_service
from app.services.metrics_service import metrics_service, RequestMetrics

logger = get_logger(__name__)
router = APIRouter()
document_service = DocumentService()


@router.post("/recommendations/text", response_model=RecommendationResponse)
async def recommend_from_text(input_data: RequirementInput, current_user: dict = Depends(get_current_user)) -> RecommendationResponse:
    start_time = time.perf_counter()
    request_id = str(uuid.uuid4())[:8]
    logger.info("recommendation_text_request", request_id=request_id, user_id=current_user["user_id"], requirement_length=len(input_data.requirement))

    try:
        result = await recommendation_service.recommend_from_text(requirement=input_data.requirement, user_id=current_user["user_id"])
        total_time_ms = int((time.perf_counter() - start_time) * 1000)
        metrics_service.record_request(RequestMetrics(request_id=request_id, timestamp=time.time(), endpoint="/recommendations/text", method="POST", status_code=200, duration_ms=total_time_ms, user_id=current_user["user_id"], embedding_time_ms=result.get("embedding_time_ms"), vector_search_time_ms=result.get("vector_search_time_ms"), results_count=len(result.get("results", [])), decision=result.get("decision", "")))
        metrics_service.record_latency_breakdown(request_id=request_id, model="BAAI/bge-small-en-v1.5", embedding_time_ms=result.get("embedding_time_ms", 0), vector_search_time_ms=result.get("vector_search_time_ms", 0), total_time_ms=total_time_ms, results_count=len(result.get("results", [])), decision=result.get("decision", ""), http_status=200)
        return RecommendationResponse(**result)
    except ValidationError:
        raise
    except Exception as e:
        total_time_ms = int((time.perf_counter() - start_time) * 1000)
        logger.error("recommendation_text_failed", request_id=request_id, error=str(e))
        metrics_service.record_request(RequestMetrics(request_id=request_id, timestamp=time.time(), endpoint="/recommendations/text", method="POST", status_code=500, duration_ms=total_time_ms, user_id=current_user["user_id"], error=str(e)))
        raise


@router.post("/recommendations/document", response_model=RecommendationResponse)
async def recommend_from_document(file: UploadFile = File(...), current_user: dict = Depends(get_current_user)) -> RecommendationResponse:
    start_time = time.perf_counter()
    request_id = str(uuid.uuid4())[:8]
    logger.info("recommendation_document_request", request_id=request_id, user_id=current_user["user_id"], filename=file.filename, content_type=file.content_type)
    try:
        file_content = await file.read()
        extracted_text = await document_service.extract_text(file_content=file_content, filename=file.filename or "unknown", content_type=file.content_type or "application/octet-stream")
        if not extracted_text or not extracted_text.strip():
            raise DocumentExtractionError(detail="No extractable text found in document. Scanned documents (images) are not supported.", extra={"filename": file.filename})
        extracted_requirements = document_service.identify_requirements(extracted_text)
        result = await recommendation_service.recommend_from_text(requirement=extracted_text, user_id=current_user["user_id"])
        result["extracted_requirements"] = [{"text": req["text"], "keywords": req["keywords"], "confidence": req["confidence"]} for req in extracted_requirements]
        total_time_ms = int((time.perf_counter() - start_time) * 1000)
        metrics_service.record_request(RequestMetrics(request_id=request_id, timestamp=time.time(), endpoint="/recommendations/document", method="POST", status_code=200, duration_ms=total_time_ms, user_id=current_user["user_id"], embedding_time_ms=result.get("embedding_time_ms"), vector_search_time_ms=result.get("vector_search_time_ms"), results_count=len(result.get("results", [])), decision=result.get("decision", "")))
        return RecommendationResponse(**result)
    except (FileSizeError, UnsupportedFileTypeError, DocumentExtractionError):
        raise
    except Exception as e:
        total_time_ms = int((time.perf_counter() - start_time) * 1000)
        logger.error("recommendation_document_failed", request_id=request_id, error=str(e))
        metrics_service.record_request(RequestMetrics(request_id=request_id, timestamp=time.time(), endpoint="/recommendations/document", method="POST", status_code=500, duration_ms=total_time_ms, user_id=current_user["user_id"], error=str(e)))
        raise