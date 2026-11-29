"""Metrics collection and reporting service."""

import time
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from collections import defaultdict
from threading import Lock
from app.core.config import get_settings
from app.core.logging import get_logger

settings = get_settings()
logger = get_logger(__name__)


@dataclass
class RequestMetrics:
    request_id: str
    timestamp: float
    endpoint: str
    method: str
    status_code: int
    duration_ms: float
    user_id: Optional[str] = None
    embedding_time_ms: Optional[float] = None
    vector_search_time_ms: Optional[float] = None
    results_count: int = 0
    decision: str = ""
    error: Optional[str] = None


class MetricsService:
    def __init__(self):
        self._lock = Lock()
        self._requests: List[RequestMetrics] = []
        self._max_requests = 10000
        self._counters = defaultdict(int)
        self._latencies = defaultdict(list)

    def record_request(self, metrics: RequestMetrics):
        with self._lock:
            self._requests.append(metrics)
            if len(self._requests) > self._max_requests:
                self._requests = self._requests[-self._max_requests:]
            self._counters["total_requests"] += 1
            if 200 <= metrics.status_code < 400:
                self._counters["successful_requests"] += 1
            else:
                self._counters["failed_requests"] += 1
            self._counters[f"status_{metrics.status_code}"] += 1
            self._counters[f"endpoint_{metrics.endpoint}"] += 1
            self._counters[f"decision_{metrics.decision}"] += 1
            self._latencies["total"].append(metrics.duration_ms)
            if metrics.embedding_time_ms:
                self._latencies["embedding"].append(metrics.embedding_time_ms)
            if metrics.vector_search_time_ms:
                self._latencies["vector_search"].append(metrics.vector_search_time_ms)

    def get_performance_metrics(self):
        with self._lock:
            if not self._requests:
                return {"total_requests": 0, "successful_requests": 0, "failed_requests": 0, "error_rate": 0, "avg_response_time_ms": 0, "p95_response_time_ms": 0, "avg_embedding_time_ms": 0, "avg_vector_search_time_ms": 0, "decision_distribution": {}, "status_codes": {}}
            total = len(self._requests)
            successful = sum(1 for r in self._requests if 200 <= r.status_code < 400)
            failed = total - successful
            durations = sorted(r.duration_ms for r in self._requests)
            avg_duration = sum(durations) / len(durations)
            p95_idx = int(len(durations) * 0.95)
            p95_duration = durations[p95_idx] if durations else 0
            embed_times = self._latencies.get("embedding", [])
            avg_embed = sum(embed_times) / len(embed_times) if embed_times else 0
            search_times = self._latencies.get("vector_search", [])
            avg_search = sum(search_times) / len(search_times) if search_times else 0
            decisions = defaultdict(int)
            for r in self._requests:
                if r.decision:
                    decisions[r.decision] += 1
            return {"total_requests": total, "successful_requests": successful, "failed_requests": failed, "error_rate": round(failed / total * 100, 2) if total > 0 else 0, "avg_response_time_ms": round(avg_duration, 2), "p95_response_time_ms": round(p95_duration, 2), "avg_embedding_time_ms": round(avg_embed, 2), "avg_vector_search_time_ms": round(avg_search, 2), "decision_distribution": dict(decisions), "status_codes": dict((k, v) for k, v in self._counters.items() if k.startswith("status_"))}

    def get_recommendation_metrics(self):
        return {"top_1_accuracy": 0.0, "precision_at_3": 0.0, "recall_at_3": 0.0, "mrr": 0.0, "no_match_false_recommendation_rate": 0.0, "withdrawn_standard_leakage": 0}

    def get_usage_metrics(self):
        with self._lock:
            now = time.time()
            day_ago = now - 86400
            week_ago = now - 604800
            users_24h = set()
            users_7d = set()
            for r in self._requests:
                if r.user_id and r.timestamp >= day_ago:
                    users_24h.add(r.user_id)
                if r.user_id and r.timestamp >= week_ago:
                    users_7d.add(r.user_id)
            return {"total_users": len(set(r.user_id for r in self._requests if r.user_id)), "active_users_24h": len(users_24h), "active_users_7d": len(users_7d), "total_recommendations": sum(1 for r in self._requests if r.endpoint == "/recommendations/text"), "recommendations_today": sum(1 for r in self._requests if r.endpoint == "/recommendations/text" and r.timestamp >= day_ago), "recommendations_this_week": sum(1 for r in self._requests if r.endpoint == "/recommendations/text" and r.timestamp >= week_ago), "no_match_count": self._counters.get("decision_no_confident_match", 0), "ambiguous_match_count": self._counters.get("decision_ambiguous_match", 0), "document_uploads": self._counters.get("endpoint_/recommendations/document", 0)}

    def get_system_metrics(self):
        return {"performance": self.get_performance_metrics(), "recommendation": self.get_recommendation_metrics(), "usage": self.get_usage_metrics()}

    def record_latency_breakdown(self, request_id: str, model: str, embedding_time_ms: float, vector_search_time_ms: float, total_time_ms: float, results_count: int, decision: str, http_status: int):
        logger.info("latency_breakdown", request_id=request_id, model=model, embedding_time_ms=round(embedding_time_ms, 2), vector_search_time_ms=round(vector_search_time_ms, 2), total_time_ms=round(total_time_ms, 2), results_count=results_count, decision=decision, http_status=http_status)


metrics_service = MetricsService()