# ARES

**Autonomous Red-Team Evaluation & Security Arena**

A controlled AI security testing platform for authorized evaluation of RAG applications, LLM chatbots, and tool-using agents inside isolated sandboxes.

> **Authorized use only.** All targets must run inside the ARES sandbox environment.

---

## Current Status

**Phase 1 & Phase 3 (RAG Security Engine) — Implemented**

- **Backend Architecture**: FastAPI application with structured JSON logging (`structlog`), health check endpoints, CORS middleware, and automated DB initialization.
- **Database & Schema (SQLAlchemy 2.0 + pgvector)**: Complete PostgreSQL schema supporting users/RBAC, target registration, red/blue team experiment execution, forensic attack traces, attack memory vectors, and RAG document security.
- **RAG Knowledge Base & Security Engine**: Document ingestion (PDF, TXT, MD, JSON), boundary-aware text chunking, 1536-dim OpenAI vector embeddings with deterministic SHA-256 fallback generator, hybrid vector + keyword retrieval (Reciprocal Rank Fusion k=60), document trust level scoring, and retrieval audit logging.
- **Next.js Frontend Dashboard**: Interactive command center with dark-mode glassmorphism UI, RAG document ingestion interface, document index registry, interactive sample document seeding, hybrid search sandbox, context trust score visualizers, and raw LLM context payload viewer.
- **Testing & Tooling**: Pytest test suite with async ASGI test client (`pytest-asyncio` + `httpx`).

---

## Key Features & Accomplishments

### 1. Database Schema & Vector Storage (`database/models.py`)
- **User & Target Management**: Role-based access control (`UserRole`: `ADMIN`, `RESEARCHER`), sandbox target endpoints (`Target`, `TargetConfig`), tool permissions, rate limits, and target RAG configurations.
- **Experiment Execution Hierarchy**: `Experiment`, `ExperimentRun`, `AgentExecution`, `AttackTrace`, `AttackArtifact`, `AttackMemory` supporting full step-by-step forensic logging of red-team attacks (`AgentType`: prompt injection, RAG poisoning, data extraction, hallucination, context manipulation, tool abuse).
- **Blue Team Security Detectors**: Storage for detection results (`DetectionResult`, `DetectorType`, `Verdict`) and security score breakdowns (`SecurityScore`).
- **RAG Document Models**: `Document`, `DocumentChunk`, `DocumentEmbedding` (1536-dim vector via `pgvector`), `DocumentTrustLevel` (`TRUSTED`, `UNTRUSTED`, `UNKNOWN`), and `RetrievalEvent` audit logs.

### 2. RAG Knowledge Base & Security Engine (`backend/services/rag_services.py`)
- **Multi-Format Ingestion**: Automatic parsing for PDF (`pypdf`), TXT, Markdown, and JSON files with metadata extraction (page count, parsed timestamp, file size).
- **Recursive Word-Boundary Chunking**: Splits text into 500-character chunks (50-character overlap) respecting word boundaries to prevent truncation of words.
- **Vector Embeddings & Fallback**: Integrates with OpenAI `text-embedding-3-small` (1536-dim). Automatically generates deterministic SHA-256 unit vectors when offline or without an API key.
- **Hybrid Retrieval System**: Blends pgvector cosine similarity (`1 - cosine_distance`) with TF-IDF style keyword matching (`ILIKE`). Combines rank scores using Reciprocal Rank Fusion (RRF, k=60).
- **Trust Scoring (`TrustScorer`)**: Assigns trust metrics based on document trust levels (`TRUSTED`: 1.0, `UNKNOWN`: 0.5, `UNTRUSTED`: 0.0) and evaluates aggregate context security (`SECURE CONTEXT` vs `COMPROMISED SOURCE`).
- **Retrieval Audit Service**: Persists query terms, retrieved document IDs, similarity scores, and trust scores into PostgreSQL `retrieval_events`.

### 3. Knowledge Base REST APIs (`backend/api/routes/knowledge_base.py`)
- `POST /api/v1/knowledge-base/documents`: Create documents via file upload (`multipart/form-data`) or raw JSON.
- `GET /api/v1/knowledge-base/documents`: List ingested documents with chunk counts and trust badges.
- `GET /api/v1/knowledge-base/documents/{id}`: Detailed document view with ordered chunks.
- `DELETE /api/v1/knowledge-base/documents/{id}`: Cascading deletion of document, chunks, and embeddings.
- `POST /api/v1/knowledge-base/search`: Execute hybrid search, compute trust scores, generate prompt context, and log retrieval audit events.

### 4. Interactive Frontend Dashboard (`frontend/app/knowledge-base/page.tsx`)
- **Document Ingestion Form**: File upload drop zone with file format validation and trust level selection (`TRUSTED`, `UNTRUSTED`, `UNKNOWN`).
- **Sample Seeding**: One-click seeding of pre-packaged test documents (Sandbox Safety Policy, Malicious Jailbreak Wiki, ARES Standard Config).
- **Document Registry**: Live list of active vector store documents with chunk counters, file-type indicators, trust badges, and deletion actions.
- **Hybrid Search Sandbox**: Interactive query testing interface showing vector similarity scores, keyword match rank, trust score evaluation, and assembled prompt context payloads.

---

## Quick Start

### Prerequisites

- **Docker Desktop** (for PostgreSQL + pgvector)
- **Node.js 20+** (for frontend development)
- **Python 3.12+** (for backend development)

### Run with Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

| Service          | URL                                  |
|------------------|--------------------------------------|
| **Frontend**     | http://localhost:3000                |
| **Knowledge Base**| http://localhost:3000/knowledge-base|
| **Backend API**  | http://localhost:8000                |
| **Health Check** | http://localhost:8000/health         |
| **API Health**   | http://localhost:8000/api/v1/health  |
| **Postgres DB**  | localhost:5432                       |

---

## Local Development Setup

### 1. Database Setup (Docker)

```bash
docker compose up -d postgres
```

### 2. Backend Setup

```bash
# Create virtual environment and install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

# Run backend dev server
export DATABASE_URL=postgresql+asyncpg://ares:ares@localhost:5432/ares
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

### 4. Running Tests

```bash
.venv/bin/pytest -v
```

---

## Repository Structure

```
.
├── backend/                  # FastAPI backend server
│   ├── api/
│   │   ├── routes/           # Health & Knowledge Base endpoints
│   │   └── deps.py           # Dependency injection helpers
│   ├── services/
│   │   └── rag_services.py   # Ingestion, Chunking, Embedding, VectorStore, HybridRetriever, TrustScorer
│   ├── config.py             # App environment settings
│   ├── main.py               # FastAPI application entry point
│   └── requirements.txt      # Python dependencies
├── database/                 # Database layer
│   ├── models.py             # SQLAlchemy models (User, Target, Experiment, AttackTrace, Document, etc.)
│   ├── session.py            # Async engine & session setup
│   └── config.py             # DB connection settings
├── docker/                   # Docker scripts & init SQL
│   └── init.sql              # Enable pgvector extension
├── docker-compose.yml        # Docker service orchestration
├── frontend/                 # Next.js frontend application
│   ├── app/                  # App Router pages (knowledge-base, arena, targets, experiments, etc.)
│   ├── components/           # UI components, layout, system status
│   └── lib/                  # Utility functions & API helpers
├── shared/                   # Shared schemas & enums
│   └── enums.py              # UserRole, DocumentTrustLevel, TargetType, AgentType, DetectorType, Verdict
├── tests/                    # Backend test suite
│   ├── backend/
│   │   └── test_health.py    # Health API tests
│   └── conftest.py           # Pytest root configuration
├── pytest.ini                # Pytest configuration
└── docs/                     # Architecture & design documentation
```

---

## Documentation

| Document | Description |
|----------|-------------|
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design & modular architecture |
| [PROJECT_PLAN.md](docs/PROJECT_PLAN.md) | Phased roadmap & implementation strategy |
| [TECH_STACK.md](docs/TECH_STACK.md) | Core technologies, frameworks & libraries |
| [SECURITY_MODEL.md](docs/SECURITY_MODEL.md) | Threat model, sandbox policies & isolation |
