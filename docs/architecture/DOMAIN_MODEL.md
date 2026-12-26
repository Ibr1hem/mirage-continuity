# Domain Model

Canonical entity field lists are defined in
`MIRAGE_MASTER_IMPLEMENTATION_SPEC.md` section 9. This document tracks where
each entity is implemented and any deviations, added during Phase 01.

## Entities

All entities are immutable Pydantic v2 models (`ConfigDict(frozen=True)`).
Stateful entities expose a `transition_to(...)` method that validates the
move through `mirage.domain.value_objects.guard_transition` against an
explicit `*_TRANSITIONS` map and returns a new instance
(`model_copy(update=...)`); invalid moves raise `InvalidStateTransitionError`.

| Entity | Spec section | Module | Notes |
|---|---|---|---|
| Task | 9.1 | `mirage.domain.task` | State machine is a superset of the spec's linear happy path — see the module docstring for why (checkpoints recur across cloud/local/reconciliation phases, so `CHECKPOINTING` must be re-enterable, not a one-way step) |
| Plan / PlanStep | 9.2 / 9.3 | `mirage.domain.plan` | `PlanStep` has its own small status machine (PENDING → IN_PROGRESS → COMPLETED/FAILED, PENDING → SKIPPED) |
| ExecutionBranch | 9.4 | `mirage.domain.branch` | `BranchStatus` (ACTIVE/PAUSED/CLOSED) is not in spec section 16's enum list but is required by the `status` field in 9.4; CLOSED is terminal |
| Checkpoint | 9.5 | `mirage.domain.checkpoint` | No state machine — immutable snapshot; `state_hash` is opaque here, computed in Phase 08 |
| ContinuityCapsule | 9.6 | `mirage.domain.capsule` | `plan_snapshot` is typed as the real `Plan` model (not a raw dict) per CLAUDE.md rule 12 |
| ExecutionLease | 9.7 | `mirage.domain.lease` | Every non-ACTIVE status is terminal — enforces invariant 7 structurally, not just procedurally |
| CanonicalEffect | 9.8 | `mirage.domain.effect` | `canonical_target`/`canonical_payload` are `dict[str, Any]` — shape is effect-type-specific, populated by Phase 05's normalizer |
| EffectAttempt | 9.9 | `mirage.domain.effect` | No state machine — `EffectAttemptStatus` is set once via `complete(...)` |
| LedgerEvent | 9.10 | `mirage.domain.events` | Append-only; hash chaining computed in Phase 02 |
| ReconciliationRun | 9.11 | `mirage.domain.reconciliation` | `conflicts` is a tuple of typed `ReconciliationConflict`, not raw dicts |
| ExperimentRun | 9.12 | `mirage.domain.experiment` | `configuration`/`metrics`/`result` stay open dicts — populated only from real run data (Phase 11), never fabricated |

## Value objects and enums

Shared enums (task/effect/lease status, risk level, action class, conflict
type, branch type, failure mode, event type) live in `mirage.domain.enums`.
Cross-cutting value objects (e.g. content hashes, semantic fingerprints)
live in `mirage.domain.value_objects`.

## Invariants enforced at the domain layer

See `CLAUDE.md` and spec section 3 for the full list of 20 invariants. Domain
state machines (`Task`, `CanonicalEffect`, `ReconciliationRun`) must reject
invalid transitions by raising domain errors defined in `mirage.domain.errors`
— they must never silently ignore an invalid transition.
