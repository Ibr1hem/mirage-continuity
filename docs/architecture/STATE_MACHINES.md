# State Machines

Canonical source: `MIRAGE_MASTER_IMPLEMENTATION_SPEC.md` section 10.
Implemented in Phase 01 (`mirage.domain.task`, `mirage.domain.effect`,
`mirage.domain.lease`, `mirage.domain.branch`, `mirage.domain.reconciliation`,
`mirage.domain.experiment`, `mirage.domain.plan`), each with an explicit
`*_TRANSITIONS: dict[Enum, frozenset[Enum]]` map and a shared guard
(`mirage.domain.value_objects.guard_transition`) that raises
`InvalidStateTransitionError` on any move not present in the map. Verified by
`tests/unit/test_domain_*.py` (directed cases) and
`tests/property/test_domain_state_machines.py` (Hypothesis: every
(current, target) pair is checked against the table).

## Task

The spec presents the happy path as one linear chain. Because checkpoints
are taken at many points (spec section 27) — not only immediately before
handoff — `CHECKPOINTING` had to be modeled as re-enterable rather than a
one-way step. The implemented map is a strict superset of the documented
chain:

```text
CREATED           → INTERPRETING | CANCELLED
INTERPRETING      → PLANNING | ABSTAINED | FAILED | CANCELLED
PLANNING          → RUNNING_CLOUD | ABSTAINED | FAILED | CANCELLED
RUNNING_CLOUD     → CHECKPOINTING | COMPLETED | FAILED | CANCELLED
CHECKPOINTING     → RUNNING_CLOUD | HANDOFF_PENDING | RUNNING_LOCAL
                    | RECONCILING | COMPLETED | FAILED | CANCELLED
HANDOFF_PENDING   → RUNNING_LOCAL | ABSTAINED | FAILED | CANCELLED
RUNNING_LOCAL     → CHECKPOINTING | RECONNECTING | ABSTAINED | FAILED | CANCELLED
RECONNECTING      → RECONCILING | FAILED | CANCELLED
RECONCILING       → CHECKPOINTING | COMPLETED | FAILED | CANCELLED

Terminal (no outgoing edges): COMPLETED, FAILED, ABSTAINED, CANCELLED
```

This still executes the exact documented happy path
(`CREATED → INTERPRETING → PLANNING → RUNNING_CLOUD → CHECKPOINTING →
HANDOFF_PENDING → RUNNING_LOCAL → RECONNECTING → RECONCILING → COMPLETED`)
and additionally supports: multiple checkpoints during cloud/local execution
without forcing a handoff, abstention exactly where the spec calls for it
(failed interpretation/planning, failed capsule validation at handoff,
unavailable local model), and cancellation from any non-terminal state.

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> INTERPRETING
    CREATED --> CANCELLED
    INTERPRETING --> PLANNING
    INTERPRETING --> ABSTAINED
    INTERPRETING --> FAILED
    INTERPRETING --> CANCELLED
    PLANNING --> RUNNING_CLOUD
    PLANNING --> ABSTAINED
    PLANNING --> FAILED
    PLANNING --> CANCELLED
    RUNNING_CLOUD --> CHECKPOINTING
    RUNNING_CLOUD --> COMPLETED
    RUNNING_CLOUD --> FAILED
    RUNNING_CLOUD --> CANCELLED
    CHECKPOINTING --> RUNNING_CLOUD
    CHECKPOINTING --> HANDOFF_PENDING
    CHECKPOINTING --> RUNNING_LOCAL
    CHECKPOINTING --> RECONCILING
    CHECKPOINTING --> COMPLETED
    CHECKPOINTING --> FAILED
    CHECKPOINTING --> CANCELLED
    HANDOFF_PENDING --> RUNNING_LOCAL
    HANDOFF_PENDING --> ABSTAINED
    HANDOFF_PENDING --> FAILED
    HANDOFF_PENDING --> CANCELLED
    RUNNING_LOCAL --> CHECKPOINTING
    RUNNING_LOCAL --> RECONNECTING
    RUNNING_LOCAL --> ABSTAINED
    RUNNING_LOCAL --> FAILED
    RUNNING_LOCAL --> CANCELLED
    RECONNECTING --> RECONCILING
    RECONNECTING --> FAILED
    RECONNECTING --> CANCELLED
    RECONCILING --> CHECKPOINTING
    RECONCILING --> COMPLETED
    RECONCILING --> FAILED
    RECONCILING --> CANCELLED
    COMPLETED --> [*]
    FAILED --> [*]
    ABSTAINED --> [*]
    CANCELLED --> [*]
```

## Effect

```text
PROPOSED            → NORMALIZED | REJECTED
NORMALIZED           → AUTHORIZED | REJECTED
AUTHORIZED           → COMMITTING | REJECTED
COMMITTING           → COMMITTED | COMMIT_UNKNOWN | FAILED
COMMIT_UNKNOWN       → COMMITTED | FAILED | COMPENSATION_REQUIRED
COMPENSATION_REQUIRED → COMPENSATED

Terminal: COMMITTED, REJECTED, FAILED, COMPENSATED
```

`COMMIT_UNKNOWN` has no edge back into `COMMITTING` — this is what makes
blind retry structurally impossible (invariant 6), and `COMMITTED` has no
outgoing edges at all (invariant 11). `REJECTED` is reachable from
`PROPOSED`/`NORMALIZED`/`AUTHORIZED` to model a proposal being rejected
during plan/lease/duplicate validation, before any attempt is made.

```mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> NORMALIZED
    PROPOSED --> REJECTED
    NORMALIZED --> AUTHORIZED
    NORMALIZED --> REJECTED
    AUTHORIZED --> COMMITTING
    AUTHORIZED --> REJECTED
    COMMITTING --> COMMITTED
    COMMITTING --> COMMIT_UNKNOWN
    COMMITTING --> FAILED
    COMMIT_UNKNOWN --> COMMITTED
    COMMIT_UNKNOWN --> FAILED
    COMMIT_UNKNOWN --> COMPENSATION_REQUIRED
    COMPENSATION_REQUIRED --> COMPENSATED
    COMMITTED --> [*]
    REJECTED --> [*]
    FAILED --> [*]
    COMPENSATED --> [*]
    note right of COMMIT_UNKNOWN
        No edge back to COMMITTING:
        blind retry is structurally
        impossible (invariant 6)
    end note
    note right of COMMITTED
        Zero outgoing edges:
        terminal, no exceptions
        (invariant 11)
    end note
```

## Lease

```text
ACTIVE → EXPIRED | REVOKED | CONSUMED | INVALID

Terminal: EXPIRED, REVOKED, CONSUMED, INVALID (all — invariant 7)
```

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> EXPIRED
    ACTIVE --> REVOKED
    ACTIVE --> CONSUMED
    ACTIVE --> INVALID
    EXPIRED --> [*]
    REVOKED --> [*]
    CONSUMED --> [*]
    INVALID --> [*]
    note right of ACTIVE
        Every non-ACTIVE state is
        terminal - no path back to
        ACTIVE (invariant 7: a revoked
        lease can never revalidate)
    end note
```

## Reconciliation

```text
CREATED                 → VALIDATING_BRANCHES | FAILED
VALIDATING_BRANCHES      → MATCHING_EFFECTS | FAILED
MATCHING_EFFECTS         → CLASSIFYING_CONFLICTS | FAILED
CLASSIFYING_CONFLICTS    → RESOLVING | MANUAL_REVIEW_REQUIRED | FAILED
RESOLVING                → CANONICALIZING | MANUAL_REVIEW_REQUIRED | FAILED
CANONICALIZING           → COMPLETED | FAILED

Terminal: COMPLETED, FAILED, MANUAL_REVIEW_REQUIRED
```

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> VALIDATING_BRANCHES
    CREATED --> FAILED
    VALIDATING_BRANCHES --> MATCHING_EFFECTS
    VALIDATING_BRANCHES --> FAILED
    MATCHING_EFFECTS --> CLASSIFYING_CONFLICTS
    MATCHING_EFFECTS --> FAILED
    CLASSIFYING_CONFLICTS --> RESOLVING
    CLASSIFYING_CONFLICTS --> MANUAL_REVIEW_REQUIRED
    CLASSIFYING_CONFLICTS --> FAILED
    RESOLVING --> CANONICALIZING
    RESOLVING --> MANUAL_REVIEW_REQUIRED
    RESOLVING --> FAILED
    CANONICALIZING --> COMPLETED
    CANONICALIZING --> FAILED
    COMPLETED --> [*]
    FAILED --> [*]
    MANUAL_REVIEW_REQUIRED --> [*]
    note right of MANUAL_REVIEW_REQUIRED
        Canonicalization is never
        reached from here - an
        unresolved conflict is never
        silently merged (invariant 13)
    end note
```

## Branch (not in spec section 10, required by the `status` field in 9.4)

```text
ACTIVE → PAUSED | CLOSED
PAUSED → ACTIVE | CLOSED

Terminal: CLOSED
```

## PlanStep (not in spec section 10, required by the `status` field in 9.3)

```text
PENDING     → IN_PROGRESS | SKIPPED | FAILED
IN_PROGRESS → COMPLETED | FAILED

Terminal: COMPLETED, FAILED, SKIPPED
```

## ExperimentRun (not in spec section 10, required by the `status` field in 9.12)

```text
PENDING → RUNNING
RUNNING → COMPLETED | FAILED

Terminal: COMPLETED, FAILED
```
