import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any

import asyncpg
import httpx
from pgvector.asyncpg import register_vector

DATABASE_URL = os.getenv("DATABASE_URL", "")
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
TENDERS_BUCKET = os.getenv("SUPABASE_TENDERS_BUCKET", "tenders")
STANDARDS_BUCKET = os.getenv("SUPABASE_STANDARDS_BUCKET", "standards")


class Database:
    def __init__(self) -> None:
        self.pool: asyncpg.Pool | None = None

    async def connect(self) -> None:
        if not DATABASE_URL:
            raise RuntimeError("DATABASE_URL is not set.")

        async def _init_conn(conn: asyncpg.Connection) -> None:
            await register_vector(conn)

        # statement_cache_size=0 is recommended when connecting through PgBouncer/poolers
        self.pool = await asyncpg.create_pool(
            dsn=DATABASE_URL,
            min_size=1,
            max_size=10,
            init=_init_conn,
            statement_cache_size=0,
        )

    async def disconnect(self) -> None:
        if self.pool:
            await self.pool.close()
            self.pool = None

    async def ping(self) -> bool:
        if not self.pool:
            return False
        async with self.pool.acquire() as conn:
            val = await conn.fetchval("SELECT 1")
            return val == 1

    # ---------- Storage ----------

    async def upload_file(self, bucket: str, object_path: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
            return f"local://{bucket}/{object_path}"

        url = f"{SUPABASE_URL}/storage/v1/object/{bucket}/{object_path}"
        headers = {
            "Authorization": f"Bearer {SUPABASE_SERVICE_ROLE_KEY}",
            "apikey": SUPABASE_SERVICE_ROLE_KEY,
            "Content-Type": content_type,
            "x-upsert": "true",
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.post(url, headers=headers, content=data)
            res.raise_for_status()
        return f"{bucket}/{object_path}"

    # ---------- Jobs ----------

    async def create_job(self, filename: str, storage_path: str) -> str:
        job_id = str(uuid.uuid4())
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO public.tender_jobs (job_id, filename, storage_path, status, step_index, requirements)
                VALUES ($1::uuid, $2, $3, 'queued', 0, '[]'::jsonb)
                """,
                job_id,
                filename,
                storage_path,
            )
        return job_id

    async def update_job_progress(self, job_id: str, status: str, step_index: int, error: str | None = None) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE public.tender_jobs
                SET status = $2, step_index = $3, error = $4, updated_at = now()
                WHERE job_id = $1::uuid
                """,
                job_id,
                status,
                step_index,
                error,
            )

    async def save_job_requirements(self, job_id: str, requirements: list[dict[str, Any]], status: str = "extracted") -> None:
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE public.tender_jobs
                SET requirements = $2::jsonb, status = $3, updated_at = now()
                WHERE job_id = $1::uuid
                """,
                job_id,
                json.dumps(requirements),
                status,
            )

    async def save_job_report(self, job_id: str, report: dict[str, Any], step_index: int = 4) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE public.tender_jobs
                SET report = $2::jsonb, status = 'completed', step_index = $3, updated_at = now()
                WHERE job_id = $1::uuid
                """,
                job_id,
                json.dumps(report),
                step_index,
            )

    async def get_job(self, job_id: str) -> dict[str, Any] | None:
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT job_id::text AS job_id, filename, storage_path, status, step_index, requirements, report, error
                FROM public.tender_jobs
                WHERE job_id = $1::uuid
                """,
                job_id,
            )
            if not row:
                return None
            reqs = row["requirements"]
            rep = row["report"]
            return {
                "jobId": row["job_id"],
                "filename": row["filename"],
                "storagePath": row["storage_path"],
                "status": row["status"],
                "stepIndex": row["step_index"],
                "requirements": json.loads(reqs) if isinstance(reqs, str) else (reqs or []),
                "report": json.loads(rep) if isinstance(rep, str) else rep,
                "error": row["error"],
            }

    # ---------- Standards & Vector Search ----------

    async def list_standards(self) -> list[dict[str, Any]]:
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT number, title, status, indexed_at::text AS indexed
                FROM public.standards
                ORDER BY created_at DESC, id DESC
                """
            )
            return [dict(r) for r in rows]

    async def create_standard_with_clauses(
        self,
        number: str,
        title: str,
        status: str,
        storage_path: str | None,
        clauses: list[dict[str, Any]],
    ) -> dict[str, Any]:
        indexed_date = datetime.now(timezone.utc).date()
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                row = await conn.fetchrow(
                    """
                    INSERT INTO public.standards (number, title, status, storage_path, indexed_at)
                    VALUES ($1, $2, $3, $4, $5)
                    RETURNING id, number, title, status, indexed_at::text AS indexed
                    """,
                    number,
                    title,
                    status,
                    storage_path,
                    indexed_date,
                )
                standard_id = row["id"]
                for c in clauses:
                    await conn.execute(
                        """
                        INSERT INTO public.standard_clauses (standard_id, clause_ref, clause_text, embedding)
                        VALUES ($1, $2, $3, $4::vector)
                        """,
                        standard_id,
                        c["clause_ref"],
                        c["clause_text"],
                        c["embedding"],
                    )
                return {
                    "number": row["number"],
                    "title": row["title"],
                    "status": row["status"],
                    "indexed": row["indexed"],
                }

    async def match_clauses_by_vector(
        self,
        query_embedding: list[float],
        limit: int = 8,
        min_similarity: float = 0.45,
    ) -> list[dict[str, Any]]:
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT
                  s.number AS code,
                  s.title,
                  s.status,
                  sc.clause_ref,
                  sc.clause_text,
                  1 - (sc.embedding <=> $1::vector) AS similarity
                FROM public.standard_clauses sc
                JOIN public.standards s ON s.id = sc.standard_id
                WHERE s.status = 'Active'
                  AND sc.embedding IS NOT NULL
                  AND (1 - (sc.embedding <=> $1::vector)) >= $2
                ORDER BY sc.embedding <=> $1::vector
                LIMIT $3
                """,
                query_embedding,
                min_similarity,
                limit,
            )
            return [dict(r) for r in rows]

    async def get_health_metrics(self) -> list[dict[str, Any]]:
        db_ok = await self.ping()
        async with self.pool.acquire() as conn:
            active_jobs = await conn.fetchval(
                "SELECT count(*) FROM public.tender_jobs WHERE status IN ('queued', 'running', 'matching')"
            )
            failed_jobs = await conn.fetchval(
                "SELECT count(*) FROM public.tender_jobs WHERE status = 'failed' AND updated_at >= now() - interval '24 hours'"
            )
            active_standards = await conn.fetchval(
                "SELECT count(*) FROM public.standards WHERE status = 'Active'"
            )
            last_indexed = await conn.fetchval(
                "SELECT max(indexed_at)::text FROM public.standards"
            )

        return [
            {"label": "API service", "value": "Online", "ok": True},
            {"label": "Supabase DB", "value": "Connected" if db_ok else "Down", "ok": db_ok},
            {"label": "Active IS corpus", "value": f"{active_standards} standards", "ok": True},
            {"label": "Active jobs", "value": str(active_jobs), "ok": active_jobs < 25},
            {"label": "Index freshness", "value": last_indexed or "No entries", "ok": True},
            {"label": "Failed jobs (24 h)", "value": str(failed_jobs), "ok": failed_jobs == 0},
        ]