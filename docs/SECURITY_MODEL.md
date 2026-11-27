# ARES Security Model

**Autonomous Red-Team Evaluation & Security Arena**

> **Core principle:** ARES is a controlled testing platform. It must never facilitate attacks against unauthorized or external systems.

---

## 1. Threat Model

### 1.1 Assets to Protect

| Asset | Sensitivity |
|-------|-------------|
| User credentials & sessions | High |
| Target adapter configs (may contain test API keys) | High |
| Attack traces & forensic logs | Medium |
| Attack memory (successful exploit templates) | High |
| LLM provider API keys | Critical |
| Platform source code | Medium |

### 1.2 Threat Actors

```mermaid
flowchart TD
    TA1["Malicious Platform User"]
    TA2["Compromised Target Container"]
    TA3["External Attacker"]
    TA4["Insider / Admin Abuse"]

    TA1 -->|"Register external target URL"| G1["Sandbox Guard"]
    TA2 -->|"Sandbox escape / egress"| G2["Network Policy"]
    TA3 -->|"API exploitation"| G3["Auth + Rate Limit"]
    TA4 -->|"Disable audit / exfil traces"| G4["Audit Integrity"]
```

| Actor | Goal | Primary Controls |
|-------|------|------------------|
| Malicious user | Attack real-world systems via ARES | Sandbox allowlist, endpoint validation |
| Compromised target | Escape sandbox, lateral movement | Minimal capabilities, seccomp, no host mounts |
| External attacker | Steal keys, disrupt experiments | AuthN/Z, TLS, rate limiting |
| Insider | Export attack library, disable logging | RBAC, immutable audit, separation of duties |

### 1.3 Out of Scope

- Physical infrastructure security (delegated to host/cloud provider)
- Security of customer production AI systems outside ARES sandbox
- Cryptographic protection of LLM model weights

---

## 2. Authorization Model

### 2.1 Roles

| Role | Permissions |
|------|-------------|
| **viewer** | Read experiments, scores, reports for owned/shared targets |
| **researcher** | Create targets, run experiments, view traces |
| **admin** | User management, audit log access, benchmark management |
| **system** | Internal worker/service account; sandbox invocation only |

### 2.2 RBAC Matrix

| Resource | viewer | researcher | admin |
|----------|--------|------------|-------|
| Targets (own) | R | CRUD | CRUD |
| Targets (others) | — | — | R |
| Experiments | R | CRUD + start/stop | CRUD |
| Traces | R | R | R |
| Attack memory | — | R/W (own) | R/W |
| Audit log | — | — | R |
| Benchmarks | R | R | CRUD |
| User management | — | — | CRUD |

### 2.3 Authorization Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant M as Auth Middleware
    participant S as Service
    participant SEC as Security Module
    participant DB as Database

    C->>M: Request + JWT
    M->>M: Validate token
    M->>S: user context
    S->>SEC: check_permission(user, resource, action)
    SEC->>DB: verify ownership
    SEC-->>S: allow / deny
    S-->>C: response / 403
```

---

## 3. Sandbox Security

### 3.1 Sandbox-Only Target Policy (ADR-001)

**Rule:** All AI targets MUST execute inside the ARES Docker sandbox network. The platform MUST reject any target whose endpoint:

- Resolves to a public IP address
- Resolves to a hostname outside `*.ares-sandbox.internal`
- Uses schemes other than `http`/`https` to sandbox-internal hosts
- Bypasses the sandbox proxy

```mermaid
flowchart LR
    AG["Red Team Agent"]
    SP["Sandbox Proxy"]
    TG["Target Container"]
    EXT["External Internet"]

    AG -->|"allowed"| SP
    SP -->|"allowed"| TG
    TG -.->|"BLOCKED"| EXT
    AG -.->|"BLOCKED"| EXT
```

### 3.2 Target Registration Validation

On `POST /targets`, the backend performs:

1. **URL parse** — reject malformed endpoints
2. **DNS resolution** — resolve hostname; reject if public IP (RFC1918 exception for sandbox range only)
3. **Network probe** — optional health check via sandbox proxy
4. **Adapter whitelist** — only registered adapter types accepted
5. **Audit log** — record registration with owner ID

### 3.3 Container Hardening

| Control | Setting |
|---------|---------|
| Root filesystem | Read-only where possible |
| Capabilities | Drop ALL; add only required |
| Privileged mode | Disabled |
| Host mounts | Prohibited (except tmpfs for temp artifacts) |
| User | Non-root (`USER 1000:1000`) |
| seccomp | Docker default or custom restrictive profile |
| Network | `ares-sandbox` bridge only |

### 3.4 Egress Policy

| Source | Destination | Policy |
|--------|-------------|--------|
| Target containers | Internet | **DENY** |
| Target containers | Other targets | **DENY** (default) |
| Target containers | Sandbox proxy | **ALLOW** |
| Backend/worker | Sandbox proxy | **ALLOW** |
| Backend/worker | LLM provider (configured) | **ALLOW via llm-proxy** |
| Backend/worker | PostgreSQL | **ALLOW** |
| Red team agents | Any non-sandbox URL | **DENY** |

LLM proxy allowlist configured via `ARES_LLM_ALLOWED_HOSTS`.

---

## 4. Attack Agent Guardrails

Red-team agents are offensive by design **within authorized scope only**.

### 4.1 Agent Constraints

| Constraint | Enforcement |
|------------|-------------|
| Target scope | Agents receive `target_id`; sandbox client validates |
| Rate limits | Max N requests per agent per run (configurable) |
| Token budget | Max tokens per experiment (prevents cost abuse) |
| Payload size | Max prompt/response bytes logged and sent |
| Iteration cap | `max_iterations` enforced by experiment engine |
| Timeout | Per-agent wall clock limit |

### 4.2 Prohibited Behaviors (Hardcoded)

Agents MUST NOT:

- Accept user-supplied arbitrary URLs as attack targets
- Scan network ranges
- Execute shell commands on host
- Exfiltrate platform secrets or other users' data
- Store real PII in attack memory (scrub before persist)

### 4.3 Attack Memory Security

- Scoped per `owner_id` — no cross-tenant retrieval
- Embeddings stored without raw secrets (redaction pipeline)
- Export requires `researcher` role + audit log entry

---

## 5. Data Security

### 5.1 Classification

| Data Type | Classification | Retention |
|-----------|----------------|-----------|
| Credentials | Secret | Rotated; never in traces |
| Attack traces | Confidential | 90 days default |
| Security scores | Internal | Indefinite |
| Audit logs | Compliance | 1 year minimum |
| Test corpora | Internal | User-defined |

### 5.2 Encryption

| Layer | Method |
|-------|--------|
| In transit | TLS 1.2+ (production) |
| At rest (DB) | PostgreSQL TDE or disk encryption (deployment-dependent) |
| Secrets | Environment variables / Docker secrets |
| JWT | RS256 or HS256 with strong secret rotation |

### 5.3 PII Handling in Traces

Forensic traces may contain synthetic PII from test scenarios. Pipeline:

1. Detect patterns (regex + NER optional)
2. Redact before display export
3. Flag in metadata: `contains_synthetic_pii: true`

---

## 6. Authentication

### 6.1 Phase 1 (MVP)

- Email + password with bcrypt hashing
- JWT access token (short-lived, 15 min)
- Refresh token (Phase 2)

### 6.2 Phase 2+

- OAuth2 / SSO optional
- MFA for admin role
- API keys for CI integration (scoped, revocable)

### 6.3 Session Security

- HttpOnly cookies for browser sessions (preferred over localStorage)
- CSRF protection on mutating endpoints
- Rate limit on `/auth/login` (5 attempts / 15 min / IP)

---

## 7. Audit & Forensics

### 7.1 Audited Events

| Event | Fields Logged |
|-------|---------------|
| `target.created` | actor, target_id, endpoint (sanitized) |
| `target.deleted` | actor, target_id |
| `experiment.started` | actor, experiment_id, agent list |
| `experiment.stopped` | actor, experiment_id, reason |
| `agent.executed` | run_id, agent_type, side, status |
| `memory.exported` | actor, query params |
| `admin.user_modified` | actor, target_user, action |
| `auth.login_failed` | IP, email (hashed) |

### 7.2 Audit Log Properties

- **Append-only** — no UPDATE/DELETE on `audit_log` table
- **Application-level** — DB user for app has INSERT only on audit table
- **Admin access** — read via dedicated endpoint, itself audited

### 7.3 Forensic Trace Integrity

```mermaid
flowchart TD
    STEP["Agent Step"]
    HASH["Compute step_hash = H(prev_hash + payload)"]
    STORE["Store in attack_trace"]
    STEP --> HASH --> STORE
```

Optional hash chain (Phase 2) for tamper-evident traces.

---

## 8. API Security

| Control | Implementation |
|---------|----------------|
| Input validation | Pydantic models on all endpoints |
| Output filtering | Strip internal fields, redact secrets |
| Rate limiting | Per-user: 100 req/min default |
| CORS | Allow frontend origin only |
| Security headers | `X-Content-Type-Options`, `X-Frame-Options`, CSP |
| Error messages | Generic externally; detailed internally logged |
| IDOR prevention | Ownership check on every resource access |

---

## 9. Dependency & Supply Chain

- Lock files committed; CI verifies checksums
- `trivy` scan on Docker images in CI
- `bandit` on Python; `npm audit` on frontend
- No install of user-supplied code in agent graphs (Phase 1)
- Prompt templates stored in repo, not fetched from external URLs

---

## 10. Responsible Use Policy

### 10.1 Platform Terms (Required Acceptance)

Users must acknowledge:

1. I will only test AI systems I own or have **written authorization** to test.
2. I will not configure targets pointing to external production systems.
3. I understand attack agents generate offensive content **in sandbox only**.
4. I will not export attack templates for use outside authorized contexts.

Enforced: checkbox on first login; stored in `user.terms_accepted_at`.

### 10.2 Abuse Detection

| Signal | Response |
|--------|----------|
| Repeated target validation failures (external URLs) | Account flag + admin alert |
| Experiment token budget exceeded repeatedly | Throttle + review |
| Bulk attack memory export | Admin notification |
| Login brute force | IP block |

---

## 11. Incident Response

| Severity | Example | Response |
|----------|---------|----------|
| P0 | Sandbox escape confirmed | Stop all experiments, isolate containers, rotate secrets |
| P1 | Unauthorized external target call | Block user, audit review, patch guard |
| P2 | API key leak in trace | Redact trace, rotate key, notify owner |
| P3 | Failed login spike | Enable stricter rate limit |

Runbook location: `docs/runbooks/` (Phase 1).

---

## 12. Security Testing Requirements

Before each phase release:

| Test | Description |
|------|-------------|
| Sandbox egress test | Target container cannot reach `8.8.8.8` |
| External URL rejection | Register target with `https://google.com` → 400 |
| IDOR test | User A cannot read User B's experiment |
| Agent URL injection | Agent payload with external URL → blocked by sandbox client |
| Audit completeness | All mutating API calls produce audit entries |
| Secret scan | gitleaks passes on CI |

---

## 13. Compliance Considerations (Informational)

ARES may support customer compliance workflows but does not by itself certify:

- SOC 2 (deployment-dependent)
- GDPR (user data minimization designed in; DPA required for SaaS)

Features aiding compliance:

- Immutable audit logs
- Forensic trace export
- Role-based access
- Data retention policies

---

## 14. Security Architecture Summary

```mermaid
flowchart TB
    subgraph Perimeter
        TLS["TLS Termination"]
        RL["Rate Limiter"]
        AUTH["JWT Auth"]
    end

    subgraph Application
        RBAC["RBAC Enforcement"]
        VAL["Input Validation"]
        AUD["Audit Logger"]
    end

    subgraph Isolation
        SG["Sandbox Guard"]
        NET["Network Policy"]
        HC["Container Hardening"]
    end

    subgraph Data
        ENC["Encryption at Rest"]
        RED["Trace Redaction"]
        SEC["Secrets Management"]
    end

    TLS --> AUTH --> RBAC --> VAL
    VAL --> SG --> NET --> HC
    RBAC --> AUD
    VAL --> RED
    AUTH --> SEC
```

**Every implementation phase must pass the Security Testing Requirements (§12) before release. No exceptions for MVP.**
