# Invention Nucleus

Source of truth: `MIRAGE_MASTER_IMPLEMENTATION_SPEC.md`, sections 1–3. This
document maps the invention nucleus to implementation modules as they are
built, so the mapping stays traceable for patent evidence (Phase 15).

## Central technical distinction

MIRAGE does not transfer chat history as execution state. It transfers a
**typed semantic state representation** that separates:

- verified facts
- plan progress
- pending work
- uncertain effects
- permissions
- causal authority

## The five components

| # | Component | Purpose | Primary modules |
|---|-----------|---------|------------------|
| 1 | Semantic Checkpoint | A point-in-time, typed snapshot of task progress independent of any model's hidden state | `mirage.domain.checkpoint`, `mirage.continuity.checkpoint_builder`, `mirage.continuity.state_hasher` |
| 2 | Model-Independent Continuity Capsule | The transferable unit handed from one model/branch to another; contains only what a new model needs to safely continue | `mirage.domain.capsule`, `mirage.continuity.capsule_builder`, `mirage.continuity.capsule_validator`, `mirage.continuity.rehydrator` |
| 3 | Execution Lease | A scoped, expiring, revocable grant of authority to attempt specific action classes/tools in a specific causal epoch | `mirage.domain.lease`, `mirage.execution.lease_authority` |
| 4 | Canonical Semantic Effect Identity | A fingerprint of an external effect's *intended meaning* (recipient, purpose, content), invariant to wording/model/attempt | `mirage.domain.effect`, `mirage.execution.effect_normalizer`, `mirage.execution.effect_identity` |
| 5 | Branch Reconciliation Engine | Deterministic merge of cloud and local execution branches into one canonical timeline without duplicating or silently dropping effects | `mirage.domain.branch`, `mirage.domain.reconciliation`, `mirage.reconciliation.*` |

## Core technical problem being solved

When an AI agent changes models after a connection failure, the receiving
model may not know which actions occurred, which were merely proposed, which
may have committed without acknowledgement, which state was verified vs.
inferred, which tools remain authorized, which external effects must not be
repeated, and which branch becomes authoritative after reconnection. Ordinary
chat replay and ordinary request-ID idempotency are both insufficient because
two different models can express the same intended effect with different
wording, and acknowledgements can be lost mid-flight (`COMMIT_UNKNOWN`).

## Status

This document is updated as each phase lands its corresponding modules. See
`docs/implementation/PHASE_XX_*.md` for phase-by-phase implementation
evidence and `docs/invention/PATENT_EVIDENCE_INDEX.md` for the full
claim-to-code traceability table (finalized in Phase 15).
