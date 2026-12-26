"""CanonicalEffect and EffectAttempt entities, effect state machine
(spec sections 9.8, 9.9, 10.2).

`canonical_target` / `canonical_payload` are typed as `dict[str, Any]`
because their shape is effect-type-specific (email recipients vs. file path
vs. calendar time) — Phase 05 (`mirage.execution.effect_normalizer`)
produces these dicts via per-effect-type validated normalizers before a
`CanonicalEffect` is constructed; the domain layer stores the resulting
normalized structure as opaque data.

The transition map enforces the invariants that matter most here (spec
section 3): a `COMMITTED` effect has no outgoing transitions (11); there is
no transition from `COMMIT_UNKNOWN` back into `COMMITTING` (6 — no blind
retry) and no transition from `COMMIT_UNKNOWN` directly collapsing into
`FAILED` without it being an explicit, distinct choice alongside
`COMPENSATION_REQUIRED` (5).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from mirage.domain.enums import EffectAttemptStatus, EffectState, EffectType
from mirage.domain.value_objects import guard_transition, new_id

EFFECT_TRANSITIONS: dict[EffectState, frozenset[EffectState]] = {
    EffectState.PROPOSED: frozenset({EffectState.NORMALIZED, EffectState.REJECTED}),
    EffectState.NORMALIZED: frozenset({EffectState.AUTHORIZED, EffectState.REJECTED}),
    EffectState.AUTHORIZED: frozenset({EffectState.COMMITTING, EffectState.REJECTED}),
    EffectState.COMMITTING: frozenset(
        {EffectState.COMMITTED, EffectState.COMMIT_UNKNOWN, EffectState.FAILED}
    ),
    EffectState.COMMIT_UNKNOWN: frozenset(
        {EffectState.COMMITTED, EffectState.FAILED, EffectState.COMPENSATION_REQUIRED}
    ),
    EffectState.COMMITTED: frozenset(),
    EffectState.REJECTED: frozenset(),
    EffectState.FAILED: frozenset(),
    EffectState.COMPENSATION_REQUIRED: frozenset({EffectState.COMPENSATED}),
    EffectState.COMPENSATED: frozenset(),
}


class CanonicalEffect(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    task_id: str
    logical_action_id: str
    effect_type: EffectType
    canonical_target: dict[str, Any] = Field(default_factory=dict)
    canonical_payload: dict[str, Any] = Field(default_factory=dict)
    semantic_fingerprint: str
    checkpoint_hash: str | None = None
    execution_epoch: int
    state: EffectState = EffectState.PROPOSED
    created_at: datetime
    updated_at: datetime

    @classmethod
    def create(
        cls,
        task_id: str,
        logical_action_id: str,
        effect_type: EffectType,
        canonical_target: dict[str, Any],
        canonical_payload: dict[str, Any],
        semantic_fingerprint: str,
        execution_epoch: int,
        now: datetime,
        checkpoint_hash: str | None = None,
    ) -> CanonicalEffect:
        return cls(
            id=new_id(),
            task_id=task_id,
            logical_action_id=logical_action_id,
            effect_type=effect_type,
            canonical_target=canonical_target,
            canonical_payload=canonical_payload,
            semantic_fingerprint=semantic_fingerprint,
            checkpoint_hash=checkpoint_hash,
            execution_epoch=execution_epoch,
            created_at=now,
            updated_at=now,
        )

    def transition_to(self, target: EffectState, now: datetime) -> CanonicalEffect:
        guard_transition("CanonicalEffect", self.state, target, EFFECT_TRANSITIONS)
        return self.model_copy(update={"state": target, "updated_at": now})

    @property
    def is_terminal(self) -> bool:
        return len(EFFECT_TRANSITIONS[self.state]) == 0


class EffectAttempt(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    effect_id: str
    branch_id: str
    lease_id: str
    attempt_number: int
    request_payload: dict[str, Any] = Field(default_factory=dict)
    request_hash: str
    provider_request_id: str | None = None
    status: EffectAttemptStatus = EffectAttemptStatus.STARTED
    started_at: datetime
    completed_at: datetime | None = None
    error_code: str | None = None

    @classmethod
    def create(
        cls,
        effect_id: str,
        branch_id: str,
        lease_id: str,
        attempt_number: int,
        request_payload: dict[str, Any],
        request_hash: str,
        now: datetime,
    ) -> EffectAttempt:
        return cls(
            id=new_id(),
            effect_id=effect_id,
            branch_id=branch_id,
            lease_id=lease_id,
            attempt_number=attempt_number,
            request_payload=request_payload,
            request_hash=request_hash,
            started_at=now,
        )

    def complete(
        self,
        status: EffectAttemptStatus,
        now: datetime,
        provider_request_id: str | None = None,
        error_code: str | None = None,
    ) -> EffectAttempt:
        return self.model_copy(
            update={
                "status": status,
                "completed_at": now,
                "provider_request_id": provider_request_id or self.provider_request_id,
                "error_code": error_code,
            }
        )


class EffectReceipt(BaseModel):
    """A provider-issued receipt for an attempt, and whether it has been
    verified against the provider's own record (invariant 12: every
    committed effect must have a verifiable receipt or explicit unresolved
    status)."""

    model_config = ConfigDict(frozen=True)

    id: str
    effect_id: str
    attempt_id: str
    provider_reference: str | None
    receipt_payload: dict[str, Any] = Field(default_factory=dict)
    verified: bool = False
    verified_at: datetime | None = None
    created_at: datetime

    @classmethod
    def create(
        cls,
        effect_id: str,
        attempt_id: str,
        receipt_payload: dict[str, Any],
        now: datetime,
        provider_reference: str | None = None,
    ) -> EffectReceipt:
        return cls(
            id=new_id(),
            effect_id=effect_id,
            attempt_id=attempt_id,
            provider_reference=provider_reference,
            receipt_payload=receipt_payload,
            created_at=now,
        )

    def mark_verified(self, now: datetime) -> EffectReceipt:
        return self.model_copy(update={"verified": True, "verified_at": now})
