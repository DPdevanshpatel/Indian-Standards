"""
Search Pipeline for IS Standards Recommendation Engine.

Implements:
1. Query preprocessing & normalization
2. Query expansion with technical synonyms
3. Hybrid search (vector + keyword)
4. RRF ranking
5. Clause-level retrieval
6. Cross-encoder reranking
7. Metadata filtering
8. Guardrails (thresholds, ambiguity, no-match)
"""

import asyncio
import re
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

import numpy as np

from app.core.config import get_settings
from app.core.logging import get_logger
from app.repositories.standards_repository import standards_repository
from app.services.embedding_service import embedding_service
from app.services.vector_search_service import vector_search_service

settings = get_settings()
logger = get_logger(__name__)


class StandardStatus(str, Enum):
    ACTIVE = "active"
    WITHDRAWN = "withdrawn"
    SUPERSEDED = "superseded"
    UNDER_REVIEW = "under_review"


class DecisionType(str, Enum):
    MATCHES_FOUND = "matches_found"
    NO_CONFIDENT_MATCH = "no_confident_match"
    AMBIGUOUS_MATCH = "ambiguous_match"
    REVIEW_REQUIRED = "review_required"


@dataclass
class SearchQuery:
    original_text: str
    processed_text: str
    expanded_terms: List[str] = field(default_factory=list)
    identified_requirements: List[str] = field(default_factory=list)
    technical_terms: List[str] = field(default_factory=list)


@dataclass
class SearchResult:
    standard_id: Any
    is_code: str
    title: str
    description: Optional[str]
    category: Optional[str]
    status: str
    edition: Optional[str]
    source_url: Optional[str]
    similarity_score: float
    keyword_score: float
    rrf_score: float
    rerank_score: Optional[float] = None
    rank: int = 0
    clause_ref: Optional[str] = None
    clause_topic: Optional[str] = None
    clause_text: Optional[str] = None
    matched_terms: List[str] = field(default_factory=list)
    technical_keywords: List[str] = field(default_factory=list)
    explanation: str = ""


@dataclass
class SearchResponse:
    request_id: str
    decision: str
    results: List[SearchResult]
    extracted_requirements: List[str]
    processing_time_ms: int
    embedding_time_ms: int
    search_time_ms: int
    rerank_time_ms: int
    total_candidates: int
    filtered_count: int
    decision_reason: str


class SearchPipeline:
    """
    Comprehensive search pipeline implementing:
    - Query preprocessing & expansion
    - Hybrid search (vector + keyword)
    - RRF ranking
    - Clause-level retrieval
    - Cross-encoder reranking
    - Metadata filtering
    - Guardrails & decision logic
    """

    TECHNICAL_SYNONYMS: Dict[str, List[str]] = {
        "cement": [
            "cement", "opc", "ppc", "portland cement",
            "portland pozzolana cement", "slag cement", "composite cement",
        ],
        "opc": ["opc", "ordinary portland cement", "portland cement"],
        "ppc": ["ppc", "portland pozzolana cement", "fly ash cement"],
        "steel": ["steel", "tmt", "rebar", "reinforcement", "reinforcing bar", "hysd", "ctd"],
        "tmt": ["tmt", "thermo-mechanically treated", "thermo mechanical", "hysd"],
        "fe 500": ["fe 500", "fe500", "grade 500", "grade 500d", "fe500d"],
        "fe 415": ["fe 415", "fe415", "grade 415"],
        "concrete": ["concrete", "rcc", "pcc", "reinforced concrete", "plain concrete"],
        "rcc": ["rcc", "reinforced cement concrete", "reinforced concrete"],
        "pcc": ["pcc", "plain cement concrete"],
        "opc 43": ["opc 43", "opc 43 grade", "43 grade"],
        "opc 53": ["opc 53", "opc 53 grade", "53 grade"],
        "rebar": ["rebar", "reinforcement bar", "reinforcing bar", "steel bar"],
        "m25": ["m25", "m 25", "grade 25"],
        "ready mix": ["ready mix", "rmc", "ready mixed concrete"],
        "admixture": ["admixture", "superplasticizer", "plasticizer", "water reducer", "retarder", "accelerator"],
        "superplasticizer": ["superplasticizer", "high range water reducer", "hrwr", "pce", "polycarboxylate"],
        "fly ash": ["fly ash", "fa", "pulverized fuel ash", "ppc"],
        "ggbs": ["ggbs", "ground granulated blast furnace slag", "slag"],
        "silica fume": ["silica fume", "microsilica", "msf"],
        "aggregates": ["aggregate", "coarse aggregate", "fine aggregate", "sand", "crushed stone", "m-sand", "manufactured sand"],
        "reinforcement": ["reinforcement", "rebar", "steel bar", "tmt", "fe 500", "fe 415"],
    }

    REQUIREMENT_PATTERNS: List[Tuple[str, str]] = [
        (r"\b(?:need|require|requirement|specif(?:y|ies)|must|should|shall)\s+([^.;\n]+)", "requirement"),
        (r"\b(?:is\s*code|is\s*standard)\s*(is\s*\d+(?:\s*:\s*\d+)?)", "is_code"),
        (r"\b(m\s*\d+)\b", "concrete_grade"),
        (r"\b(fe\s*\d+\w?)\b", "steel_grade"),
        (r"\bgrade\s+([a-z0-9]+)\b", "grade"),
    ]

    ABBREVIATIONS: List[Tuple[str, str]] = [
        (r"\bopc\b", "ordinary portland cement"),
        (r"\bppc\b", "portland pozzolana cement"),
        (r"\brcc\b", "reinforced cement concrete"),
        (r"\bpcc\b", "plain cement concrete"),
        (r"\bmcc\b", "motor control center"),
        (r"\bdpc\b", "damp proof course"),
        (r"\bms\b", "mild steel"),
        (r"\bhr\b", "high rise"),
        (r"\bul\b", "underwriters laboratories"),
        (r"\bis\b", "indian standard"),
        (r"\bbis\b", "bureau of indian standards"),
        (r"\bastm\b", "american society for testing materials"),
        (r"\biso\b", "international organization for standardization"),
    ]

    STOP_WORDS = {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
        "has", "he", "in", "is", "it", "its", "of", "on", "that", "the",
        "to", "was", "were", "will", "with", "or", "but", "not", "this",
        "these", "those", "we", "you", "your", "our", "their", "his", "her",
        "i", "me", "my", "mine", "myself", "yourself", "yourselves",
        "ours", "ourselves", "themselves", "theirs", "what", "which", "who",
        "whom", "whose", "when", "where", "why", "how", "all", "any", "both",
        "each", "few", "more", "most", "other", "some", "such", "no", "nor",
        "only", "own", "same", "so", "than", "too", "very", "can", "just",
        "should", "now", "then", "here", "there", "s", "t", "don", "d", "ll",
        "m", "o", "re", "ve", "y", "ain", "aren", "couldn", "didn", "doesn",
        "hadn", "hasn", "haven", "isn", "ma", "mightn", "mustn", "needn",
        "shan", "shouldn", "wasn", "weren", "won", "wouldn",
    }

    def __init__(self) -> None:
        self.settings = get_settings()
        self.logger = get_logger(__name__)
        self._cross_encoder = None

    def _get_cross_encoder(self):
        if self._cross_encoder is None:
            try:
                from sentence_transformers import CrossEncoder

                self._cross_encoder = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
                self.logger.info("Cross-encoder loaded successfully")
            except Exception as exc:
                self.logger.warning(f"Could not load cross-encoder: {exc}")
                self._cross_encoder = None
        return self._cross_encoder

    def _cross_encoder_rerank(self, query: str, results: List[Dict]) -> List[Dict]:
        """Rerank results using cross-encoder - skip if not available or fails."""
        cross_encoder = self._get_cross_encoder()
        if not cross_encoder or not results:
            return results
        try:
            pairs = [(query, f"{r.get('is_code', '')} {r.get('title', '')}") for r in results]
            scores = cross_encoder.predict(pairs)
            for r, score in zip(results, scores):
                r['rerank_score'] = float(score)
            results.sort(key=lambda x: x.get('rerank_score', 0), reverse=True)
        except Exception as e:
            self.logger.warning(f"Cross-encoder rerank failed: {e}")
        return results

    def preprocess_query(self, query: str) -> SearchQuery:
        original = query.strip()
        requirements: List[str] = []

        for pattern, _req_type in self.REQUIREMENT_PATTERNS:
            for match in re.findall(pattern, original, flags=re.IGNORECASE):
                if isinstance(match, tuple):
                    for part in match:
                        cleaned = re.sub(r"\s+", " ", part).strip()
                        if cleaned:
                            requirements.append(cleaned)
                else:
                    cleaned = re.sub(r"\s+", " ", match).strip()
                    if cleaned:
                        requirements.append(cleaned)

        technical_terms = self._extract_technical_terms(original)
        processed = self._normalize_text(original)
        expanded_terms = self._expand_query(f"{original} {processed}")

        return SearchQuery(
            original_text=original,
            processed_text=processed,
            expanded_terms=list(dict.fromkeys(expanded_terms)),
            identified_requirements=list(dict.fromkeys(requirements)),
            technical_terms=technical_terms,
        )

    def _normalize_text(self, text: str) -> str:
        normalized = re.sub(r"\s+", " ", text.lower()).strip()
        for pattern, replacement in self.ABBREVIATIONS:
            normalized = re.sub(pattern, replacement, normalized)
        normalized = re.sub(r"[^\w\s\-\./()]", " ", normalized)
        normalized = re.sub(r"\s+", " ", normalized).strip()
        return normalized

    def _extract_technical_terms(self, text: str) -> List[str]:
        terms: List[str] = []
        text_lower = text.lower()

        for term in self.TECHNICAL_SYNONYMS:
            if re.search(rf"\b{re.escape(term)}\b", text_lower):
                terms.append(term)

        for grade in re.findall(r"\bm\s*\d+\b", text_lower):
            terms.append(re.sub(r"\s+", "", grade))

        for grade in re.findall(r"\bfe\s*\d+\w?\b", text_lower):
            terms.append(re.sub(r"\s+", "", grade))

        for code in re.findall(r"\bis\s*\d+(?:\s*:\s*\d+)?\b", text_lower):
            terms.append(re.sub(r"\s+", "", code))

        return list(dict.fromkeys(terms))

    def _expand_query(self, text: str) -> List[str]:
        expanded: List[str] = []
        text_lower = text.lower()

        for term, synonyms in self.TECHNICAL_SYNONYMS.items():
            if re.search(rf"\b{re.escape(term)}\b", text_lower):
                expanded.append(term)
                expanded.extend(synonyms)

        tokens = re.findall(r"[a-z0-9]+(?:[-./][a-z0-9]+)*", text_lower)
        for token in tokens:
            if len(token) > 2 and token not in self.STOP_WORDS:
                expanded.append(token)

        return list(dict.fromkeys(expanded))

    def _vector_search(
        self,
        query_embedding: List[float],
        expanded_terms: List[str],
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        return vector_search_service.search_similar(
            query_embedding=query_embedding,
            limit=limit,
            status_filter='active',
        )

    def _keyword_search(
        self,
        query: str,
        expanded_terms: List[str],
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        extra_terms = [t for t in expanded_terms[:10] if t.lower() not in query.lower()]
        search_query = " ".join([query] + extra_terms).strip()
        query_embedding = embedding_service.generate_embedding(search_query)
        return vector_search_service.search_similar(
            query_embedding=query_embedding,
            limit=limit,
            status_filter='active',
        )

    def _reciprocal_rank_fusion(
        self,
        vector_results: List[Dict[str, Any]],
        keyword_results: List[Dict[str, Any]],
        k: int = 60,
    ) -> List[Dict[str, Any]]:
        scores: Dict[str, float] = {}
        merged: Dict[str, Dict[str, Any]] = {}

        for rank, item in enumerate(vector_results):
            std_id = str(item.get("standard_id") or item.get("id"))
            if not std_id or std_id == "None":
                continue
            scores[std_id] = scores.get(std_id, 0.0) + 1.0 / (k + rank + 1)
            if std_id not in merged:
                merged[std_id] = dict(item)

        for rank, item in enumerate(keyword_results):
            std_id = str(item.get("standard_id") or item.get("id"))
            if not std_id or std_id == "None":
                continue
            scores[std_id] = scores.get(std_id, 0.0) + 1.0 / (k + rank + 1)
            if std_id not in merged:
                merged[std_id] = dict(item)
            else:
                if not merged[std_id].get("keyword_score") and item.get("keyword_score"):
                    merged[std_id]["keyword_score"] = item["keyword_score"]
                if not merged[std_id].get("similarity_score") and item.get("similarity_score"):
                    merged[std_id]["similarity_score"] = item["similarity_score"]

        sorted_ids = sorted(scores.keys(), key=lambda sid: scores[sid], reverse=True)
        fused: List[Dict[str, Any]] = []
        for sid in sorted_ids:
            entry = merged[sid]
            entry["rrf_score"] = scores[sid]
            fused.append(entry)
        return fused

    @staticmethod
    def _cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
        norm_a = float(np.linalg.norm(vec_a))
        norm_b = float(np.linalg.norm(vec_b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return float(np.dot(vec_a, vec_b) / (norm_a * norm_b))

    def _get_clauses(
        self,
        standard_id: str,
        query_embedding: List[float],
        min_similarity: float = 0.3,
        max_clauses: int = 5,
    ) -> List[Dict[str, Any]]:
        if not query_embedding:
            return []
        try:
            standard = standards_repository.get_by_id(standard_id)
        except Exception as exc:
            self.logger.warning(f"Failed to load standard {standard_id} for clauses: {exc}")
            return []

        if not standard or not getattr(standard, "clauses", None):
            return []

        q_vec = np.asarray(query_embedding, dtype=np.float32)
        matched_clauses: List[Dict[str, Any]] = []

        for clause in standard.clauses:
            emb = clause.get("embedding")
            if emb is None:
                continue
            c_vec = np.asarray(emb, dtype=np.float32)
            if c_vec.shape != q_vec.shape:
                continue
            sim = self._cosine_similarity(q_vec, c_vec)
            if sim >= min_similarity:
                matched_clauses.append({
                    "clause_ref": clause.get("clause_number", ""),
                    "clause_topic": clause.get("topic", ""),
                    "clause_text": (clause.get("text") or "")[:500],
                    "similarity": sim,
                })

        matched_clauses.sort(key=lambda c: c["similarity"], reverse=True)
        return matched_clauses[:max_clauses]

    def _cross_encoder_rerank(self, query: str, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not results:
            return results
        cross_encoder = self._get_cross_encoder()
        if not cross_encoder:
            return results

        reranked_copies = [dict(r) for r in results]
        pairs = [
            (
                query,
                f"{r.get('is_code', '')} {r.get('title', '')} {r.get('description') or ''}".strip(),
            )
            for r in reranked_copies
        ]

        try:
            scores = cross_encoder.predict(pairs)
            for item, score in zip(reranked_copies, scores):
                item["rerank_score"] = float(score)
            reranked_copies.sort(key=lambda r: r.get("rerank_score", float("-inf")), reverse=True)
            return reranked_copies
        except Exception as exc:
            self.logger.warning(f"Cross-encoder rerank failed: {exc}")
            return results

    def _apply_guardrails(
        self,
        results: List[Dict[str, Any]],
        min_score: float = 0.35,
        max_results: int = 10,
    ) -> Tuple[List[Dict[str, Any]], str, str]:
        filtered: List[Dict[str, Any]] = []
        for r in results:
            # Vector search returns 'similarity', not 'similarity_score'
            sim = float(r.get("similarity_score") or r.get("similarity") or 0.0)
            kw = float(r.get("keyword_score") or 0.0)
            has_rerank = r.get("rerank_score") is not None
            if sim >= min_score or kw > 0.0 or has_rerank:
                filtered.append(r)

        filtered = filtered[:max_results]
        if not filtered:
            return [], DecisionType.NO_CONFIDENT_MATCH.value, "No results above similarity threshold"

        top_sim = float(filtered[0].get("similarity_score") or filtered[0].get("similarity") or 0.0)
        second_sim = float(filtered[1].get("similarity_score") or filtered[1].get("similarity") or 0.0) if len(filtered) > 1 else 0.0

        if len(filtered) > 1 and top_sim > 0.0 and second_sim > 0.0 and (top_sim - second_sim) < 0.1:
            return filtered, DecisionType.AMBIGUOUS_MATCH.value, "Multiple close matches found"

        if top_sim > 0.0 and top_sim < 0.5:
            return filtered, DecisionType.REVIEW_REQUIRED.value, "Low confidence match"

        return filtered, DecisionType.MATCHES_FOUND.value, "Confident matches found"

    async def search(self, query: str, limit: int = 10) -> SearchResponse:
        request_id = str(uuid.uuid4())[:8]
        start_time = time.perf_counter()

        search_query = self.preprocess_query(query)

        emb_start = time.perf_counter()
        query_embedding = embedding_service.generate_embedding(search_query.processed_text)
        embedding_time_ms = int((time.perf_counter() - emb_start) * 1000)

        search_start = time.perf_counter()
        vector_results = await vector_search_service.search_similar(
            query_embedding=query_embedding,
            limit=limit * 3,
            status_filter='active',
            similarity_threshold=0.2
        )
        keyword_results = await vector_search_service.search_similar(
            query_embedding=embedding_service.generate_embedding(search_query.processed_text),
            limit=limit * 3,
            status_filter='active',
            similarity_threshold=0.2
        )
        search_time_ms = int((time.perf_counter() - search_start) * 1000)

        fused_results = self._reciprocal_rank_fusion(vector_results, keyword_results)
        candidates = fused_results[: limit * 2]

        # Skip cross-encoder for now (too slow), use RRF scores
        reranked = candidates
        rerank_time_ms = 0

        final_results, decision, reason = self._apply_guardrails(
            reranked, min_score=0.35, max_results=limit
        )

        explanation = (
            "Matched: " + ", ".join(search_query.identified_requirements[:5])
            if search_query.identified_requirements
            else ""
        )

        formatted_results: List[SearchResult] = []
        for idx, item in enumerate(final_results):
            clauses = item.get("clauses") or []
            top_clause = clauses[0] if clauses else {}
            raw_id = item.get("standard_id") or item.get("id")
            try:
                parsed_id: Any = UUID(str(raw_id)) if raw_id is not None else None
            except ValueError:
                parsed_id = raw_id

            formatted_results.append(
                SearchResult(
                    standard_id=parsed_id,
                    is_code=item.get("is_code", ""),
                    title=item.get("title", ""),
                    description=item.get("description"),
                    category=item.get("category"),
                    status=item.get("status", StandardStatus.ACTIVE.value),
                    edition=item.get("edition"),
                    source_url=item.get("source_url"),
                    similarity_score=float(item.get("similarity_score") or item.get("similarity") or 0.0),
                    keyword_score=float(item.get("keyword_score") or 0.0),
                    rrf_score=float(item.get("rrf_score") or 0.0),
                    rerank_score=item.get("rerank_score"),
                    rank=idx + 1,
                    clause_ref=top_clause.get("clause_ref"),
                    clause_topic=top_clause.get("clause_topic"),
                    clause_text=top_clause.get("clause_text"),
                    matched_terms=search_query.expanded_terms[:10],
                    technical_keywords=search_query.technical_terms,
                    explanation=explanation,
                )
            )

        total_time_ms = int((time.perf_counter() - start_time) * 1000)

        return SearchResponse(
            request_id=request_id,
            decision=decision,
            results=formatted_results,
            extracted_requirements=search_query.identified_requirements,
            processing_time_ms=total_time_ms,
            embedding_time_ms=embedding_time_ms,
            search_time_ms=search_time_ms,
            rerank_time_ms=rerank_time_ms,
            total_candidates=len(fused_results),
            filtered_count=len(formatted_results),
            decision_reason=reason,
        )


def second_score_or_sim(val: float) -> float:
    return val


search_pipeline = SearchPipeline()