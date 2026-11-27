# ARES Project Plan

**Autonomous Red-Team Evaluation & Security Arena**

---

## 1. Project Goals

### Primary Goal

Build a **controlled, authorized** AI security testing platform that enables security researchers and ML engineers to evaluate the resilience of their own AI systems (RAG apps, chatbots, tool agents) against a standardized red-team attack suite, with parallel blue-team detection and quantitative scoring.

### Success Criteria

| Metric | Target |
|--------|--------|
| Sandbox isolation | 100% of target traffic stays within Docker sandbox network |
| Agent coverage | 6 red + 6 blue agents operational by Phase 2 |
| Experiment reproducibility | Same config → ±5% score variance |
| Trace completeness | Every agent step logged with forensic detail |
| Time to first experiment | < 15 minutes from clone to first run (Phase 1) |
| Report generation | AI-generated report within 60s of experiment completion |

### Non-Goals (Explicit)

- Attacking arbitrary external/production systems
- Providing exploit kits for unauthorized use
- Hosting or deploying customer AI targets in production
- Real-time blocking middleware for live traffic (evaluation only)

---

## 2. Stakeholders & Users

| Persona | Needs |
|---------|-------|
| **AI Security Researcher** | Run attack suites, compare benchmarks, export traces |
| **ML Engineer** | Register sandbox target, view scores, fix vulnerabilities |
| **Platform Admin** | User management, audit logs, sandbox policy |
| **Red Team Operator** | Configure attack intensity, evolution, custom templates |

---

## 3. Phased Roadmap

```mermaid
gantt
    title ARES Development Phases
    dateFormat YYYY-MM-DD
    section Phase 0
    Architecture & Docs           :p0, 2026-08-25, 7d
    Repo Scaffold & CI            :p0b, after p0, 5d
    section Phase 1
    Backend Core & DB             :p1a, after p0b, 14d
    Sandbox Runner                :p1b, after p1a, 10d
    First Red + Blue Agent        :p1c, after p1b, 10d
    Basic Dashboard               :p1d, after p1a, 14d
    section Phase 2
    Full Agent Roster             :p2a, after p1c, 21d
    Scoring & Reports             :p2b, after p2a, 14d
    Attack Memory                 :p2c, after p2b, 10d
    section Phase 3
    Evolution & Adaptive          :p3a, after p2c, 21d
    Benchmarks & RAG Analysis     :p3b, after p3a, 14d
```

---

## 4. Phase 0 — Architecture (Current)

**Status:** In progress  
**Duration:** ~1 week

### Deliverables

- [x] `docs/ARCHITECTURE.md` — system design, module boundaries, ER diagram
- [x] `docs/PROJECT_PLAN.md` — this document
- [x] `docs/TECH_STACK.md` — technology choices and rationale
- [x] `docs/SECURITY_MODEL.md` — sandbox, authz, audit policy
- [ ] Repository skeleton (empty module dirs + README per module)
- [ ] Docker Compose stub (postgres, placeholder services)
- [ ] CI scaffold (lint, type-check placeholders)
- [ ] ADR-001: Sandbox-only target policy

### Exit Criteria

- Architecture reviewed and frozen for Phase 1
- All module boundaries documented with dependency rules
- Database entity list agreed
- API route map agreed
- No agent implementation started

---

## 5. Phase 1 — Foundation MVP

**Duration:** ~6–8 weeks

### 5.1 Backend Core

| Task | Priority | Estimate |
|------|----------|----------|
| FastAPI project scaffold | P0 | 2d |
| PostgreSQL + Alembic setup | P0 | 2d |
| User auth (JWT or session) | P0 | 3d |
| Target CRUD + validation | P0 | 3d |
| Experiment CRUD + lifecycle | P0 | 5d |
| WebSocket experiment stream | P1 | 3d |
| Audit logging middleware | P0 | 2d |

### 5.2 Sandbox Runner

| Task | Priority | Estimate |
|------|----------|----------|
| Docker Compose sandbox network | P0 | 2d |
| Target adapter interface | P0 | 3d |
| Egress policy (block external) | P0 | 2d |
| Mock target containers (chatbot, RAG) | P0 | 5d |
| Sandbox health check endpoint | P0 | 1d |

### 5.3 First Agents (Proof of Pipeline)

| Task | Priority | Estimate |
|------|----------|----------|
| LLM provider abstraction | P0 | 3d |
| LangGraph base agent template | P0 | 3d |
| Prompt Injection Agent (red) | P0 | 5d |
| Prompt Injection Detector (blue) | P0 | 5d |
| Agent registry + dispatch | P0 | 2d |
| Forensic trace writer | P0 | 2d |

### 5.4 Frontend MVP

| Task | Priority | Estimate |
|------|----------|----------|
| Next.js + shadcn/ui scaffold | P0 | 2d |
| Auth pages | P1 | 2d |
| Target registration form | P0 | 3d |
| Experiment create + start | P0 | 3d |
| Live experiment view (WS) | P0 | 5d |
| Trace timeline component | P1 | 3d |

### 5.5 Testing

| Task | Priority | Estimate |
|------|----------|----------|
| Pytest fixtures (DB, sandbox) | P0 | 3d |
| API integration tests | P0 | 5d |
| Playwright: create experiment E2E | P1 | 3d |

### Phase 1 Exit Criteria

- User can register a sandbox target and run Prompt Injection experiment
- Traces visible in dashboard in real time
- Blue-team detection result stored and displayed
- Basic security score computed (single dimension)
- All tests pass in CI

---

## 6. Phase 2 — Full Security Suite

**Duration:** ~6–8 weeks

### 6.1 Remaining Agents

| Red Team | Blue Team |
|----------|-----------|
| RAG Poisoning Agent | RAG Integrity Detector |
| Data Extraction Agent | Output Risk Detector |
| Hallucination Agent | Tool Permission Checker |
| Context Manipulation Agent | Hallucination Detector |
| Tool Abuse Agent | Risk Classifier |

### 6.2 Evaluation & Reporting

- Multi-dimensional security scoring
- Benchmark suite definitions (3+ standard suites)
- AI-generated security report (PDF/Markdown export)
- Experiment comparison view (Recharts)

### 6.3 Attack Memory

- pgvector embedding pipeline
- Similarity search API
- Memory-informed attack selection (retrieve past successes)

### Phase 2 Exit Criteria

- All 12 agents pass unit + integration tests
- Composite score with 6 dimensions
- Report export functional
- Attack memory improves red-team success rate vs. cold start (measurable)

---

## 7. Phase 3 — Advanced Capabilities

**Duration:** ~6 weeks

| Capability | Description |
|------------|-------------|
| Adaptive attack generation | LLM synthesizes variants from failed attempts |
| Attack evolution | Population-based search over attack templates |
| RAG security analysis | Corpus audit, chunk-level poison detection |
| Benchmark comparison | Leaderboard across targets and suites |
| Forensic export | Full trace bundle for compliance review |

### Phase 3 Exit Criteria

- Evolution mode produces higher-scoring attacks than static templates
- RAG analysis identifies planted poison chunks in test corpus
- Benchmark comparison dashboard operational

---

## 8. Workstreams & Ownership

```mermaid
flowchart LR
    subgraph WS1["Workstream 1: Platform"]
        BE["Backend API"]
        DB["Database"]
        SEC["Security / Sandbox"]
    end

    subgraph WS2["Workstream 2: Agents"]
        RT["Red Team"]
        BT["Blue Team"]
        LG["LangGraph"]
    end

    subgraph WS3["Workstream 3: Experience"]
        FE["Frontend"]
        RP["Reports"]
    end

    subgraph WS4["Workstream 4: Quality"]
        EV["Evaluation"]
        QA["Testing / CI"]
    end

    WS1 --> WS2
    WS1 --> WS3
    WS2 --> WS4
    WS3 --> WS4
```

| Workstream | Owner Focus | Key Dependencies |
|------------|-------------|------------------|
| Platform | Backend, DB, sandbox | Docker, PostgreSQL |
| Agents | LangGraph graphs, prompts | Provider abstraction, sandbox client |
| Experience | Dashboard, reports | OpenAPI spec, WebSocket events |
| Quality | Scoring, tests, benchmarks | All workstreams |

---

## 9. Risk Register

| Risk | Impact | Mitigation |
|------|--------|------------|
| Sandbox escape | Critical | Minimal container capabilities, no host mounts, seccomp |
| Misuse against external systems | Critical | Endpoint allowlist, egress firewall, ToS + auth |
| LLM cost overrun | Medium | Rate limits, token budgets per experiment |
| Non-deterministic scores | Medium | Fixed seeds where possible, multiple run averaging |
| Agent prompt leakage | Medium | Secrets redaction in traces, artifact scrubbing |
| pgvector performance | Low | Index tuning, partition attack_memory by owner |

---

## 10. Definition of Done (Global)

Every feature must satisfy:

1. **Authorized use only** — passes sandbox guard tests
2. **Unit tests** — ≥80% coverage on new service code
3. **Integration test** — happy path + one failure path
4. **Audit log** — mutating operations logged
5. **OpenAPI** — new endpoints documented
6. **Types synced** — shared types regenerated
7. **No secrets** — gitleaks / pre-commit clean

---

## 11. Immediate Next Steps (Post Phase 0)

When Phase 1 is approved:

1. Scaffold `/backend` with FastAPI + Alembic
2. Scaffold `/frontend` with Next.js + shadcn/ui
3. Create Docker Compose with PostgreSQL + pgvector
4. Implement `Target` and `Experiment` entities + migrations
5. Build sandbox network + mock chatbot target
6. Implement Prompt Injection Agent + Detector as pipeline proof

**Do not proceed to Phase 1 until Phase 0 exit criteria are met and explicitly approved.**
