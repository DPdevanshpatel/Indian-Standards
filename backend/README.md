# IS Recommendation Engine - Backend

AI-Powered Indian Standards Recommendation Engine for Procurement Specifications.

## Features

- Semantic search using BAAI/bge-small-en-v1.5 embeddings via FastEmbed
- Vector similarity search with Supabase pgvector
- RESTful API with FastAPI
- Document text extraction (PDF, DOCX)
- Recommendation guardrails and explainability
- Authentication with Supabase Auth
- Admin dashboard for standards management
- Performance metrics and monitoring

## Quick Start

### Prerequisites

- Python 3.11+
- Supabase account (for PostgreSQL + pgvector)
- Git

### Installation

```bash
# Clone repository
git clone <repository-url>
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env
# Edit .env with your configuration
```

### Environment Variables

Required variables in `.env`:

```env
# Supabase
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
SUPABASE_JWT_SECRET=your-jwt-secret
DATABASE_URL=postgresql://postgres:password@db.your-project.supabase.co:5432/postgres

# Application
ENVIRONMENT=development
DEBUG=true
ALLOWED_ORIGINS=http://localhost:3000
```

### Database Setup

1. Create a Supabase project
2. Enable pgvector extension in SQL editor:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
3. Run the schema migration (see `scripts/schema.sql`)
4. Seed initial standards:
   ```bash
   python scripts/seed_standards.py
   ```

### Running Locally

```bash
# Start development server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# API docs available at http://localhost:8000/docs
```

### Docker

```bash
# Build image
docker build -t is-recommendation-engine .

# Run container
docker run -p 8000:8000 --env-file .env is-recommendation-engine
```

## API Endpoints

### Health
- `GET /api/v1/health` - Health check
- `GET /api/v1/ready` - Readiness check

### Recommendations
- `POST /api/v1/recommendations/text` - Get recommendations from text
- `POST /api/v1/recommendations/document` - Get recommendations from document
- `GET /api/v1/recommendations/history` - Get user's recommendation history

### Standards
- `GET /api/v1/standards` - List standards (paginated)
- `GET /api/v1/standards/{id}` - Get standard details

### Admin (requires admin role)
- `POST /api/v1/admin/standards` - Create standard
- `PUT /api/v1/admin/standards/{id}` - Update standard
- `DELETE /api/v1/admin/standards/{id}` - Delete (withdraw) standard
- `GET /api/v1/admin/metrics` - Get system metrics

## Project Structure

```
backend/
├── app/
│   ├── main.py              # FastAPI application entry point
│   ├── core/                # Configuration, security, exceptions, logging
│   ├── api/
│   │   └── routes/          # API route handlers
│   ├── schemas/             # Pydantic models
│   ├── services/            # Business logic services
│   ├── repositories/        # Data access layer
│   └── utils/               # Utility functions
├── tests/                   # Pytest test suite
├── scripts/                 # Utility scripts
├── requirements.txt         # Python dependencies
├── Dockerfile               # Docker configuration
├── render.yaml              # Render deployment config
└── .env.example             # Environment template
```

## Deployment

### Render (Backend)

1. Connect GitHub repository to Render
2. Create Web Service
3. Set build command: `pip install -r requirements.txt`
4. Set start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Add environment variables
6. Deploy

### Vercel (Frontend)

1. Connect GitHub repository to Vercel
2. Set frontend directory as root
3. Configure build settings for static HTML
4. Add API URL as environment variable
5. Deploy

### Supabase (Database)

1. Create Supabase project
2. Enable pgvector extension
3. Run schema migrations
4. Configure RLS policies
5. Add connection details to Render

## Testing

```bash
# Run unit tests
pytest tests/

# Run with coverage
pytest --cov=app tests/

# Run load tests
locust -f tests/load_test.py
```

## Architecture

See [Project Specification](../document.txt) for detailed architecture diagrams, data flows, and design decisions.

## License

MIT License - See LICENSE file for details.