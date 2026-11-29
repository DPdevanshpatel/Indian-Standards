"""Script to seed initial Indian Standards data."""
import asyncio, uuid
from app.services.vector_search_service import vector_search_service
from app.services.embedding_service import embedding_service
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger

settings = get_settings()
logger = get_logger(__name__)

INITIAL_STANDARDS = [
    {"is_code": "IS 8112", "title": "43 Grade Ordinary Portland Cement - Specification", "description": "This standard specifies the requirements for 43 grade ordinary Portland cement used in general construction work.", "category": "Cement", "technical_keywords": ["cement", "opc", "43 grade", "ordinary portland cement", "construction"], "edition": "2013", "status": "active", "source_url": "https://www.bis.gov.in/"},
    {"is_code": "IS 269", "title": "Ordinary Portland Cement, 33 Grade - Specification", "description": "This standard covers the requirements for 33 grade ordinary Portland cement.", "category": "Cement", "technical_keywords": ["cement", "opc", "33 grade", "ordinary portland cement"], "edition": "2015", "status": "active", "source_url": "https://www.bis.gov.in/"},
    {"is_code": "IS 1489", "title": "Portland Pozzolana Cement - Specification (Part 1: Fly Ash Based)", "description": "This standard specifies requirements for Portland pozzolana cement made with fly ash.", "category": "Cement", "technical_keywords": ["cement", "ppc", "portland pozzolana", "fly ash", "pozzolana"], "edition": "2015", "status": "active", "source_url": "https://www.bis.gov.in/"},
    {"is_code": "IS 456", "title": "Plain and Reinforced Concrete - Code of Practice", "description": "Code of practice for plain and reinforced concrete construction.", "category": "Concrete", "technical_keywords": ["concrete", "reinforced concrete", "rcc", "plain concrete", "construction", "code of practice"], "edition": "2000", "status": "active", "source_url": "https://www.bis.gov.in/"},
    {"is_code": "IS 1786", "title": "High Strength Deformed Steel Bars and Wires for Concrete Reinforcement - Specification", "description": "Specification for high strength deformed steel bars and wires for concrete reinforcement.", "category": "Steel", "technical_keywords": ["steel", "reinforcement", "rebar", "deformed bars", "high strength", "tmt"], "edition": "2008", "status": "active", "source_url": "https://www.bis.gov.in/"},
]

async def seed_standards():
    configure_logging()
    logger.info("seeding_started", count=len(INITIAL_STANDARDS))
    texts = [f"{std['is_code']} {std['title']} {std['description']} {' '.join(std['technical_keywords'])}" for std in INITIAL_STANDARDS]
    logger.info("generating_embeddings", count=len(texts))
    embeddings = embedding_service.generate_embeddings_batch(texts)
    for i, std in enumerate(INITIAL_STANDARDS):
        std_data = std.copy()
        std_data["id"] = str(uuid.uuid4())
        std_data["embedding"] = embeddings[i]
        std_data["created_at"] = "now()"
        std_data["updated_at"] = "now()"
        try:
            result = await vector_search_service.create_standard(std_data)
            logger.info("standard_created", is_code=std["is_code"], id=result["id"])
        except Exception as e:
            logger.error("standard_creation_failed", is_code=std["is_code"], error=str(e))
    logger.info("seeding_completed")

if __name__ == "__main__":
    asyncio.run(seed_standards())