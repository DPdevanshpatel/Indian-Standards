# IS Standards Recommendation Engine

A semantic search system for Indian Standards (IS/BIS) that helps engineers find relevant construction standards based on natural language queries.

## Features

- **Semantic Search**: Vector-based similarity search using BGE embeddings
- **Hybrid Search**: Combines vector + keyword search with RRF fusion
- **Query Expansion**: Technical synonyms for construction materials (cement, steel, concrete, etc.)
- **Guardrails**: Confidence thresholds, ambiguity detection, no-match handling
- **Clause-level Retrieval**: Find specific clauses within standards
- **FastAPI Backend** + **Vanilla JS Frontend**

## Quick Start

### Prerequisites
- Python 3.10+
- PostgreSQL with pgvector extension (or Supabase)
- Node.js (optional, for frontend development)

### Backend Setup

```bash
cd backend

# 1. Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env with your database credentials

# 4. Run database migrations
python scripts/schema.sql  # Or run via psql/Supabase dashboard

# 5. Seed standards data
python scripts/seed_standards.py

# 6. Start server
uvicorn app.main:app --reload --port 8000
```

### Frontend Setup

```bash
cd frontend
# Serve with any static server:
python -m http.server 3000
# Or use VS Code Live Server extension
```

Open http://localhost:3000 (or your frontend port)

## Project Structure

```
devans/
├── backend/
│   ├── app/
│   │   ├── api/routes/        # API endpoints
│   │   ├── core/              # Config, security, exceptions
│   │   ├── repositories/      # Database access
│   │   ├── schemas/           # Pydantic models
│   │   └── services/          # Business logic
│   │       ├── embedding_service.py
│   │       ├── search_pipeline.py
│   │       └── vector_search_service.py
│   ├── scripts/
│   │   ├── schema.sql         # Database schema
│   │   ├── seed_standards.py  # Seed IS standards
│   │   └── seed_bis_standards.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── index.html             # Login/Register
│   ├── dashboard.html         # Main search interface
│   ├── admin.html             # Admin panel
│   ├── css/
│   └── js/
└── README.md
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Service role key (admin) |
| `SUPABASE_ANON_KEY` | Anon key (client) |
| `SECRET_KEY` | JWT signing secret |
| `EMBEDDING_MODEL` | FastEmbed model (default: BAAI/bge-base-en-v1.5) |

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register` | Register user |
| POST | `/api/auth/login` | Login (returns JWT) |
| POST | `/api/recommendations` | Search standards |
| GET | `/api/standards` | List standards |
| GET | `/api/standards/{id}` | Get standard details |
| GET | `/api/history` | User search history |

## Search Examples

```
"OPC 53 grade cement for concrete"
"TMT steel Fe 500 reinforcement"
"M25 concrete mix design"
"superplasticizer admixture dosage"
"fly ash concrete mix proportion"
```

## Tech Stack

- **Backend**: FastAPI, Python 3.10+
- **Vector Search**: pgvector (PostgreSQL) via Supabase
- **Embeddings**: FastEmbed (BAAI/bge-base-en-v1.5)
- **Auth**: JWT with bcrypt
- **Frontend**: Vanilla JS, HTML5, CSS3

## License

MIT
