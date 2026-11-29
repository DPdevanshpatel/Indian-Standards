#!/usr/bin/env python
"""
Seed script for BIS standards from recordGemini.json with clause-level embeddings.
Ingests the comprehensive BIS standards data into the vector database.
"""
import asyncio
import json
import uuid
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

from app.services.vector_search_service import vector_search_service
from app.services.embedding_service import embedding_service
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger

settings = get_settings()
logger = get_logger(__name__)

# Load the JSON data
JSON_FILE = Path(__file__).parent.parent / "data" / "recordGemini.json"

with open(JSON_FILE, "r", encoding="utf-8") as f:
    DATA = json.load(f)

STANDARDS_DATA = DATA  # The JSON is an array directly
OK = "[OK]"
FAIL = "[FAIL]"


async def seed_standards():
    """Seed all standards with clause-level embeddings."""
    configure_logging()
    logger.info("seeding_started", count=len(STANDARDS_DATA))

    success_count = 0
    failed_count = 0

    for std in STANDARDS_DATA:
        try:
            # Prepare standard-level text for embedding
            std_text = f"{std['is_code']} {std['title']} {std.get('description', '')}"
            std_embedding = embedding_service.generate_embedding(std_text)

            # Process clauses with embeddings
            clauses = []
            for clause in std.get("clauses", []):
                # Use embedding_text if available, otherwise generate from description/topic
                clause_text = clause.get("embedding_text") or clause.get("description") or clause.get("topic", "")
                clause_embedding = embedding_service.generate_embedding(clause_text)
                clauses.append({
                    "clause_ref": clause.get("clause_ref"),
                    "topic": clause.get("topic", ""),
                    "clause_text": clause.get("description", ""),
                    "embedding_text": clause.get("embedding_text", ""),
                    "embedding": clause_embedding,
                    "keywords": clause.get("keywords", []),
                    "source_type": clause.get("source_type", ""),
                    "verified": clause.get("verified", False)
                })

            # Prepare standard data for insertion
            std_data = {
                "id": str(uuid.uuid4()),
                "is_code": std["is_code"],
                "title": std["title"],
                "description": std.get("description", ""),
                "category": std.get("category", ""),
                "technical_keywords": std.get("technical_keywords", []),
                "edition": std.get("edition", ""),
                "status": std["status"].lower(),
                "source_url": std.get("source_url", ""),
                "embedding": std_embedding,
                "clauses": clauses,
                "created_at": "now()",
                "updated_at": "now()"
            }

            result = await vector_search_service.create_standard(std_data)
            logger.info("standard_created", is_code=std["is_code"], 
                       title=std["title"][:60], clauses=len(clauses), id=result["id"])
            print(f"{OK} {std['is_code']}: {std['title'][:60]} ({len(clauses)} clauses)")
            success_count += 1

        except Exception as e:
            logger.error("standard_creation_failed", is_code=std["is_code"], error=str(e))
            print(f"{FAIL} {std['is_code']}: {e}")
            failed_count += 1

    logger.info("seeding_completed", success=success_count, failed=failed_count, total=len(STANDARDS_DATA))
    print(f"\n{'='*50}")
    print(f"Seeding completed: {success_count} succeeded, {failed_count} failed")
    print(f"{'='*50}")
    return success_count, failed_count


if __name__ == "__main__":
    asyncio.run(seed_standards())