# ARES Technology Stack

**Autonomous Red-Team Evaluation & Security Arena**

This document records technology choices, version targets, and rationale. All implementation must align with these decisions unless superseded by an ADR.

---

## 1. Stack Overview

```mermaid
flowchart TB
    subgraph Presentation
        NEXT["Next.js 15"]
        TS["TypeScript 5"]
        TW["Tailwind CSS 4"]
        SH["shadcn/ui"]
        RC["Recharts"]
    end

    subgraph Application
        FA["FastAPI"]
        PY["Python 3.12"]
        PD["Pydantic v2"]
        SA["SQLAlchemy 2.0"]
    end

    subgraph Data
        PG["PostgreSQL 16"]
        PV["pgvector"]
        AL["Alembic"]
    end

    subgraph AI
        LG["LangGraph"]
        LC["LangChain Core"]
        OAI["OpenAI-compatible API"]
    end

    subgraph Infra
        DK["Docker"]
        DC["Docker Compose"]
    end

    subgraph Testing
        PT["Pytest"]
        PW["Playwright"]
    end

    NEXT --> FA
    FA --> SA
    SA --> PG
    PG --> PV
    FA --> LG
    LG --> OAI
    FA --> DK
```

---

## 2. Frontend

| Technology | Version Target | Purpose |
|------------|----------------|---------|
| **Next.js** | 15.x (App Router) | SSR dashboard, API route proxies optional |
| **TypeScript** | 5.x | Type safety; types generated from OpenAPI |
| **Tailwind CSS** | 4.x | Utility-first styling |
| **shadcn/ui** | latest | Accessible component primitives (Radix-based) |
| **Recharts** | 2.x | Experiment metrics, score charts, benchmark comparisons |
| **TanStack Query** | 5.x | Server state, caching, WS invalidation |
| **Zod** | 3.x | Client-side form validation |

### Frontend Structure

```
frontend/
├── app/                    # App Router pages
│   ├── (auth)/
│   ├── dashboard/
│   ├── targets/
│   ├── experiments/
│   └── reports/
├── components/
│   ├── ui/                 # shadcn components
│   ├── experiments/        # Trace timeline, live status
│   └── charts/             # Recharts wrappers
├── lib/
│   ├── api-client.ts       # Typed fetch wrapper
│   └── ws-client.ts        # WebSocket hook
├── types/                  # Generated from OpenAPI
└── package.json
```

### Rationale

- **Next.js App Router** — Server components for static shell; client components for live experiment streams
- **shadcn/ui** — Copy-in components, full control, no heavy UI framework lock-in
- **Recharts** — Sufficient for security score visualizations without D3 complexity

---

## 3. Backend

| Technology | Version Target | Purpose |
|------------|----------------|---------|
| **Python** | 3.12 | Runtime |
| **FastAPI** | 0.115+ | Async HTTP API, OpenAPI generation |
| **Pydantic** | v2 | Request/response models, settings |
| **SQLAlchemy** | 2.0 | ORM, async sessions |
| **Alembic** | 1.13+ | Database migrations |
| **uvicorn** | 0.30+ | ASGI server |
| **httpx** | 0.27+ | Async HTTP to sandbox targets |
| **python-jose** | 3.x | JWT handling |
| **structlog** | 24.x | Structured logging |

### Backend Structure

```
backend/
├── api/
│   ├── routes/
│   ├── middleware/
│   └── deps.py
├── services/
├── workers/
├── config.py
└── main.py
```

### Rationale

- **FastAPI** — Native async, automatic OpenAPI, Pydantic integration
- **SQLAlchemy 2.0** — Modern mapped column syntax, async support
- **structlog** — JSON logs with correlation IDs for forensic debugging

---

## 4. Database

| Technology | Version Target | Purpose |
|------------|----------------|---------|
| **PostgreSQL** | 16 | Primary relational store |
| **pgvector** | 0.7+ | Attack memory embeddings |
| **Alembic** | — | Schema migrations |

### Key Configuration

```yaml
# docker-compose snippet (conceptual)
postgres:
  image: pgvector/pgvector:pg16
  environment:
    POSTGRES_DB: ares
    POSTGRES_USER: ares
  volumes:
    - pgdata:/var/lib/postgresql/data
```

### Indexing Strategy

| Table | Index |
|-------|-------|
| `attack_memory` | HNSW on `embedding` (cosine) |
| `attack_trace` | `(execution_id, step_index)` |
| `experiment` | `(target_id, status)` |
| `audit_log` | `(created_at DESC)` |

### Rationale

- **PostgreSQL** — ACID, JSONB for flexible agent payloads, mature ecosystem
- **pgvector** — Avoid separate vector DB; attack memory co-located with experiment data

---

## 5. AI / Agents

| Technology | Version Target | Purpose |
|------------|----------------|---------|
| **LangGraph** | 0.2+ | Stateful agent graphs, checkpointing |
| **LangChain Core** | 0.3+ | Message abstractions, tool interfaces |
| **OpenAI SDK** | 1.x | Default provider client |
| **tiktoken** | — | Token counting for budgets |

### Provider Abstraction

```
shared/
└── ai/
    ├── provider.py         # Protocol + factory
    ├── openai_compat.py    # OpenAI-compatible endpoint
    └── config.py           # Provider selection
```

**Supported providers (via OpenAI-compatible interface):**

- OpenAI
- Azure OpenAI
- Local: Ollama, vLLM, LiteLLM proxy

Environment variables:

```bash
ARES_LLM_PROVIDER=openai_compat
ARES_LLM_BASE_URL=https://api.openai.com/v1
ARES_LLM_API_KEY=sk-...
ARES_LLM_MODEL=gpt-4o
ARES_EMBEDDING_MODEL=text-embedding-3-small
```

### Rationale

- **LangGraph** — Explicit graph control for multi-step attacks; checkpointing for long runs
- **OpenAI-compatible interface** — Maximum provider flexibility without vendor lock-in

---

## 6. Infrastructure

| Technology | Purpose |
|------------|---------|
| **Docker** | Container runtime |
| **Docker Compose** | Local dev orchestration |
| **Multi-stage builds** | Slim production images |

### Compose Services (Target State)

| Service | Image / Build | Port |
|---------|---------------|------|
| `frontend` | `./frontend` | 3000 |
| `backend` | `./backend` | 8000 |
| `worker` | `./backend` (worker cmd) | — |
| `postgres` | `pgvector/pgvector:pg16` | 5432 |
| `sandbox-proxy` | `./docker/sandbox-proxy` | — |

### Sandbox Network

- Internal bridge: `ares-sandbox`
- Backend/worker attached for target invocation
- No direct internet for target containers
- LLM egress via dedicated `llm-proxy` with allowlist

---

## 7. Testing

| Tool | Scope |
|------|-------|
| **Pytest** | Backend unit + integration |
| **pytest-asyncio** | Async FastAPI tests |
| **pytest-cov** | Coverage reporting |
| **factory-boy** | Test data factories |
| **Playwright** | Frontend E2E |
| **Testcontainers** | PostgreSQL in CI (optional) |

### Test Layout

```
tests/
├── backend/
│   ├── unit/
│   ├── integration/
│   └── conftest.py
├── agents/
│   ├── red_team/
│   └── blue_team/
└── e2e/
    └── playwright/
```

### CI Pipeline (Target)

```mermaid
flowchart LR
    L["Lint"] --> T["Type Check"]
    T --> U["Unit Tests"]
    U --> I["Integration Tests"]
    I --> E["E2E (Playwright)"]
    E --> B["Build Images"]
```

Tools: **ruff** (Python lint/format), **mypy** (Python types), **eslint** (TS), **pre-commit** hooks.

---

## 8. Shared Code Strategy

| Approach | Detail |
|----------|--------|
| **OpenAPI → TypeScript** | `openapi-typescript` codegen on build |
| **Pydantic → JSON Schema** | Exported for documentation |
| **Enums** | Defined in Python; mirrored in generated TS |

```
shared/
├── schemas/               # JSON Schema exports
├── enums.py               # Python enums (source of truth)
└── events.py              # WebSocket event schemas
```

No shared runtime between Python and TypeScript — contract-only sharing.

---

## 9. Security Tooling

| Tool | Purpose |
|------|---------|
| **gitleaks** | Secret scanning |
| **trivy** | Container vulnerability scan |
| **bandit** | Python security lint |
| **npm audit** | Frontend dependency audit |

---

## 10. Development Environment

### Prerequisites

- Docker Desktop 4.x+
- Node.js 20 LTS
- Python 3.12 (pyenv or uv)
- uv or pip for Python deps

### Local Startup (Phase 1 Target)

```bash
# Infrastructure
docker compose up -d postgres

# Backend
cd backend && uv sync && uvicorn main:app --reload

# Worker
cd backend && python -m workers.experiment_worker

# Frontend
cd frontend && npm install && npm run dev
```

### Environment Files

```
.env.example          # Committed template
.env                  # Local secrets (gitignored)
```

---

## 11. Version Pinning Policy

- **Pin major.minor** in production Docker images
- **Lock files** required: `uv.lock` or `poetry.lock`, `package-lock.json`
- **Dependabot** weekly for security patches
- Breaking upgrades require ADR

---

## 12. Alternatives Considered

| Decision | Alternative | Why Not |
|----------|-------------|---------|
| FastAPI | Django | Heavier; async agent workloads fit FastAPI better |
| PostgreSQL + pgvector | Pinecone/Weaviate | Operational simplicity; attack memory scale fits PG |
| LangGraph | Raw OpenAI calls | Multi-step attacks need stateful orchestration |
| Next.js | Vite + React SPA | SSR + routing conventions reduce boilerplate |
| Docker Compose | Kubernetes | Local-first; K8s deferred to production deployment ADR |

---

## 13. Tech Debt Allowances (Phase 1)

Acceptable shortcuts in MVP (must be resolved by Phase 2):

- In-process worker instead of Celery/Redis queue
- Session JWT without refresh token rotation
- File-based artifact storage instead of S3
- Single sandbox network (no per-tenant isolation)

Each shortcut must have a tracking issue and ADR reference.
