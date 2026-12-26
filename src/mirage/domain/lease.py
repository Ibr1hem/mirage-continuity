"""ExecutionLease entity and state machine (spec sections 9.7, 22).

Policy (default cloud/local scopes, binding rules) lives in
`mirage.execution.lease_authority` (Phase 06). This module only defines the
typed shape and the terminal-state guarantee required by invariant 7
(spec section 3): "A revoked lease can never become valid again." Every
non-ACTIVE status here is terminal — there is no path back to ACTIVE.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from mirage.domain.enums import ActionClass, LeaseStatus
from mirage.domain.value_objects import guard_transition, new_id

LEASE_TRANSITIONS: dict[LeaseStatus, frozenset[LeaseStatus]] = {
    LeaseStatus.ACTIVE: frozenset(
        {
            LeaseStatus.EXPIRED,
            LeaseStatus.REVOKED,
            LeaseStatus.CONSUMED,
            LeaseStatus.INVALID,
        }
    ),
    LeaseStatus.EXPIRED: frozenset(),
    LeaseStatus.REVOKED: frozenset(),
    LeaseStatus.CONSUMED: frozenset(),
    LeaseStatus.INVALID: frozenset(),
}


class ExecutionLease(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    task_id: str
    branch_id: str
    execution_epoch: int
    checkpoint_hash: str
    allowed_action_classes: tuple[ActionClass, ...]
    prohibited_action_classes: tuple[ActionClass, ...] = ()
    allowed_tool_names: tuple[str, ...] = ()
    max_tool_calls: int
    max_external_effects: int
    expires_at: datetime
    nonce: str
    status: LeaseStatus = LeaseStatus.ACTIVE
    integrity_hash: str
    created_at: datetime
    revoked_at: datetime | None = None

    @classmethod
    def create(
        cls,
        task_id: str,
        branch_id: str,
        execution_epoch: int,
        checkpoint_hash: str,
        allowed_action_classes: tuple[ActionClass, ...],
        max_tool_calls: int,
        max_external_effects: int,
        expires_at: datetime,
        integrity_hash: str,
        now: datetime,
        prohibited_action_classes: tuple[ActionClass, ...] = (),
        allowed_tool_names: tuple[str, ...] = (),
    ) -> ExecutionLease:
        return cls(
            id=new_id(),
            task_id=task_id,
            branch_id=branch_id,
            execution_epoch=execution_epoch,
            checkpoint_hash=checkpoint_hash,
            allowed_action_classes=allowed_action_classes,
            prohibited_action_classes=prohibited_action_classes,
            allowed_tool_names=allowed_tool_names,
            max_tool_calls=max_tool_calls,
            max_external_effects=max_external_effects,
            expires_at=expires_at,
            nonce=new_id(),
            integrity_hash=integrity_hash,
            created_at=now,
        )

    def transition_to(self, target: LeaseStatus, now: datetime) -> ExecutionLease:
        guard_transition("ExecutionLease", self.status, target, LEASE_TRANSITIONS)
        updates: dict[str, object] = {"status": target}
        if target == LeaseStatus.REVOKED:
            updates["revoked_at"] = now
        return self.model_copy(update=updates)

    def is_expired(self, now: datetime) -> bool:
        return now >= self.expires_at

    @property
    def is_active(self) -> bool:
        return self.status == LeaseStatus.ACTIVE
