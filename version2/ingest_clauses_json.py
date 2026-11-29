import argparse
import asyncio
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
from typing import Any

from dotenv import load_dotenv

load_dotenv()

from ai_pipeline import EMBEDDING_DIM, embed_texts
from db import Database


def _format_vector(vec: list[float], expected_dim: int) -> str:
    """Validates dimension and formats a Python float list as a pgvector literal."""
    if len(vec) != expected_dim:
        raise ValueError(
            f"Embedding dimension mismatch: got {len(vec)}, expected {expected_dim}."
        )
    for val in vec:
        if not math.isfinite(float(val)):
            raise ValueError("Embedding contains non-finite value (NaN or Inf).")
    return "[" + ",".join(f"{float(x):.8f}" for x in vec) + "]"


async def ingest_file(json_path: Path) -> None:
    if not json_path.exists():
        raise FileNotFoundError(f"JSON file not found: {json_path}")

    payload: dict[str, Any] = json.loads(json_path.read_text(encoding="utf-8"))
    standards: list[dict[str, Any]] = payload.get("standards", [])
    domain_default: str | None = payload.get("domain")

    if not standards:
        print(f"No standards found in {json_path}.")
        return

    db = Database()
    await db.connect()
    indexed_date = datetime.now(timezone.utc).date()

    total_standards = 0
    total_clauses = 0

    try:
        async with db.pool.acquire() as conn:
            has_domain_col = await conn.fetchval(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name = 'standards'
                      AND column_name = 'domain'
                )
                """
            )

            for std in standards:
                number = std["number"].strip()
                title = std["title"].strip()
                status = std.get("status", "Active").strip()
                domain = (std.get("domain") or domain_default or "").strip() or None

                existing_std = await conn.fetchrow(
                    "SELECT id FROM public.standards WHERE number = $1",
                    number,
                )

                if existing_std:
                    standard_id = existing_std["id"]
                    if has_domain_col:
                        await conn.execute(
                            """
                            UPDATE public.standards
                            SET title = $2, status = $3, domain = COALESCE($4, domain), indexed_at = $5
                            WHERE id = $1
                            """,
                            standard_id,
                            title,
                            status,
                            domain,
                            indexed_date,
                        )
                    else:
                        await conn.execute(
                            """
                            UPDATE public.standards
                            SET title = $2, status = $3, indexed_at = $4
                            WHERE id = $1
                            """,
                            standard_id,
                            title,
                            status,
                            indexed_date,
                        )
                else:
                    if has_domain_col:
                        created = await conn.fetchrow(
                            """
                            INSERT INTO public.standards (number, title, status, domain, indexed_at)
                            VALUES ($1, $2, $3, $4, $5)
                            RETURNING id
                            """,
                            number,
                            title,
                            status,
                            domain,
                            indexed_date,
                        )
                    else:
                        created = await conn.fetchrow(
                            """
                            INSERT INTO public.standards (number, title, status, indexed_at)
                            VALUES ($1, $2, $3, $4)
                            RETURNING id
                            """,
                            number,
                            title,
                            status,
                            indexed_date,
                        )
                    standard_id = created["id"]

                total_standards += 1
                clauses: list[dict[str, Any]] = std.get("clauses", [])
                if not clauses:
                    continue

                texts_to_embed = [
                    (
                        c.get("embedding_text")
                        or f"{number} {title} {c.get('clause_ref', '')} {c.get('topic', '')}: {c.get('clause_text', '')}"
                    ).strip()
                    for c in clauses
                ]
                vectors = await embed_texts(texts_to_embed)

                for clause, vec in zip(clauses, vectors):
                    clause_ref = clause.get("clause_ref", "").strip()
                    clause_text = clause.get("clause_text", "").strip()
                    vec_literal = _format_vector(vec, EMBEDDING_DIM)

                    existing_clause = await conn.fetchrow(
                        """
                        SELECT id
                        FROM public.standard_clauses
                        WHERE standard_id = $1 AND clause_ref = $2
                        """,
                        standard_id,
                        clause_ref,
                    )

                    if existing_clause:
                        await conn.execute(
                            """
                            UPDATE public.standard_clauses
                            SET clause_text = $2, embedding = $3::vector
                            WHERE id = $1
                            """,
                            existing_clause["id"],
                            clause_text,
                            vec_literal,
                        )
                    else:
                        await conn.execute(
                            """
                            INSERT INTO public.standard_clauses (standard_id, clause_ref, clause_text, embedding)
                            VALUES ($1, $2, $3, $4::vector)
                            """,
                            standard_id,
                            clause_ref,
                            clause_text,
                            vec_literal,
                        )
                    total_clauses += 1

                print(f"Ingested {number} ({status}) — {len(clauses)} clauses.")

        print(
            f"Done: {total_standards} standards and {total_clauses} clauses embedded ({EMBEDDING_DIM}-d)."
        )
    finally:
        await db.disconnect()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest BIS standards JSON into Supabase pgvector.")
    parser.add_argument(
        "--file",
        type=Path,
        default=Path(__file__).resolve().parent / "bis_building_works.json",
        help="Path to the standards JSON file (default: bis_building_works.json)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    try:
        asyncio.run(ingest_file(args.file))
    except Exception as exc:
        print(f"Ingestion failed: {exc}", file=sys.stderr)
        sys.exit(1)