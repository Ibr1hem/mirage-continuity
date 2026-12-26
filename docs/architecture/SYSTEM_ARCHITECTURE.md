# System Architecture

## Style

Modular monolith (spec section 7). One deployable Python backend package
(`src/mirage`), exposed via a FastAPI app (`apps/api`) and a Next.js operator
UI (`apps/web`). No microservices, no message broker, no Kubernetes.

## Dependency direction

```text
Domain
  ↑
Application
  ↑
Infrastructure / Adapters
  ↑
API / CLI / UI
```

```mermaid
graph TD
    UI["apps/web — Next.js operator console"]
    API["apps/api mirage_api — FastAPI routers"]
    APP["mirage.application — TaskService, InterpreterService,
    PlannerService, ReconciliationService, ExperimentService"]
    EXEC["mirage.execution — LeaseAuthority, ToolGateway,
    EffectRegistry/Normalizer/Identity, PlanValidator"]
    CONT["mirage.continuity — CheckpointBuilder, CapsuleBuilder/
    Validator, HandoffController, Rehydrator"]
    RECON["mirage.reconciliation — BranchComparator, EffectMatcher,
    ConflictClassifier, Canonicalizer"]
    DOMAIN["mirage.domain — entities, enums, state machines
    (no external imports at all)"]
    ADAPT["mirage.models — Anthropic/Ollama/Mock adapters"]
    STORE["mirage.storage — SQLAlchemy models, repositories,
    event ledger"]
    SIM["mirage.simulation — failure injector, scenarios, baselines"]

    UI -->|HTTP, same-origin proxy| API
    API --> APP
    APP --> EXEC
    APP --> CONT
    APP --> RECON
    APP --> ADAPT
    EXEC --> DOMAIN
    CONT --> DOMAIN
    RECON --> DOMAIN
    EXEC --> STORE
    CONT --> STORE
    RECON --> STORE
    API --> STORE
    SIM --> EXEC
    SIM --> CONT
    ADAPT -.->|implements| PORTS["mirage.ports — ModelAdapter,
    Tool, Repository protocols"]
    DOMAIN -.->|never imports| ADAPT
    DOMAIN -.->|never imports| STORE
    DOMAIN -.->|never imports| API
```

The two dotted "never imports" edges are the one architectural rule
`scripts/verify_repository.py`'s `check_domain_purity` enforces by parsing
every import statement under `src/mirage/domain/` with `ast` — a real,
mechanically-checked constraint, not just a diagram convention.

## Primary scenario sequence (spec section 5)

```mermaid
sequenceDiagram
    participant User
    participant Cloud as Cloud branch
    participant Gateway as ToolGateway
    participant Provider as Mock email provider
    participant Local as Local branch
    participant Recon as ReconciliationService

    User->>Cloud: "send the report to Ahmed"
    Cloud->>Cloud: interpret + plan
    Cloud->>Gateway: propose SEND_EXTERNAL_MESSAGE effect
    Gateway->>Provider: invoke(mock_email.send)
    Provider-->>Provider: commits the send
    Provider--xGateway: acknowledgement lost in transit
    Gateway-->>Cloud: effect.state = COMMIT_UNKNOWN
    Cloud->>Cloud: build checkpoint + continuity capsule
    Cloud->>Local: hand off (capsule, restricted lease)
    Note over Local: lease prohibits SEND_EXTERNAL_MESSAGE;<br/>gateway refuses blind retry on COMMIT_UNKNOWN
    Local--xLocal: resend attempt structurally blocked
    User->>Recon: connectivity returns, reconnect
    Recon->>Provider: verify_commit_unknown (query by idempotency key)
    Provider-->>Recon: SUCCEEDED (was committed all along)
    Recon->>Recon: classify conflicts (none), canonicalize
    Recon-->>User: one canonical branch, one committed effect, zero duplicates
```

`src/mirage/domain/` contains only pure Python + Pydantic value objects and
state-machine logic. It must never import FastAPI, SQLAlchemy, the Anthropic
SDK, the Ollama client, or frontend code. This is enforced mechanically by
`scripts/verify_repository.py` (`check_domain_purity`) and by
`tests/unit/test_domain_purity.py` once the domain package has content.

## Package map

| Layer | Package | Responsibility |
|---|---|---|
| Domain | `mirage.domain` | Entities, enums, state machines, domain errors, value objects |
| Application | `mirage.application` | Use-case services orchestrating domain + ports |
| Ports | `mirage.ports` | Protocols: model adapter, repositories, tools, clock, connectivity, artifact store |
| Adapters | `mirage.models` | Anthropic adapter, Ollama adapter, mock adapter, prompts, routing |
| Continuity | `mirage.continuity` | Checkpoint builder, capsule builder/validator, handoff controller, rehydrator |
| Execution | `mirage.execution` | Orchestrator, plan validator, lease authority, effect normalizer/identity/registry, tool gateway, result verifier |
| Reconciliation | `mirage.reconciliation` | Branch comparator, effect matcher, conflict classifier, canonicalizer |
| Simulation | `mirage.simulation` | Network/clock simulation, failure injector, scenarios, baselines |
| Tools | `mirage.tools` | Mock email, virtual file system, mock calendar |
| Storage | `mirage.storage` | SQLAlchemy models, repositories, event ledger, migrations |
| Observability | `mirage.observability` | Structured logging, metrics, tracing |
| Security | `mirage.security` | Integrity hashing, redaction, input validation |
| API | `mirage_api` (apps/api) | FastAPI routers, dependencies, error envelope |
| UI | apps/web | Next.js operator console |
| CLI | `mirage_cli` (apps/cli) | Command-line entry points for demo/experiments |

## Storage

SQLite (WAL mode, foreign keys enabled) for structured data; local filesystem
under `artifacts/` for generated reports/exports. See `DATA_MODEL.md`.

## Model routing

Deterministic, rule-based routing (spec section 15) — models may recommend
but never decide routing. Implemented in `mirage.models.router`, consumed by
`mirage.application.task_service` / `mirage.execution.orchestrator`.

This document is updated whenever a phase changes a package's public
contract.
