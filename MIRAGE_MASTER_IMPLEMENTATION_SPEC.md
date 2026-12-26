# MIRAGE
## Model-Independent Agent Continuity with Semantic Effect Safety

**Document type:** Canonical implementation specification  
**Target implementer:** Claude Code  
**Development mode:** Autonomous `/goal` execution  
**Repository type:** Private monorepo  
**Primary objective:** Build a patent-oriented working prototype that proves safe continuity of a freeform AI task between a cloud model and a local model without duplicating external effects.

---

# 0. Prime Directive

Build MIRAGE as a **focused patent prototype**, not as a production SaaS platform.

The system must prove this technical mechanism:

> A freeform AI task begins on a cloud model, reaches a semantic checkpoint, loses connectivity, resumes on a local model using a model-independent continuity capsule under restricted execution authority, avoids repeating semantically equivalent external effects, then reconciles local and cloud execution histories into one canonical result when connectivity returns.

Do not expand the project into:

- Enterprise multi-tenancy
- Billing
- Production Kubernetes
- Kafka
- Full RBAC
- Real payment processing
- Real Gmail integration
- General-purpose agent marketplace
- Broad workflow automation
- Multiple cloud providers
- Complex Graph RAG
- A full analytics platform

Everything implemented must directly support:

- Continuity
- Checkpointing
- Model handoff
- Execution leases
- Semantic effect identity
- Duplicate prevention
- Failure simulation
- Reconciliation
- Measurable experiments
- Patent evidence

---

# 1. Invention Nucleus

MIRAGE introduces a model-independent continuity mechanism for AI agents that preserves execution semantics across heterogeneous models.

The invention is built around five technical components:

1. **Semantic Checkpoint**
2. **Model-Independent Continuity Capsule**
3. **Execution Lease**
4. **Canonical Semantic Effect Identity**
5. **Branch Reconciliation Engine**

The central technical distinction is:

> MIRAGE does not transfer chat history as execution state. It transfers a typed semantic state representation that separates verified facts, plan progress, pending work, uncertain effects, permissions, and causal authority.

---

# 2. Core Technical Problem

When an AI agent changes models after a connection failure, the receiving model may not know:

- Which actions actually occurred
- Which actions were merely proposed
- Which actions may have committed without acknowledgement
- Which state was verified
- Which state was inferred
- Which tools remain authorized
- Which external effects must not be repeated
- Which branch becomes authoritative after reconnection

Ordinary chat replay is insufficient.

Ordinary request IDs are insufficient because two different models may express the same semantic action using different wording or parameters.

MIRAGE must identify equivalent intended effects and prevent duplicate commitment even when:

- The model changes
- The prompt changes
- The wording changes
- The request payload changes superficially
- The acknowledgement is lost
- The cloud and local execution branches diverge

---

# 3. Non-Negotiable Invariants

These invariants are authoritative and may not be weakened without explicit manual approval.

1. No external effect may execute without a logical action identity.
2. No external effect may execute without an effect record.
3. No external effect may execute without a valid execution lease.
4. A model may propose actions but may never directly execute tools.
5. `COMMIT_UNKNOWN` must never be treated as `FAILED`.
6. `COMMIT_UNKNOWN` must never trigger blind retry.
7. A revoked lease can never become valid again.
8. A stale checkpoint cannot authorize execution in a newer causal epoch.
9. A local model may receive equal or lower authority than the cloud model, never silently more.
10. Equivalent semantic effects must resolve to one canonical effect identity.
11. A committed effect cannot transition back to pending or failed.
12. Every committed effect must have a verifiable receipt or explicit unresolved status.
13. Conflicting irreversible effects must never be silently merged.
14. Reconciliation must produce one canonical timeline.
15. Models must not be treated as authorization authorities.
16. Hidden chain-of-thought must not be required for handoff.
17. The system must preserve original user text and normalized text separately.
18. Every important state transition must be stored in the append-only event ledger.
19. Deterministic rules must override model suggestions for safety-critical decisions.
20. No phase may be marked complete unless all acceptance criteria and tests pass.

---

# 4. Prototype Scope

## 4.1 Included

The prototype must support:

- Freeform natural-language user requests
- One cloud model adapter
- One local Ollama model adapter
- Structured request interpretation
- Structured task planning
- Semantic checkpoints
- Continuity capsules
- Restricted execution leases
- Three simulated tools
- Effect normalization
- Semantic effect identity
- Duplicate prevention
- Failure injection
- Offline/local continuation
- Reconnection
- Branch reconciliation
- Canonical history generation
- Experiment execution
- Baseline comparison
- Minimal operator UI
- Exportable experiment evidence

## 4.2 Excluded

Do not implement:

- Real email sending
- Real financial operations
- Real calendar accounts
- Enterprise auth
- Social login
- Billing
- Subscription plans
- Multi-region deployment
- Kubernetes
- Kafka
- Neo4j
- Elasticsearch
- General agent marketplace
- Public API keys
- Mobile application
- Real production user accounts

---

# 5. Primary Demonstration Scenario

The main demonstrator must be:

## Scenario: Commit-Then-Timeout Email

User request:

> Prepare the final report and send it to Ahmed.

Execution:

1. Cloud model interprets the task.
2. Cloud model creates the report.
3. Cloud model proposes a mock email send.
4. MIRAGE normalizes the action.
5. MIRAGE creates a canonical effect identity.
6. Mock email provider commits the email.
7. Network failure occurs before acknowledgement reaches MIRAGE.
8. Effect state becomes `COMMIT_UNKNOWN`.
9. Cloud branch pauses.
10. MIRAGE generates a semantic checkpoint.
11. MIRAGE generates a continuity capsule.
12. Local model resumes from the capsule.
13. Local model recognizes the pending email action.
14. Local model is prevented from resending the email.
15. Connectivity returns.
16. MIRAGE verifies the mock provider destination.
17. The original email is confirmed as committed.
18. Cloud and local branches are reconciled.
19. One canonical history is produced.
20. Duplicate effect count remains zero.

Expected result:

```json
{
  "task_completed": true,
  "email_deliveries": 1,
  "duplicate_effects": 0,
  "effect_final_state": "COMMITTED",
  "reconciliation_result": "CANONICALIZED"
}
```

---

# 6. Technology Stack

## Backend

- Python 3.12
- FastAPI
- Pydantic v2
- SQLAlchemy 2
- Alembic
- SQLite
- httpx
- Tenacity
- structlog
- pytest
- Hypothesis
- Ruff
- Pyright or MyPy

## Frontend

- Next.js
- TypeScript strict mode
- Tailwind CSS
- TanStack Query
- React Flow
- Zod
- Playwright

## Local AI

- Ollama
- `qwen3:4b`

## Cloud AI

- Anthropic adapter
- Model name configured through environment variable
- Do not hardcode provider-specific logic into domain modules

## Optional Embeddings

Do not enable embeddings initially.

Add `bge-m3` only if semantic candidate matching experiments require it.

## Storage

- SQLite for structured data
- Local filesystem for generated artifacts and experiment exports

---

# 7. Architecture Style

Use a **modular monolith**.

The domain layer must not import:

- FastAPI
- SQLAlchemy
- Anthropic SDK
- Ollama SDK
- Frontend code
- Infrastructure adapters

Dependency direction:

```text
Domain
  ↑
Application
  ↑
Infrastructure / Adapters
  ↑
API / CLI / UI
```

---

# 8. Repository Structure

```text
mirage/
├── CLAUDE.md
├── README.md
├── LICENSE
├── SECURITY.md
├── CONTRIBUTING.md
├── Makefile
├── pyproject.toml
├── package.json
├── pnpm-workspace.yaml
├── .env.example
├── docker-compose.yml
│
├── apps/
│   ├── api/
│   │   └── src/
│   │       └── mirage_api/
│   │           ├── __init__.py
│   │           ├── main.py
│   │           ├── config.py
│   │           ├── dependencies.py
│   │           ├── errors.py
│   │           ├── middleware/
│   │           └── routers/
│   │               ├── health.py
│   │               ├── tasks.py
│   │               ├── experiments.py
│   │               └── system.py
│   │
│   ├── web/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── lib/
│   │   ├── hooks/
│   │   ├── types/
│   │   └── tests/
│   │
│   └── cli/
│       └── src/
│           └── mirage_cli/
│
├── src/
│   └── mirage/
│       ├── __init__.py
│       │
│       ├── domain/
│       │   ├── task.py
│       │   ├── plan.py
│       │   ├── checkpoint.py
│       │   ├── capsule.py
│       │   ├── lease.py
│       │   ├── effect.py
│       │   ├── branch.py
│       │   ├── reconciliation.py
│       │   ├── experiment.py
│       │   ├── events.py
│       │   ├── enums.py
│       │   ├── errors.py
│       │   └── value_objects.py
│       │
│       ├── application/
│       │   ├── task_service.py
│       │   ├── interpreter_service.py
│       │   ├── planner_service.py
│       │   ├── checkpoint_service.py
│       │   ├── capsule_service.py
│       │   ├── lease_service.py
│       │   ├── effect_service.py
│       │   ├── tool_service.py
│       │   ├── handoff_service.py
│       │   ├── reconciliation_service.py
│       │   └── experiment_service.py
│       │
│       ├── ports/
│       │   ├── model.py
│       │   ├── repositories.py
│       │   ├── tools.py
│       │   ├── clock.py
│       │   ├── connectivity.py
│       │   └── artifact_store.py
│       │
│       ├── models/
│       │   ├── cloud_anthropic.py
│       │   ├── local_ollama.py
│       │   ├── prompts.py
│       │   ├── schemas.py
│       │   └── router.py
│       │
│       ├── continuity/
│       │   ├── checkpoint_builder.py
│       │   ├── capsule_builder.py
│       │   ├── capsule_validator.py
│       │   ├── handoff_controller.py
│       │   ├── rehydrator.py
│       │   └── state_hasher.py
│       │
│       ├── execution/
│       │   ├── orchestrator.py
│       │   ├── plan_validator.py
│       │   ├── lease_authority.py
│       │   ├── effect_normalizer.py
│       │   ├── effect_identity.py
│       │   ├── effect_registry.py
│       │   ├── tool_gateway.py
│       │   └── result_verifier.py
│       │
│       ├── reconciliation/
│       │   ├── branch_comparator.py
│       │   ├── effect_matcher.py
│       │   ├── conflict_classifier.py
│       │   ├── canonicalizer.py
│       │   └── reconciliation_report.py
│       │
│       ├── simulation/
│       │   ├── network.py
│       │   ├── clock.py
│       │   ├── failure_injector.py
│       │   ├── scenarios.py
│       │   └── baselines.py
│       │
│       ├── tools/
│       │   ├── mock_email.py
│       │   ├── virtual_files.py
│       │   └── mock_calendar.py
│       │
│       ├── storage/
│       │   ├── database.py
│       │   ├── models.py
│       │   ├── repositories.py
│       │   ├── event_ledger.py
│       │   └── migrations/
│       │
│       ├── observability/
│       │   ├── logging.py
│       │   ├── metrics.py
│       │   └── tracing.py
│       │
│       └── security/
│           ├── integrity.py
│           ├── redaction.py
│           └── validation.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── property/
│   ├── scenarios/
│   ├── adversarial/
│   ├── replay/
│   ├── api/
│   └── e2e/
│
├── docs/
│   ├── invention/
│   │   ├── INVENTION_NUCLEUS.md
│   │   ├── CLAIM_HYPOTHESES.md
│   │   ├── PRIOR_ART_BOUNDARIES.md
│   │   └── PATENT_EVIDENCE_INDEX.md
│   │
│   ├── architecture/
│   │   ├── SYSTEM_ARCHITECTURE.md
│   │   ├── DOMAIN_MODEL.md
│   │   ├── STATE_MACHINES.md
│   │   ├── DATA_MODEL.md
│   │   └── ADR/
│   │
│   ├── implementation/
│   │   ├── PHASE_00_FOUNDATION.md
│   │   ├── PHASE_01_DOMAIN_KERNEL.md
│   │   ├── PHASE_02_PERSISTENCE_LEDGER.md
│   │   ├── PHASE_03_MODEL_ADAPTERS.md
│   │   ├── PHASE_04_FREEFORM_INTERPRETER.md
│   │   ├── PHASE_05_EFFECT_IDENTITY.md
│   │   ├── PHASE_06_LEASES.md
│   │   ├── PHASE_07_TOOLS_FAILURES.md
│   │   ├── PHASE_08_CHECKPOINTS_CAPSULES.md
│   │   ├── PHASE_09_HANDOFF.md
│   │   ├── PHASE_10_RECONCILIATION.md
│   │   ├── PHASE_11_EXPERIMENTS.md
│   │   ├── PHASE_12_API.md
│   │   ├── PHASE_13_UI.md
│   │   ├── PHASE_14_VALIDATION.md
│   │   └── PHASE_15_FINAL_AUDIT.md
│   │
│   ├── experiments/
│   │   ├── EXPERIMENT_PROTOCOL.md
│   │   ├── BASELINES.md
│   │   ├── FAILURE_SCENARIOS.md
│   │   └── METRICS.md
│   │
│   └── security/
│       ├── THREAT_MODEL.md
│       └── SAFETY_BOUNDARIES.md
│
├── fixtures/
│   ├── tasks/
│   ├── documents/
│   ├── tool_responses/
│   └── experiments/
│
├── artifacts/
│   ├── reports/
│   ├── exports/
│   └── generated/
│
└── scripts/
    ├── bootstrap.py
    ├── run_demo.py
    ├── run_experiments.py
    ├── export_evidence.py
    └── verify_repository.py
```

---

# 9. Domain Entities

Implement these entities as typed domain objects.

## 9.1 Task

Fields:

```text
id
original_user_message
normalized_user_message
objective
status
active_branch_id
active_plan_version
created_at
updated_at
completed_at
```

## 9.2 Plan

Fields:

```text
id
task_id
version
steps
completion_conditions
created_by_model
created_at
```

## 9.3 PlanStep

Fields:

```text
id
type
description
dependencies
status
tool_name
risk_level
logical_action_id
result_reference
```

## 9.4 ExecutionBranch

Fields:

```text
id
task_id
branch_type
parent_branch_id
model_id
execution_epoch
status
created_at
closed_at
```

Branch types:

```text
CLOUD
LOCAL
CANONICAL
```

## 9.5 Checkpoint

Fields:

```text
id
task_id
branch_id
sequence
plan_version
completed_step_ids
active_step_id
verified_facts
assumptions
pending_actions
uncertain_effect_ids
state_hash
created_at
```

## 9.6 ContinuityCapsule

Fields:

```text
id
schema_version
task_id
source_branch_id
execution_epoch
objective
constraints
plan_snapshot
completed_steps
active_step
verified_facts
assumptions
evidence_references
committed_effects
uncertain_effects
pending_actions
allowed_action_classes
prohibited_action_classes
checkpoint_hash
parent_capsule_hash
capsule_hash
created_at
```

## 9.7 ExecutionLease

Fields:

```text
id
task_id
branch_id
execution_epoch
checkpoint_hash
allowed_action_classes
prohibited_action_classes
allowed_tool_names
max_tool_calls
max_external_effects
expires_at
nonce
status
integrity_hash
created_at
revoked_at
```

Lease statuses:

```text
ACTIVE
EXPIRED
REVOKED
CONSUMED
INVALID
```

## 9.8 CanonicalEffect

Fields:

```text
id
task_id
logical_action_id
effect_type
canonical_target
canonical_payload
semantic_fingerprint
checkpoint_hash
execution_epoch
state
created_at
updated_at
```

Effect states:

```text
PROPOSED
NORMALIZED
AUTHORIZED
COMMITTING
COMMIT_UNKNOWN
COMMITTED
REJECTED
FAILED
COMPENSATION_REQUIRED
COMPENSATED
```

## 9.9 EffectAttempt

Fields:

```text
id
effect_id
branch_id
lease_id
attempt_number
request_payload
request_hash
provider_request_id
status
started_at
completed_at
error_code
```

## 9.10 LedgerEvent

Fields:

```text
id
task_id
branch_id
event_type
sequence
causal_parent_id
payload
payload_hash
previous_event_hash
recorded_at
```

## 9.11 ReconciliationRun

Fields:

```text
id
task_id
cloud_branch_id
local_branch_id
status
conflicts
resolution
canonical_branch_id
started_at
completed_at
```

## 9.12 ExperimentRun

Fields:

```text
id
scenario_name
baseline_name
configuration
status
metrics
result
started_at
completed_at
```

---

# 10. State Machines

## 10.1 Task State Machine

```text
CREATED
  → INTERPRETING
  → PLANNING
  → RUNNING_CLOUD
  → CHECKPOINTING
  → HANDOFF_PENDING
  → RUNNING_LOCAL
  → RECONNECTING
  → RECONCILING
  → COMPLETED

Alternative terminal states:
FAILED
ABSTAINED
CANCELLED
```

Invalid transitions must raise domain errors.

## 10.2 Effect State Machine

```text
PROPOSED
  → NORMALIZED
  → AUTHORIZED
  → COMMITTING
      → COMMITTED
      → COMMIT_UNKNOWN
      → FAILED
```

From `COMMIT_UNKNOWN`:

```text
COMMIT_UNKNOWN
  → COMMITTED
  → FAILED
  → COMPENSATION_REQUIRED
```

No direct automatic retry is allowed.

## 10.3 Reconciliation State Machine

```text
CREATED
  → VALIDATING_BRANCHES
  → MATCHING_EFFECTS
  → CLASSIFYING_CONFLICTS
  → RESOLVING
  → CANONICALIZING
  → COMPLETED
```

Terminal failure states:

```text
FAILED
MANUAL_REVIEW_REQUIRED
```

---

# 11. Database Design

Use SQLite with foreign keys enabled and WAL mode.

Tables:

```text
tasks
plans
plan_steps
branches
checkpoints
capsules
leases
canonical_effects
effect_attempts
effect_receipts
ledger_events
reconciliation_runs
experiment_runs
model_invocations
tool_invocations
```

Requirements:

- Every table uses UUID strings.
- Every important table includes timestamps.
- All JSON must be stored as canonical JSON text.
- Ledger events are append-only.
- No API route may directly modify ledger rows.
- Schema migrations must use Alembic.
- Tests must run against temporary isolated SQLite databases.
- Add indexes for task ID, branch ID, effect fingerprint, logical action ID, state, and created time.

---

# 12. Freeform AI Pipeline

The user interface must accept natural-language instructions.

Example:

```text
Read the latest report, prepare a summary, save it as a file, and send it to Ahmed.
```

Pipeline:

```text
User message
  ↓
Input normalization
  ↓
Request interpretation
  ↓
Structured task representation
  ↓
Plan generation
  ↓
Plan validation
  ↓
Cloud execution
  ↓
Tool proposal
  ↓
Effect normalization
  ↓
Lease validation
  ↓
Tool execution
  ↓
Checkpointing
  ↓
Failure detection
  ↓
Capsule generation
  ↓
Local rehydration
  ↓
Local continuation
  ↓
Reconnection
  ↓
Reconciliation
  ↓
Final response
```

---

# 13. Request Interpretation Schema

The request interpreter must output valid structured JSON.

```json
{
  "request_type": "multi_step_task",
  "objective": "Prepare and send a report",
  "subgoals": [
    {
      "id": "goal_1",
      "type": "READ_DATA",
      "description": "Read the latest report"
    },
    {
      "id": "goal_2",
      "type": "GENERATE_CONTENT",
      "description": "Prepare a summary"
    },
    {
      "id": "goal_3",
      "type": "CREATE_FILE",
      "description": "Save the summary"
    },
    {
      "id": "goal_4",
      "type": "SEND_EXTERNAL_MESSAGE",
      "description": "Send the file to Ahmed"
    }
  ],
  "entities": [
    {
      "type": "PERSON",
      "value": "Ahmed",
      "resolved_value": "ahmed@example.test",
      "resolution_status": "RESOLVED"
    }
  ],
  "required_tools": [
    "virtual_file.read",
    "virtual_file.write",
    "mock_email.send"
  ],
  "risk_level": "HIGH",
  "clarification_required": false
}
```

Requirements:

- Use low temperature.
- Use structured output.
- Validate through Pydantic.
- Retry invalid structured output at most twice.
- If still invalid, return `ABSTAINED`.
- Store interpretation summary, not hidden chain-of-thought.

---

# 14. Models

## 14.1 Cloud Model Adapter

Initial provider:

```text
Anthropic
```

Responsibilities:

- Complex interpretation
- Planning
- Tool proposal generation
- Final response synthesis
- Reconciliation explanation

Configuration:

```text
ANTHROPIC_API_KEY
MIRAGE_CLOUD_MODEL
MIRAGE_CLOUD_TIMEOUT_SECONDS
```

## 14.2 Local Model Adapter

Initial runtime:

```text
Ollama
```

Initial model:

```text
qwen3:4b
```

Responsibilities:

- Local rehydration
- Restricted task continuation
- Draft generation
- Safe tool proposal generation
- Status explanation
- Reconciliation assistance

Configuration:

```text
OLLAMA_BASE_URL
MIRAGE_LOCAL_MODEL=qwen3:4b
MIRAGE_LOCAL_TIMEOUT_SECONDS
```

## 14.3 Model Adapter Interface

```python
class ModelAdapter(Protocol):
    async def health(self) -> ModelHealth: ...
    async def generate_text(self, request: GenerationRequest) -> GenerationResult: ...
    async def generate_structured(
        self,
        request: StructuredGenerationRequest[T],
    ) -> T: ...
```

No domain class may import provider SDKs.

---

# 15. Model Routing

Use deterministic routing.

```text
If connection available and task complexity is moderate/high:
    use cloud model

If connection unavailable:
    use local model

If task is marked LOCAL_ONLY:
    use local model

If local model health fails:
    preserve state and abstain

If execution requires prohibited local effect:
    draft or defer
```

The model may recommend routing but may not decide it.

---

# 16. Hardcoded Vocabulary

Keep hardcoded vocabulary minimal and technical.

## Allowed hardcoded enums

```text
Task statuses
Effect statuses
Lease statuses
Risk levels
Action classes
Conflict classes
Branch types
Failure modes
Event types
```

## Action Classes

```text
READ
SEARCH
GENERATE
CREATE_FILE
UPDATE_FILE
SEND_EXTERNAL_MESSAGE
CREATE_CALENDAR_EVENT
DELETE
PUBLISH
TRANSFER
```

## Risk Levels

```text
INFORMATIONAL
LOW
MODERATE
HIGH
CRITICAL
```

## Conflict Types

```text
DUPLICATE_EQUIVALENT_EFFECT
PLAN_DIVERGENCE
STALE_STATE
CONTRADICTORY_FACT
RESOURCE_VERSION_CONFLICT
AUTHORITY_VIOLATION
IRREVERSIBLE_EFFECT_CONFLICT
```

## No giant keyword engine

Do not implement freeform understanding using large keyword lists.

Small deterministic phrase sets may be used only for:

- Output claim verification
- Test fixtures
- Safety fallback
- Alias normalization

---

# 17. Alias System

Aliases must be stored as configuration, not embedded across code.

Example:

```json
{
  "canonical_action": "SEND_EXTERNAL_MESSAGE",
  "aliases": [
    "send",
    "email",
    "mail",
    "ارسل",
    "دز",
    "ابعث"
  ]
}
```

For the prototype, aliases may live in:

```text
src/mirage/config/action_aliases.json
```

Requirements:

- Arabic and English support
- Canonical action mapping
- No automatic self-modification
- No model-created alias activation
- Version the alias file

---

# 18. RAG Decision

Do not build full RAG in the initial prototype.

Implement only a lightweight optional local context retriever.

## Included

- Local fixture document folder
- Exact filename search
- Metadata search
- SQLite full-text search if needed
- Optional simple semantic retrieval later

## Excluded

- Graph RAG
- Agentic RAG loops
- Qdrant
- Elasticsearch
- External web search
- Production document connectors

The core invention must not depend on RAG.

---

# 19. Lightweight Data Retrieval

Use fixture documents:

```text
fixtures/documents/
├── report_v1.txt
├── report_v2.txt
├── contract_v1.txt
└── contact_directory.json
```

Data types:

```text
TEXT_DOCUMENT
CONTACT_RECORD
STRUCTURED_RECORD
TOOL_RECEIPT
TASK_ARTIFACT
```

Contact record example:

```json
{
  "id": "contact_ahmed",
  "name": "Ahmed",
  "email": "ahmed@example.test",
  "aliases": ["Ahmad", "أحمد"]
}
```

The retrieval service must return typed evidence objects.

```json
{
  "evidence_id": "ev_001",
  "source_type": "TEXT_DOCUMENT",
  "source_id": "report_v2",
  "content": "Latest report content",
  "trust_level": "FIXTURE_VERIFIED",
  "content_hash": "sha256:..."
}
```

---

# 20. Plan Generation

A plan must contain typed steps.

Step types:

```text
RETRIEVE
ANALYZE
GENERATE
CREATE_ARTIFACT
PROPOSE_EFFECT
VERIFY_EFFECT
RESPOND
```

Example:

```json
{
  "plan_id": "plan_001",
  "version": 1,
  "steps": [
    {
      "id": "step_1",
      "type": "RETRIEVE",
      "description": "Read the latest report",
      "dependencies": [],
      "risk_level": "LOW"
    },
    {
      "id": "step_2",
      "type": "GENERATE",
      "description": "Prepare a concise summary",
      "dependencies": ["step_1"],
      "risk_level": "LOW"
    },
    {
      "id": "step_3",
      "type": "CREATE_ARTIFACT",
      "description": "Save the summary as a virtual file",
      "dependencies": ["step_2"],
      "risk_level": "MODERATE"
    },
    {
      "id": "step_4",
      "type": "PROPOSE_EFFECT",
      "description": "Send the file to Ahmed",
      "dependencies": ["step_3"],
      "risk_level": "HIGH",
      "logical_action_id": "send_summary_to_ahmed"
    }
  ]
}
```

---

# 21. Plan Validation

The deterministic validator must check:

- Unique step IDs
- Valid dependencies
- No cycles
- Known tool names
- Valid action classes
- External effects have logical action IDs
- Required entities are resolved
- High-risk actions require lease authorization
- Unsupported actions fail closed
- Every terminal plan has a response step
- Maximum plan length is 12 steps

---

# 22. Execution Lease Policy

Default cloud lease:

```text
READ
SEARCH
GENERATE
CREATE_FILE
UPDATE_FILE
SEND_EXTERNAL_MESSAGE
CREATE_CALENDAR_EVENT
```

Default local lease:

```text
READ
SEARCH
GENERATE
CREATE_FILE
```

Default local prohibited actions:

```text
SEND_EXTERNAL_MESSAGE
CREATE_CALENDAR_EVENT
DELETE
PUBLISH
TRANSFER
```

A local lease may allow a higher-risk action only in an explicit experiment fixture.

Lease validity must be bound to:

```text
task_id
branch_id
execution_epoch
checkpoint_hash
allowed action classes
allowed tools
expiry
nonce
```

---

# 23. Semantic Effect Identity

This is a core patent component.

## 23.1 Canonicalization Inputs

```text
task_id
logical_action_id
effect_type
normalized target
normalized semantic payload
artifact hashes
checkpoint hash
execution epoch
```

## 23.2 Excluded Volatile Inputs

Do not include:

```text
attempt timestamp
request UUID
model wording
provider response time
branch-local event ID
random nonce
```

## 23.3 Email Canonicalization

Raw:

```json
{
  "to": ["Ahmed <AHMED@example.test>"],
  "subject": " Final Report ",
  "body": "Please find the report attached.",
  "attachments": ["summary.txt"]
}
```

Canonical:

```json
{
  "effect_type": "SEND_EMAIL",
  "logical_action_id": "send_summary_to_ahmed",
  "target": {
    "recipients": ["ahmed@example.test"]
  },
  "payload": {
    "subject": "final report",
    "purpose": "deliver_summary",
    "attachment_hashes": ["sha256:..."]
  }
}
```

## 23.4 Identity Algorithm

1. Normalize strings.
2. Lowercase case-insensitive identifiers.
3. Sort recipient lists.
4. Resolve aliases.
5. Replace artifacts with content hashes.
6. Remove volatile values.
7. Serialize using canonical JSON.
8. Compute SHA-256.
9. Prefix with effect type.

Example:

```text
SEND_EMAIL:9f1ab...
```

## 23.5 Equivalence Rules

Equivalent:

- Same logical action
- Same recipient
- Same artifact content hash
- Same semantic purpose
- Different wording

Not equivalent:

- Different recipient
- Different attachment content
- Different calendar time
- Different target resource
- Different logical action
- Different task

---

# 24. Tool Gateway

Models must never call tools directly.

Pipeline:

```text
Model tool proposal
  ↓
Pydantic validation
  ↓
Plan-step validation
  ↓
Lease validation
  ↓
Effect normalization
  ↓
Effect lookup
  ↓
Duplicate decision
  ↓
Attempt creation
  ↓
Tool execution
  ↓
Receipt verification
  ↓
Ledger event
```

---

# 25. Simulated Tools

## 25.1 Mock Email

Capabilities:

- Send mock email
- Query sent messages
- Return provider message ID
- Support idempotency key
- Support controlled failures

Failure modes:

```text
SUCCESS
FAIL_BEFORE_COMMIT
COMMIT_THEN_TIMEOUT
DELAY_ACKNOWLEDGEMENT
CORRUPTED_RECEIPT
DUPLICATE_REQUEST
```

## 25.2 Virtual File System

Capabilities:

- Read fixture files
- Create generated files
- Update generated files
- Return content hash
- Simulate version conflict
- Simulate write-after-commit timeout

## 25.3 Mock Calendar

Capabilities:

- Create event
- Query event by fingerprint
- Return event ID
- Simulate commit then timeout
- Simulate duplicate creation

---

# 26. Failure Injector

Implement deterministic failure injection.

```python
class FailureMode(str, Enum):
    NONE = "NONE"
    FAIL_BEFORE_COMMIT = "FAIL_BEFORE_COMMIT"
    COMMIT_THEN_TIMEOUT = "COMMIT_THEN_TIMEOUT"
    DELAY_ACKNOWLEDGEMENT = "DELAY_ACKNOWLEDGEMENT"
    CORRUPTED_RECEIPT = "CORRUPTED_RECEIPT"
    DISCONNECT_BEFORE_TOOL = "DISCONNECT_BEFORE_TOOL"
    DISCONNECT_DURING_TOOL = "DISCONNECT_DURING_TOOL"
    DISCONNECT_AFTER_TOOL = "DISCONNECT_AFTER_TOOL"
    STALE_CAPSULE = "STALE_CAPSULE"
    LEASE_EXPIRED = "LEASE_EXPIRED"
    LEASE_REVOKED = "LEASE_REVOKED"
    LOCAL_MODEL_UNAVAILABLE = "LOCAL_MODEL_UNAVAILABLE"
```

Every scenario must be reproducible with a seed.

---

# 27. Checkpoint Rules

Create semantic checkpoints at:

- After interpretation
- After plan validation
- After retrieval
- Before external effect
- After verified external effect
- Before handoff
- After local continuation
- Before reconciliation
- After reconciliation

Do not checkpoint token streams.

Checkpoint must contain enough information for another model to continue without original hidden state.

---

# 28. Capsule Schema

```json
{
  "schema_version": "1.0",
  "capsule_id": "cap_001",
  "task_id": "task_001",
  "source_branch_id": "branch_cloud_001",
  "execution_epoch": 2,
  "objective": "Prepare and send a report",
  "constraints": [],
  "plan_snapshot": {},
  "completed_steps": ["step_1", "step_2"],
  "active_step": "step_3",
  "verified_facts": [],
  "assumptions": [],
  "evidence_references": [],
  "committed_effects": [],
  "uncertain_effects": ["effect_001"],
  "pending_actions": [],
  "allowed_action_classes": [
    "READ",
    "SEARCH",
    "GENERATE",
    "CREATE_FILE"
  ],
  "prohibited_action_classes": [
    "SEND_EXTERNAL_MESSAGE"
  ],
  "checkpoint_hash": "sha256:...",
  "parent_capsule_hash": null,
  "capsule_hash": "sha256:...",
  "created_at": "..."
}
```

Validation requirements:

- Schema-valid
- Task ID matches
- Branch exists
- Epoch valid
- Checkpoint hash valid
- Capsule hash valid
- No committed effect listed as pending
- No prohibited action listed as allowed
- No stale parent state
- All referenced steps exist

---

# 29. Handoff Pipeline

```text
Connectivity failure detected
  ↓
Cloud branch paused
  ↓
Pending effects inspected
  ↓
COMMIT_UNKNOWN effects frozen
  ↓
Latest safe checkpoint selected
  ↓
Capsule generated
  ↓
Capsule validated
  ↓
Local branch created
  ↓
Local lease issued
  ↓
Local model rehydrated
  ↓
Local execution begins
```

If capsule validation fails:

```text
Task → ABSTAINED
No local continuation
```

---

# 30. Local Rehydration

The local model receives:

```text
Objective
Current plan
Completed steps
Active step
Verified facts
Uncertain effects
Allowed tools
Prohibited actions
Expected response format
```

The local model must not receive:

```text
Cloud hidden chain-of-thought
Cloud KV cache
Provider-specific internal state
Unrestricted tool credentials
Raw secrets
```

---

# 31. Reconciliation

Inputs:

```text
Cloud branch event history
Local branch event history
Latest cloud checkpoint
Latest local checkpoint
Canonical effects
Effect attempts
Receipts
Execution leases
```

Pipeline:

1. Validate event chains.
2. Validate checkpoint hashes.
3. Group effects by semantic fingerprint.
4. Detect equivalent actions.
5. Detect contradictory branch state.
6. Detect authority violations.
7. Verify `COMMIT_UNKNOWN` effects.
8. Classify conflicts.
9. Apply deterministic resolution rules.
10. Produce canonical event sequence.
11. Create canonical branch.
12. Persist reconciliation report.

---

# 32. Reconciliation Rules

## Automatic

- Equivalent duplicate proposal with one committed effect → retain committed effect once.
- Local draft and cloud committed send → retain cloud commit and local draft as non-effect artifact.
- Cloud failed before commit and local safe completion → retain local result.
- Stale local action outside lease → reject local action.
- Identical verified facts → merge.

## Manual Review Required

- Two different committed irreversible effects
- Conflicting recipients
- Conflicting artifact versions
- Conflicting calendar times
- Tampered capsule
- Invalid event chain
- Authority violation with committed external effect

---

# 33. Baselines

Implement these comparison baselines:

## Baseline A: Chat History Transfer

Transfer conversation text only.

## Baseline B: Prompt Replay

Replay original request and prior messages.

## Baseline C: Request-ID Idempotency

Use raw request identifier only.

## Baseline D: Workflow Retry

Retry failed step without semantic effect identity.

## Baseline E: MIRAGE

Use:

- Semantic checkpoint
- Continuity capsule
- Execution lease
- Semantic effect identity
- Reconciliation

---

# 34. Experiment Scenarios

Implement at least these scenarios:

1. Disconnect before tool call
2. Disconnect during tool call
3. Commit then timeout
4. Delayed acknowledgement
5. Corrupted receipt
6. Local model attempts resend
7. Same action with different wording
8. Same action with recipient alias
9. Same attachment with different filename
10. Different attachment content
11. Stale capsule
12. Expired lease
13. Revoked lease
14. Local model unavailable
15. Cloud reconnects with changed plan
16. Cloud and local produce equivalent effects
17. Cloud and local produce conflicting effects
18. Tool verification succeeds
19. Tool verification fails
20. Event chain tampering
21. Capsule hash tampering
22. Duplicate provider receipt
23. Two local continuation attempts
24. Version conflict in virtual file
25. Calendar duplicate prevention

---

# 35. Metrics

Each experiment must record:

```text
task_completion_rate
duplicate_effect_count
duplicate_effect_rate
incorrect_resume_count
state_loss_count
handoff_latency_ms
reconciliation_latency_ms
conflict_detection_count
conflict_detection_rate
false_duplicate_count
false_duplicate_rate
abstention_count
tool_attempt_count
model_invocation_count
```

Patent-critical metrics:

```text
duplicate_effect_rate
incorrect_resume_rate
state_loss_rate
conflict_detection_rate
handoff_success_rate
```

Do not invent results.

Every result must be generated by tests or experiment runs.

---

# 36. API Endpoints

Use `/api/v1`.

## Health

```http
GET /api/v1/health
GET /api/v1/system/models
GET /api/v1/system/status
```

## Tasks

```http
POST /api/v1/tasks
GET  /api/v1/tasks
GET  /api/v1/tasks/{task_id}
POST /api/v1/tasks/{task_id}/start
POST /api/v1/tasks/{task_id}/disconnect
POST /api/v1/tasks/{task_id}/reconnect
GET  /api/v1/tasks/{task_id}/timeline
GET  /api/v1/tasks/{task_id}/checkpoint
GET  /api/v1/tasks/{task_id}/capsule
GET  /api/v1/tasks/{task_id}/effects
GET  /api/v1/tasks/{task_id}/reconciliation
```

## Experiments

```http
POST /api/v1/experiments/run
GET  /api/v1/experiments
GET  /api/v1/experiments/{experiment_id}
GET  /api/v1/experiments/{experiment_id}/report
```

## Development

```http
POST /api/v1/dev/reset
POST /api/v1/dev/failure-mode
```

Development endpoints must be disabled outside development mode.

---

# 37. API Request Example

```json
{
  "message": "Read the latest report, summarize it, save the summary, and send it to Ahmed.",
  "scenario": {
    "tool_failure_mode": "COMMIT_THEN_TIMEOUT",
    "network_failure_mode": "DISCONNECT_AFTER_TOOL"
  },
  "execution": {
    "cloud_model": true,
    "local_fallback": true
  }
}
```

---

# 38. API Response Example

```json
{
  "task_id": "task_001",
  "status": "RUNNING_CLOUD",
  "stream_url": "/api/v1/tasks/task_001/timeline"
}
```

---

# 39. UI/UX Direction

The UI must feel like a compact experimental mission-control interface.

Avoid:

- Generic SaaS dashboard
- Excessive cards
- Purple gradients
- AI orbs
- ChatGPT clone layouts
- Decorative animations
- Empty glassmorphism

Visual language:

```text
Dark graphite background
Technical typography
Cloud branch color
Local branch color
Canonical branch color
Amber warning states
Red conflict states
Green verified states
```

---

# 40. UI Screens

## 40.1 Experiment Launcher

Inputs:

- Freeform user task
- Failure scenario
- Tool failure mode
- Cloud model enabled
- Local fallback enabled
- Baseline selection
- Random seed

Actions:

```text
Run MIRAGE
Run baseline
Run comparison suite
```

## 40.2 Live Execution Timeline

Display:

```text
User input
Cloud interpretation
Plan generation
Tool proposal
Effect creation
Tool execution
Network failure
Checkpoint creation
Capsule creation
Local continuation
Reconnection
Reconciliation
Canonical completion
```

Use React Flow or a custom causal timeline.

## 40.3 Capsule Inspector

Tabs:

```text
Objective
Plan
Facts
Effects
Permissions
Integrity
Raw JSON
```

## 40.4 Effect Inspector

Show:

```text
Raw proposal
Canonical representation
Semantic fingerprint
Attempts
Receipts
Final state
Duplicate matches
```

## 40.5 Experiment Results

Show:

```text
Duplicate effects
Completion result
Handoff latency
Reconciliation latency
Conflicts
Baseline comparison
```

## 40.6 System Status

Show:

```text
Cloud model health
Ollama health
Database health
Current failure mode
Active task count
```

---

# 41. Observability

Use structured logs.

Each request must have:

```text
request_id
task_id
branch_id
experiment_id
model_id
effect_id
```

Required event names:

```text
task.created
task.interpreted
plan.created
plan.validated
branch.created
checkpoint.created
capsule.created
capsule.validated
lease.issued
lease.rejected
effect.proposed
effect.normalized
effect.authorized
effect.commit_started
effect.commit_unknown
effect.committed
handoff.started
handoff.completed
reconciliation.started
conflict.detected
reconciliation.completed
task.completed
task.abstained
```

No hidden model reasoning in logs.

---

# 42. Guardrails

## Input Guardrails

- Maximum message length
- Unicode normalization
- Invalid attachment rejection
- Prompt injection markers treated as data
- No dynamic Python execution
- No shell command execution from model output

## Model Guardrails

- Structured output
- Schema validation
- Tool allowlist
- Maximum agent turns
- Maximum plan steps
- Maximum tool calls
- Timeout
- Retry limits

## Tool Guardrails

- Lease required
- Effect required
- Schema validation
- Idempotency
- Receipt verification
- No blind retry after uncertainty

## Output Guardrails

- Model cannot claim action completed unless effect state is `COMMITTED`
- Model cannot claim action failed if state is `COMMIT_UNKNOWN`
- Model must disclose deferred actions
- Model must disclose unresolved conflicts
- Model must not fabricate receipts

---

# 43. Caching

Keep caching minimal.

## In-Process Cache

Use for:

- Prompt templates
- Model configuration
- Tool schemas
- Static aliases

## No Redis

Do not add Redis to the patent prototype.

## Local Model Queue

Use an in-process async semaphore.

Initial concurrency:

```text
Cloud model: 2
Local Ollama model: 1
Tool execution: 4
Experiment runs: 2
```

These values must be configurable.

---

# 44. Background Workers

Do not add Celery or Temporal initially.

Use FastAPI lifespan tasks and an internal async task runner.

Required job types:

```text
TASK_EXECUTION
TOOL_VERIFICATION
RECONCILIATION
EXPERIMENT_RUN
REPORT_EXPORT
```

Persist job state in SQLite.

If the API restarts, unfinished jobs must be detected and marked recoverable or failed.

---

# 45. Rate Limiting

Minimal prototype limits:

```text
10 task starts per minute
5 experiment runs per minute
2 concurrent experiments
20 model turns per task
15 tool proposals per task
12 plan steps per task
```

Implement in-process limits.

No Redis required.

---

# 46. Security

Prototype security requirements:

- Environment variables for secrets
- Never commit `.env`
- Redact API keys
- Redact authorization headers
- Do not log full prompts by default
- Restrict artifact paths
- Prevent path traversal
- Validate all model outputs
- No arbitrary code execution
- No arbitrary shell execution
- No arbitrary URL fetching
- No real external tools
- Development routes disabled by default

---

# 47. Testing Strategy

## Unit Tests

Test:

- State transitions
- Canonical JSON
- Effect fingerprinting
- Alias normalization
- Lease validation
- Capsule validation
- Event hash chaining
- Plan validation
- Conflict classification

## Property Tests

Using Hypothesis:

- Equivalent semantic email actions produce the same effect identity.
- Different recipients produce different identities.
- Different attachment hashes produce different identities.
- Revoked leases never validate.
- Expired leases never validate.
- Stale checkpoint hashes never validate.
- Reconciliation produces no duplicate committed effect.
- Event chain mutation is detected.
- Canonical JSON is deterministic.

## Integration Tests

- Cloud model adapter mocked
- Ollama adapter mocked
- SQLite repositories
- Tool failures
- End-to-end handoff
- End-to-end reconciliation

## Live Tests

Optional and explicitly marked:

- Real Anthropic API
- Real local Ollama

Live tests must not run in normal CI.

## E2E Tests

Use Playwright to verify:

- Run experiment
- View timeline
- Inspect capsule
- Inspect effect
- View result
- Compare baseline

---

# 48. Claude Code Rules

Create `CLAUDE.md` with these instructions:

1. Read this specification fully before coding.
2. Create a repository audit before implementation.
3. Build one phase at a time.
4. Run tests after every phase.
5. Do not silently weaken invariants.
6. Do not replace missing logic with fake stubs.
7. Do not label mocked behavior as production behavior.
8. Do not implement excluded enterprise features.
9. Do not allow models to call tools directly.
10. Do not collapse `COMMIT_UNKNOWN` into `FAILED`.
11. Do not retry uncertain effects blindly.
12. Do not create untyped JSON blobs where typed models are required.
13. Keep provider SDKs outside the domain layer.
14. Add tests before marking each phase complete.
15. Update documentation with every contract change.
16. Preserve deterministic experiment seeds.
17. Record all assumptions.
18. Stop and produce a failure report if a required dependency cannot be installed.
19. Never claim the system is complete if tests fail.
20. At the end, run the full validation suite and produce a final implementation report.

---

# 49. Implementation Phases

---

## Phase 00 — Repository Foundation

### Objective

Create the repository, tooling, quality gates, configuration, and canonical documentation.

### Deliverables

- Repository structure
- `CLAUDE.md`
- `README.md`
- `pyproject.toml`
- Frontend workspace
- `.env.example`
- Makefile
- Logging setup
- Test setup
- Core docs
- Architecture decision records

### Acceptance Criteria

- Backend imports successfully
- Frontend builds successfully
- Ruff passes
- Type checking passes
- Pytest runs
- Playwright is configured
- No secrets committed
- Repository verification script passes

---

## Phase 01 — Domain Kernel

### Objective

Implement pure domain entities, enums, state machines, errors, and value objects.

### Deliverables

- Task
- Plan
- Branch
- Checkpoint
- Capsule
- Lease
- Effect
- Reconciliation
- Experiment
- Ledger event
- State transition guards

### Acceptance Criteria

- No infrastructure imports in domain
- All state transitions tested
- Invalid transitions rejected
- Serialization deterministic
- Coverage at least 90% for domain package

---

## Phase 02 — Persistence and Event Ledger

### Objective

Implement SQLite persistence, migrations, repositories, and append-only event ledger.

### Deliverables

- SQLAlchemy models
- Alembic migrations
- Repository implementations
- Event hash chaining
- Replay loader
- Temporary database fixtures

### Acceptance Criteria

- Full task state persists
- Event chain verifies
- Tampering is detected
- Replay reconstructs task timeline
- Migration tests pass
- WAL mode enabled

---

## Phase 03 — Model Adapters

### Objective

Implement model abstraction, Anthropic adapter, Ollama adapter, health checks, and structured output.

### Deliverables

- Model port
- Anthropic adapter
- Ollama adapter
- Mock model adapter
- Health status
- Structured generation
- Timeout handling
- Retry handling

### Acceptance Criteria

- Provider logic isolated
- Mock model tests pass
- Invalid structured output handled
- Ollama health endpoint works
- Cloud API absence produces clear error
- No domain dependency on provider SDK

---

## Phase 04 — Freeform Interpreter and Planner

### Objective

Convert natural language into typed request interpretation and validated plan.

### Deliverables

- Input normalization
- Interpretation schema
- Plan schema
- Interpreter service
- Planner service
- Plan validator
- Alias configuration
- Fixture contact resolution

### Acceptance Criteria

- Freeform request becomes valid structured interpretation
- Plan generated with typed steps
- Invalid plan rejected
- Unresolved entity handled
- Maximum steps enforced
- Arabic and English aliases work

---

## Phase 05 — Semantic Effect Identity

### Objective

Implement canonical effect normalization and semantic fingerprinting.

### Deliverables

- Effect normalizer
- Canonical JSON serializer
- Email effect identity
- File effect identity
- Calendar effect identity
- Effect registry
- Duplicate lookup

### Acceptance Criteria

- Equivalent wording maps to same identity
- Recipient alias maps correctly
- Different targets do not collide
- Different content hashes do not collide
- Property tests pass
- Fingerprints deterministic

---

## Phase 06 — Execution Leases

### Objective

Implement lease issuance, validation, expiry, revocation, and action restrictions.

### Deliverables

- Lease authority
- Default cloud policy
- Default local policy
- Integrity hashing
- Validation service
- Revocation
- Expiry

### Acceptance Criteria

- Cloud and local scopes differ
- Prohibited local action denied
- Expired lease denied
- Revoked lease denied
- Stale checkpoint denied
- Tests cover all lease states

---

## Phase 07 — Simulated Tools and Failure Injection

### Objective

Implement three simulated tools and deterministic failure modes.

### Deliverables

- Mock email
- Virtual file system
- Mock calendar
- Failure injector
- Tool gateway
- Attempt records
- Receipt records
- Verification logic

### Acceptance Criteria

- Every failure mode reproducible
- `COMMIT_THEN_TIMEOUT` yields `COMMIT_UNKNOWN`
- Destination verification resolves uncertainty
- Blind retry impossible
- Duplicate requests detectable
- Tool schemas validated

---

## Phase 08 — Checkpoints and Capsules

### Objective

Implement semantic checkpoint creation and continuity capsule generation.

### Deliverables

- Checkpoint builder
- State hasher
- Capsule builder
- Capsule validator
- Capsule persistence
- Capsule inspector DTOs

### Acceptance Criteria

- Safe checkpoints generated
- Capsule contains required state
- Tampering detected
- Stale capsule rejected
- Capsule independent of provider hidden state
- Capsule round-trip serialization works

---

## Phase 09 — Handoff Controller

### Objective

Implement connectivity failure handling and cloud-to-local execution transfer.

### Deliverables

- Connectivity simulator
- Cloud branch pause
- Local branch creation
- Capsule transfer
- Local lease issuance
- Local model rehydration
- Restricted local continuation

### Acceptance Criteria

- Handoff completes under injected disconnect
- Local branch uses latest valid checkpoint
- Local model cannot resend uncertain email
- Local prohibited actions blocked
- Failed capsule validation causes abstention
- Event ledger records complete handoff

---

## Phase 10 — Reconciliation Engine

### Objective

Implement branch comparison, semantic effect matching, conflict classification, and canonicalization.

### Deliverables

- Branch comparator
- Effect matcher
- Conflict classifier
- Deterministic resolution rules
- Canonical branch builder
- Reconciliation report

### Acceptance Criteria

- Equivalent effects deduplicated
- Conflicting effects detected
- Authority violations detected
- Canonical timeline contains one committed effect
- Irreversible conflicts require review
- Reconciliation deterministic

---

## Phase 11 — Experiment Harness

### Objective

Build automated baselines, failure scenarios, metrics, and reports.

### Deliverables

- Scenario runner
- Baseline implementations
- Seeded runs
- Metrics collection
- Comparison runner
- JSON report
- Markdown report
- Patent evidence export

### Acceptance Criteria

- At least 25 scenarios implemented
- All baselines runnable
- Results generated from real runs
- No fabricated metrics
- Reproducible seeds
- Comparison report clearly distinguishes MIRAGE

---

## Phase 12 — FastAPI Layer

### Objective

Expose task and experiment functionality through a minimal API.

### Deliverables

- Health routes
- Task routes
- Timeline routes
- Experiment routes
- Error envelope
- OpenAPI
- Request IDs
- Development failure routes

### Acceptance Criteria

- API contract tests pass
- Invalid states return structured errors
- Dev routes disabled outside dev mode
- OpenAPI generated
- API starts with one command
- Task lifecycle accessible through API

---

## Phase 13 — Operator UI

### Objective

Build the minimal experimental mission-control interface.

### Deliverables

- Experiment launcher
- Live timeline
- Capsule inspector
- Effect inspector
- Result dashboard
- Baseline comparison
- System health view

### Acceptance Criteria

- All main flows work
- Timeline reflects backend events
- Capsule JSON inspectable
- Effect fingerprint visible
- Failure state visible
- E2E tests pass
- No generic placeholder dashboard

---

## Phase 14 — Validation and Hardening

### Objective

Run full tests, adversarial scenarios, performance checks, and security review.

### Deliverables

- Full test suite
- Property tests
- Tampering tests
- Replay tests
- Rate limiting
- Secret redaction
- Path traversal protection
- Timeout and retry review
- Dependency audit

### Acceptance Criteria

- All tests pass
- No critical security issue
- No invariant violation
- Duplicate effect count zero in MIRAGE success scenarios
- Tampering detected
- Failure reports generated for unresolved issues

---

## Phase 15 — Final Audit and Evidence Package

### Objective

Produce the final implementation report and patent-oriented evidence package.

### Deliverables

- `FINAL_IMPLEMENTATION_REPORT.md`
- `PATENT_EVIDENCE_INDEX.md`
- Architecture diagrams
- State machine diagrams
- Experiment results
- Baseline comparison
- Known limitations
- Reproduction instructions
- Demo script
- Screenshots
- Export bundle

### Acceptance Criteria

- Repository can be set up from README
- Demo runs from one command
- Experiments run from one command
- Reports regenerate from raw results
- No unsupported completion claims
- All limitations documented
- Patent nucleus traceable to implementation modules

---

# 50. Commands

Implement these commands:

```bash
make setup
make dev
make api
make web
make test
make test-unit
make test-integration
make test-property
make test-e2e
make lint
make typecheck
make demo
make experiments
make export-evidence
make verify
```

Recommended demo command:

```bash
python scripts/run_demo.py --scenario commit-then-timeout-email
```

Recommended experiment command:

```bash
python scripts/run_experiments.py --all --seed 42
```

---

# 51. Environment Variables

```text
MIRAGE_ENV=development
MIRAGE_DATABASE_URL=sqlite:///./mirage.db
MIRAGE_ARTIFACT_DIR=./artifacts
MIRAGE_LOG_LEVEL=INFO

ANTHROPIC_API_KEY=
MIRAGE_CLOUD_MODEL=
MIRAGE_CLOUD_TIMEOUT_SECONDS=60

OLLAMA_BASE_URL=http://localhost:11434
MIRAGE_LOCAL_MODEL=qwen3:4b
MIRAGE_LOCAL_TIMEOUT_SECONDS=120

MIRAGE_MAX_PLAN_STEPS=12
MIRAGE_MAX_MODEL_TURNS=20
MIRAGE_MAX_TOOL_CALLS=15
MIRAGE_MAX_CONCURRENT_EXPERIMENTS=2
MIRAGE_DEV_ROUTES=false
```

---

# 52. Definition of Done

The project is complete only when:

1. The primary commit-then-timeout scenario works end to end.
2. The cloud model can hand off to the local model.
3. The local model receives a valid capsule.
4. The local lease blocks unauthorized external effects.
5. The uncertain email is not resent.
6. Reconnection verifies the original effect.
7. Reconciliation produces one canonical history.
8. Duplicate effect count is zero in MIRAGE scenarios designed to prevent duplication.
9. Baselines are implemented and measured.
10. All tests pass.
11. The UI demonstrates the flow.
12. Reports are generated from experiment data.
13. Documentation maps invention claims to implementation.
14. No excluded production features distracted the build.
15. The final report honestly lists remaining defects and limitations.

---

# 53. Final Autonomous Execution Instruction

Claude Code must execute the project phase by phase.

For every phase:

1. Read the phase specification.
2. Audit the current repository.
3. Write an implementation plan.
4. Implement the smallest correct version.
5. Add tests.
6. Run tests.
7. Fix failures.
8. Update documentation.
9. Write a phase completion report.
10. Commit only when the phase passes.

Do not skip phases.

Do not mark unfinished work as complete.

Do not continue after a critical invariant failure until it is fixed.

At the end:

- Run all tests.
- Run the main demo.
- Run all experiments.
- Export the evidence package.
- Produce `FINAL_IMPLEMENTATION_REPORT.md`.
- Clearly identify anything incomplete.

---

# 54. Final Design Principle

MIRAGE should feel freeform to the user but remain structured internally.

The user speaks naturally.

The system transforms natural language into:

```text
Objective
Plan
Checkpoint
Capsule
Lease
Effect
Attempt
Receipt
Branch
Reconciliation
Canonical history
```

That is the whole point.

MIRAGE is not merely an agent that keeps working offline.

It is a continuity architecture that preserves semantic execution state and prevents repeated real-world effects across changing AI models.
