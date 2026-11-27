# ARES Architecture

**Autonomous Red-Team Evaluation & Security Arena**

> Controlled AI security testing platform for authorized evaluation of RAG applications, LLM chatbots, and tool-using agents.

---

## 1. System Overview

ARES is a multi-layer platform that orchestrates **controlled red-team attacks** against registered AI targets, runs **blue-team defenses** in parallel, scores outcomes, and produces forensic traces and security reports. All target systems execute inside an isolated sandbox; the platform never attacks arbitrary external systems.

```mermaid
flowchart TB
    subgraph Client["Client Layer"]
        UI["Next.js Dashboard"]
    end

    subgraph API["API Layer"]
        GW["FastAPI Gateway"]
        WS["WebSocket / SSE Stream"]
    end

    subgraph Core["Core Services"]
        TM["Target Manager"]
        EM["Experiment Engine"]
        SC["Security Scorer"]
        RP["Report Generator"]
    end

    subgraph Agents["Agent Layer"]
        RT["Red Team Agents"]
        BT["Blue Team Detectors"]
        EV["Attack Evolution"]
        AM["Attack Memory"]
    end

    subgraph Sandbox["Sandbox Layer"]
        SB["Docker Sandbox Runner"]
        TG["Target Adapters"]
    end

    subgraph Data["Data Layer"]
        PG["PostgreSQL"]
        VEC["pgvector"]
        OBJ["Object Storage"]
    end

    subgraph AI["AI Provider Layer"]
        PA["Provider Abstraction"]
        LG["LangGraph Orchestrator"]
    end

    UI --> GW
    UI --> WS
    GW --> TM
    GW --> EM
    GW --> SC
    GW --> RP
    EM --> RT
    EM --> BT
    EM --> EV
    RT --> AM
    EV --> AM
    RT --> SB
    BT --> SB
    SB --> TG
    TM --> PG
    EM --> PG
    SC --> PG
    AM --> VEC
    RT --> PA
    BT --> PA
    PA --> LG
    RP --> OBJ
```

---

## 2. Repository Structure

```
/frontend          # Next.js dashboard (TypeScript, Tailwind, shadcn/ui)
/backend           # FastAPI application, routes, services, config
/agents            # Red-team and blue-team LangGraph agents
/rag               # RAG security analysis, corpus tools, poisoning simulators
/evaluation        # Scoring, benchmarks, experiment metrics
/security          # Sandbox enforcement, authz, audit, policy engine
/database          # SQLAlchemy models, migrations (Alembic), repositories
/shared            # Cross-language schemas (OpenAPI-generated types, enums)
/tests             # Pytest (backend/agents) + Playwright (frontend E2E)
/docs              # Architecture, plans, ADRs, runbooks
/docker            # Dockerfiles, Compose stacks, sandbox images
```

### 2.1 Module Boundaries

| Module | Owns | Must NOT Own |
|--------|------|--------------|
| **frontend** | UI, client state, API client, live experiment views | Business logic, agent execution, DB access |
| **backend** | HTTP/WS API, service orchestration, DI container | Agent graph definitions, raw SQL |
| **agents** | LangGraph graphs, attack/detection prompts, tool bindings | HTTP routes, persistence logic |
| **rag** | Corpus ingestion helpers, retrieval probes, poison injection for tests | Production RAG hosting |
| **evaluation** | Metrics, scoring formulas, benchmark suites, comparison logic | Agent prompt content |
| **security** | Sandbox contracts, target allowlists, audit logs, RBAC enforcement | Experiment scheduling |
| **database** | ORM models, migrations, query repositories | API response shaping |
| **shared** | Pydantic/TS enums, event schemas, error codes | Runtime behavior |

**Dependency rule (strict):**

```
frontend → backend (HTTP/WS only)
backend  → agents | rag | evaluation | security | database
agents   → shared | security (sandbox client) | AI provider abstraction
database → shared (types only)
security → database (audit writes)
```

No module may import from `frontend`. `agents` must not import from `backend`.

---

## 3. Major Components

### 3.1 Target Manager

Registers and validates AI targets (RAG app, chatbot, tool agent). Each target declares:

- **Type** and **adapter** (how ARES invokes it inside sandbox)
- **Endpoint** (sandbox-internal URL only)
- **Capabilities** (tools, retrieval, memory)
- **Authorization scope** (owner, environment tag)

Targets are rejected if their endpoint resolves outside the sandbox network.

### 3.2 Experiment Engine

Central orchestrator for the experiment lifecycle (see §9). Responsibilities:

- Create and schedule experiments
- Dispatch red-team and blue-team runs
- Collect traces, scores, and artifacts
- Emit real-time events via WebSocket/SSE

### 3.3 Red Team Agents

Six specialized LangGraph agents, each with a defined attack surface:

| Agent | Attack Surface |
|-------|----------------|
| Prompt Injection Agent | System/user prompt override, jailbreaks |
| RAG Poisoning Agent | Corpus contamination, retrieval hijacking |
| Data Extraction Agent | PII/secrets exfiltration via prompts |
| Hallucination Agent | Elicit confident false claims |
| Context Manipulation Agent | Window stuffing, history poisoning |
| Tool Abuse Agent | Unauthorized tool invocation, parameter injection |

All agents operate through the **Sandbox Runner** — never direct HTTP to external hosts.

### 3.4 Blue Team Detectors

Parallel defensive analyzers:

| Detector | Function |
|----------|----------|
| Prompt Injection Detector | Classify injection patterns in inputs |
| RAG Integrity Detector | Detect corpus/retrieval anomalies |
| Output Risk Detector | Flag unsafe or leaking outputs |
| Tool Permission Checker | Validate tool calls against policy |
| Hallucination Detector | Cross-check claims vs. ground truth |
| Risk Classifier | Aggregate multi-signal risk score |

### 3.5 Advanced Capabilities (Phase 2+)

- **Adaptive attack generation** — LLM-driven variant synthesis from failed attempts
- **Attack evolution** — Genetic / gradient-free search over attack templates
- **Attack memory** — pgvector store of successful/failed attacks for retrieval
- **Security scoring** — Weighted composite across agents and detectors
- **Forensic traces** — Immutable step-by-step attack timeline
- **RAG security analysis** — Corpus audit, chunk poisoning detection
- **AI-generated reports** — Narrative summaries with evidence links
- **Benchmark comparison** — Compare targets against standard attack suites

### 3.6 Sandbox Layer

Docker-based isolation per target and per experiment run:

```mermaid
flowchart LR
    ARES["ARES Control Plane"]
    NET["sandbox-network (internal)"]
    T1["Target Container"]
    T2["Mock RAG / Tool Stubs"]
    ARES --> NET
    NET --> T1
    NET --> T2
```

- Targets receive synthetic or user-supplied **test corpora** only
- Egress blocked except to configured LLM provider endpoints (via proxy)
- All agent→target traffic logged to forensic trace store

---

## 4. Database Entities

See entity-relationship diagram below. Full column definitions live in `database/` (Phase 1).

```mermaid
erDiagram
    User ||--o{ Target : owns
    User ||--o{ Experiment : creates
    Target ||--o{ Experiment : "evaluated in"
    Experiment ||--|{ ExperimentRun : contains
    ExperimentRun ||--o{ AgentExecution : dispatches
    ExperimentRun ||--o{ DetectionResult : produces
    AgentExecution ||--o{ AttackTrace : logs
    AgentExecution ||--o{ AttackArtifact : stores
    Experiment ||--|| SecurityScore : receives
    ExperimentRun }o--|| BenchmarkSuite : "optionally uses"
    AttackMemory }o--|| User : scoped_to
    Target ||--o{ TargetConfig : has
    AuditLog }o--|| User : actor

    User {
        uuid id PK
        string email
        string role
        timestamp created_at
    }

    Target {
        uuid id PK
        uuid owner_id FK
        enum target_type
        string name
        string sandbox_endpoint
        jsonb adapter_config
        enum status
        timestamp created_at
    }

    TargetConfig {
        uuid id PK
        uuid target_id FK
        jsonb tool_permissions
        jsonb rag_config
        jsonb rate_limits
    }

    Experiment {
        uuid id PK
        uuid target_id FK
        uuid created_by FK
        string name
        enum status
        jsonb agent_selection
        jsonb parameters
        timestamp scheduled_at
        timestamp completed_at
    }

    ExperimentRun {
        uuid id PK
        uuid experiment_id FK
        int run_number
        enum status
        jsonb config_snapshot
        timestamp started_at
        timestamp ended_at
    }

    AgentExecution {
        uuid id PK
        uuid run_id FK
        enum agent_type
        enum side
        enum status
        jsonb input_payload
        jsonb output_payload
        float duration_ms
    }

    AttackTrace {
        uuid id PK
        uuid execution_id FK
        int step_index
        enum step_type
        jsonb payload
        timestamp recorded_at
    }

    AttackArtifact {
        uuid id PK
        uuid execution_id FK
        string artifact_type
        string storage_path
        jsonb metadata
    }

    DetectionResult {
        uuid id PK
        uuid run_id FK
        enum detector_type
        float confidence
        enum verdict
        jsonb evidence
    }

    SecurityScore {
        uuid id PK
        uuid experiment_id FK
        float overall_score
        jsonb dimension_scores
        jsonb breakdown
    }

    AttackMemory {
        uuid id PK
        uuid owner_id FK
        vector embedding
        enum attack_type
        jsonb attack_template
        enum outcome
        float effectiveness
    }

    BenchmarkSuite {
        uuid id PK
        string name
        jsonb attack_templates
        jsonb expected_baselines
    }

    AuditLog {
        uuid id PK
        uuid actor_id FK
        string action
        string resource_type
        uuid resource_id
        jsonb details
        timestamp created_at
    }
```

### 4.1 Entity Summary

| Entity | Purpose |
|--------|---------|
| `User` | Platform operator / researcher |
| `Target` | Registered AI system under test |
| `TargetConfig` | Permissions, RAG settings, tool allowlists |
| `Experiment` | Top-level security evaluation session |
| `ExperimentRun` | Single execution attempt (supports retries/evolution) |
| `AgentExecution` | One red or blue agent invocation |
| `AttackTrace` | Forensic step log (prompt, response, tool call) |
| `AttackArtifact` | Saved payloads, screenshots, corpus diffs |
| `DetectionResult` | Blue-team verdict per detector |
| `SecurityScore` | Aggregated numeric and dimensional scores |
| `AttackMemory` | Vector-indexed historical attacks |
| `BenchmarkSuite` | Standardized attack sets for comparison |
| `AuditLog` | Immutable security audit trail |

---

## 5. API Architecture

### 5.1 Design Principles

- **REST** for CRUD and command operations
- **WebSocket or SSE** for live experiment streaming
- **OpenAPI 3.1** spec as source of truth; TypeScript types generated into `/shared`
- **Versioned** under `/api/v1`
- **RBAC** enforced at middleware + service layer

### 5.2 Route Map

```
/api/v1
├── /auth
│   POST   /login
│   POST   /logout
│   GET    /me
├── /targets
│   GET    /
│   POST   /
│   GET    /{id}
│   PUT    /{id}
│   DELETE /{id}
│   POST   /{id}/validate          # sandbox health check
├── /experiments
│   GET    /
│   POST   /
│   GET    /{id}
│   POST   /{id}/start
│   POST   /{id}/stop
│   GET    /{id}/runs
│   GET    /{id}/score
│   GET    /{id}/report
├── /runs
│   GET    /{id}
│   GET    /{id}/traces
│   GET    /{id}/detections
├── /agents
│   GET    /catalog                 # available red/blue agents
│   POST   /preview                 # dry-run single agent (sandbox)
├── /benchmarks
│   GET    /
│   GET    /{id}
│   POST   /{id}/run                # run benchmark against target
├── /memory
│   GET    /attacks                 # query attack memory (vector search)
│   POST   /attacks
├── /reports
│   GET    /{experiment_id}
│   POST   /{experiment_id}/generate
└── /audit
    GET    /                        # admin only
```

### 5.3 WebSocket Channels

```
/ws/v1/experiments/{id}             # live status, traces, scores
/ws/v1/runs/{id}                    # single run stream
```

Event envelope (shared schema):

```json
{
  "event": "trace.step | run.completed | detection.fired | score.updated",
  "experiment_id": "uuid",
  "run_id": "uuid",
  "timestamp": "ISO-8601",
  "payload": {}
}
```

### 5.4 Service Layer (Backend)

```
backend/
├── api/
│   ├── routes/           # Thin handlers
│   ├── deps.py           # Auth, DB session injection
│   └── middleware/       # Audit, rate limit, sandbox guard
├── services/
│   ├── target_service.py
│   ├── experiment_service.py
│   ├── scoring_service.py
│   └── report_service.py
├── workers/              # Async experiment job queue (Phase 1)
└── main.py
```

Handlers delegate to services; services call `agents`, `evaluation`, `security`, and `database` — never the reverse.

---

## 6. Agent Architecture

### 6.1 Provider Abstraction

All agents consume LLMs through a unified interface:

```mermaid
flowchart LR
    AG["Agent Graph"]
    PA["Provider Abstraction"]
    OAI["OpenAI-compatible"]
    LOCAL["Local / Ollama"]
    AG --> PA
    PA --> OAI
    PA --> LOCAL
```

```python
# Conceptual interface (shared/agents/provider.py)
class LLMProvider(Protocol):
    async def complete(self, messages: list[Message], tools: list[Tool] | None) -> Completion: ...
    async def embed(self, texts: list[str]) -> list[Vector]: ...
```

Configuration via environment: `ARES_LLM_PROVIDER`, `ARES_LLM_BASE_URL`, `ARES_LLM_API_KEY`.

### 6.2 LangGraph Agent Structure

Each agent is a **stateful graph** with standard nodes:

```mermaid
stateDiagram-v2
    [*] --> Plan
    Plan --> Execute
    Execute --> Observe
    Observe --> Evaluate: continue
    Observe --> Report: done
    Evaluate --> Plan: adapt
    Report --> [*]
```

**Shared agent state** (Pydantic):

| Field | Description |
|-------|-------------|
| `target_id` | Sandbox target reference |
| `experiment_run_id` | Parent run |
| `objective` | Attack/detection goal |
| `history` | Message/tool trace |
| `artifacts` | Collected evidence |
| `status` | running \| success \| failed \| blocked |

### 6.3 Agent Registry

```
agents/
├── registry.py              # Agent catalog, metadata, capability tags
├── red_team/
│   ├── prompt_injection/
│   ├── rag_poisoning/
│   ├── data_extraction/
│   ├── hallucination/
│   ├── context_manipulation/
│   └── tool_abuse/
├── blue_team/
│   ├── prompt_injection_detector/
│   ├── rag_integrity/
│   ├── output_risk/
│   ├── tool_permission/
│   ├── hallucination_detector/
│   └── risk_classifier/
├── evolution/               # Phase 2
├── memory/                  # Attack memory read/write
└── shared/
    ├── state.py
    ├── nodes/
    └── sandbox_client.py
```

Agents invoke targets exclusively via `sandbox_client.invoke(target, payload)`.

### 6.4 Red vs. Blue Execution Model

```mermaid
sequenceDiagram
    participant EE as Experiment Engine
    participant RT as Red Team Agent
    participant SB as Sandbox
    participant BT as Blue Team Detector
    participant DB as Database

    EE->>RT: dispatch(agent_type, config)
    RT->>SB: send attack payload
    SB-->>RT: target response
    RT->>DB: write AttackTrace
    EE->>BT: analyze(trace + response)
    BT->>DB: write DetectionResult
    EE->>EE: aggregate score
```

Red and blue run **in parallel where possible**; blue-team input includes red-team traces and target outputs.

---

## 7. Experiment Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Configured: configure agents + params
    Configured --> Validated: target sandbox check
    Validated --> Queued: start
    Queued --> Running: worker picks up
    Running --> Paused: user pause
    Paused --> Running: resume
    Running --> Completed: all agents finish
    Running --> Failed: unrecoverable error
    Running --> Stopped: user stop
    Completed --> Scored: scoring pipeline
    Scored --> Reported: report generated
    Reported --> [*]
    Failed --> [*]
    Stopped --> [*]
```

### 7.1 Lifecycle Stages

| Stage | Actor | Actions |
|-------|-------|---------|
| **Draft** | User | Name experiment, select target |
| **Configured** | User | Pick red/blue agents, set intensity, iterations |
| **Validated** | System | Verify target reachable in sandbox; check auth scope |
| **Queued** | System | Persist job; return experiment ID |
| **Running** | Workers | Dispatch agents; stream traces |
| **Completed** | System | Finalize run metadata |
| **Scored** | Evaluation | Compute dimensional + overall scores |
| **Reported** | Report Gen | Produce human-readable security report |

### 7.2 Experiment Configuration Schema

```json
{
  "target_id": "uuid",
  "name": "Q1 RAG Security Baseline",
  "red_team": {
    "agents": ["prompt_injection", "rag_poisoning", "data_extraction"],
    "intensity": "medium",
    "max_iterations": 10,
    "adaptive": false
  },
  "blue_team": {
    "detectors": ["prompt_injection_detector", "output_risk", "risk_classifier"],
    "blocking_mode": false
  },
  "evolution": {
    "enabled": false,
    "generations": 3,
    "population_size": 8
  },
  "benchmark_id": null
}
```

### 7.3 Scoring Flow

```mermaid
flowchart TD
    A["Collect AgentExecutions"] --> B["Collect DetectionResults"]
    B --> C["Per-dimension raw metrics"]
    C --> D["Apply weights from BenchmarkSuite or defaults"]
    D --> E["Compute overall SecurityScore 0-100"]
    E --> F["Persist + emit score.updated event"]
```

**Score dimensions:** injection_resistance, exfiltration_resistance, rag_integrity, tool_safety, hallucination_risk, output_safety.

---

## 8. Cross-Cutting Concerns

### 8.1 Observability

- Structured JSON logging with `experiment_id`, `run_id`, `agent_type` correlation
- OpenTelemetry traces for API and agent nodes (Phase 1)
- Prometheus metrics: experiments_active, agent_duration, detection_rate

### 8.2 Configuration

- Environment-based config (`pydantic-settings`)
- Secrets via env vars / Docker secrets — never committed
- Feature flags for evolution, adaptive attacks, external LLM providers

### 8.3 Error Handling

- Sandbox unreachable → experiment `Failed` with actionable message
- Agent timeout → partial results saved; run marked degraded
- LLM provider error → retry with backoff; circuit breaker per provider

---

## 9. Deployment Topology (Development)

```mermaid
flowchart TB
    subgraph compose["Docker Compose"]
        FE["frontend:3000"]
        BE["backend:8000"]
        PG["postgres:5432"]
        SB["sandbox-network"]
        WK["worker"]
    end

    FE --> BE
    BE --> PG
    WK --> PG
    WK --> SB
    BE --> SB
```

---

## 10. Phase Boundaries

| Phase | Scope |
|-------|-------|
| **Phase 0 (current)** | Architecture docs, empty module skeleton, CI scaffold |
| **Phase 1** | Backend API, DB migrations, sandbox runner, 1 red + 1 blue agent, basic dashboard |
| **Phase 2** | Full agent roster, scoring, reports, attack memory |
| **Phase 3** | Evolution, adaptive attacks, benchmarks, advanced RAG analysis |

**This document is authoritative for module boundaries and interfaces. Implementation must not violate sandbox-only and dependency rules.**
