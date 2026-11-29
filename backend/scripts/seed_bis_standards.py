#!/usr/bin/env python
"""
Seed script for BIS Building & Civil Works standards with clause-level embeddings.
Ingests the JSON data into the vector database with 768-dim embeddings.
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
JSON_FILE = Path(__file__).parent.parent / "data" / "bis_building_works.json"

with open(JSON_FILE, "r", encoding="utf-8") as f:
    DATA = json.load(f)

STANDARDS_DATA = DATA["standards"]
EMBEDDING_MODEL = DATA["embedding_model"]
EMBEDDING_DIMENSION = DATA["embedding_dimension"]

OK = "[OK]"
FAIL = "[FAIL]"


async def seed_standards():
    """Seed all standards with clause-level embeddings."""
    configure_logging()
    logger.info("seeding_started", count=len(DATA["standards"]))

    success_count = 0
    failed_count = 0

    for std in DATA["standards"]:
        try:
            # Prepare standard-level text for embedding
            std_text = f"{std['number']} {std['title']} {std.get('description', '')}"
            std_embedding = embedding_service.generate_embedding(std_text)

            # Process clauses with embeddings
            clauses = []
            for clause in std.get("clauses", []):
                clause_embedding = embedding_service.generate_embedding(clause["embedding_text"])
                clauses.append({
                    "clause_ref": clause["clause_ref"],
                    "topic": clause["topic"],
                    "clause_text": clause["clause_text"],
                    "embedding_text": clause["embedding_text"],
                    "embedding": clause_embedding
                })

            # Prepare standard data for insertion
            std_data = {
                "id": str(uuid.uuid4()),
                "is_code": std["number"],
                "title": std["title"],
                "description": std.get("description", ""),
                "category": std.get("domain", "Building and Civil Works"),
                "technical_keywords": [],  # Could extract from clauses
                "edition": std.get("year", "").split(":")[-1] if ":" in std["number"] else "",
                "status": std["status"].lower(),
                "source_url": f"https://www.bis.gov.in/standard/{std['number'].replace(' ', '-')}/",
                "embedding": std_embedding,
                "clauses": clauses,
                "created_at": "now()",
                "updated_at": "now()"
            }

            result = await vector_search_service.create_standard(std_data)
            logger.info("standard_created", is_code=std["number"], 
                       title=std["title"][:50], clauses=len(clauses), id=result["id"])
            print(f"{OK} {std['number']}: {std['title'][:60]} ({len(clauses)} clauses)")
            success_count += 1

        except Exception as e:
            logger.error("standard_creation_failed", is_code=std["number"], error=str(e))
            print(f"{FAIL} {std['number']}: {e}")
            failed_count += 1

    logger.info("seeding_completed", success=success_count, failed=failed_count, total=len(DATA["standards"]))
    print(f"\n{'='*50}")
    print(f"Seeding completed: {success_count} succeeded, {failed_count} failed")
    print(f"{'='*50}")
    return success_count, failed_count


if __name__ == "__main__":
    asyncio.run(seed_standards())