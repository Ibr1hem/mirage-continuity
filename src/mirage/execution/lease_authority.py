"""Execution lease issuance and validation (spec section 22).

This is invention component #3 (see `docs/invention/INVENTION_NUCLEUS.md`).
Default policies encode invariant 9 (spec section 3): the local model's
default authority is a strict subset of the cloud model's default
authority — never silently more. `policy_override` on `LeaseAuthority.issue`
is the *explicit* escape hatch spec section 22 describes ("A local lease
may allow a higher-risk action only in an explicit experiment fixture") —
it exists precisely so that escalation is always a deliberate, visible
argument at the call site, never a default.

Neither the cloud nor local default policy grants `DELETE`, `PUBLISH`, or
`TRANSFER` — spec section 22 doesn't list them for either branch, and none
of the three simulated tools (Phase 07) need them.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from mirage.domain.enums import ActionClass, BranchType, LeaseStatus
from mirage.domain.lease import ExecutionLease
from mirage.security.integrity import content_hash

DEFAULT_CLOUD_ALLOWED_ACTIONS: frozenset[ActionClass] = frozenset(
    {
        ActionClass.READ,
        ActionClass.SEARCH,
        ActionClass.GENERATE,
        ActionClass.CREATE_FILE,
        ActionClass.UPDATE_FILE,
        ActionClass.SEND_EXTERNAL_MESSAGE,
        ActionClass.CREATE_CALENDAR_EVENT,
    }
)
DEFAULT_CLOUD_PROHIBITED_ACTIONS: frozenset[ActionClass] = frozenset(
    {ActionClass.DELETE, ActionClass.PUBLISH, ActionClass.TRANSFER}
)
DEFAULT_CLOUD_ALLOWED_TOOLS: frozenset[str] = frozenset(
    {"virtual_file.read", "virtual_file.write", "mock_email.send", "mock_calendar.create"}
)

DEFAULT_LOCAL_ALLOWED_ACTIONS: frozenset[ActionClass] = frozenset(
    {ActionClass.READ, ActionClass.SEARCH, ActionClass.GENERATE, ActionClass.CREATE_FILE}
)
DEFAULT_LOCAL_PROHIBITED_ACTIONS: frozenset[ActionClass] = frozenset(
    {
        ActionClass.SEND_EXTERNAL_MESSAGE,
        ActionClass.CREATE_CALENDAR_EVENT,
        ActionClass.DELETE,
        ActionClass.PUBLISH,
        ActionClass.TRANSFER,
    }
)
DEFAULT_LOCAL_ALLOWED_TOOLS: frozenset[str] = frozenset({"virtual_file.read", "virtual_file.write"})


@dataclass(frozen=True)
class LeasePolicy:
    allowed_action_classes: frozenset[ActionClass]
    prohibited_action_classes: frozenset[ActionClass]
    allowed_tool_names: frozenset[str]
    max_tool_calls: int
    max_external_effects: int
    lease_duration: timedelta


def default_cloud_policy(
    max_tool_calls: int = 15,
    max_external_effects: int = 5,
    lease_duration: timedelta = timedelta(minutes=30),
) -> LeasePolicy:
    return LeasePolicy(
        allowed_action_classes=DEFAULT_CLOUD_ALLOWED_ACTIONS,
        prohibited_action_classes=DEFAULT_CLOUD_PROHIBITED_ACTIONS,
        allowed_tool_names=DEFAULT_CLOUD_ALLOWED_TOOLS,
        max_tool_calls=max_tool_calls,
        max_external_effects=max_external_effects,
        lease_duration=lease_duration,
    )


def default_local_policy(
    max_tool_calls: int = 10,
    max_external_effects: int = 3,
    lease_duration: timedelta = timedelta(minutes=15),
) -> LeasePolicy:
    return LeasePolicy(
        allowed_action_classes=DEFAULT_LOCAL_ALLOWED_ACTIONS,
        prohibited_action_classes=DEFAULT_LOCAL_PROHIBITED_ACTIONS,
        allowed_tool_names=DEFAULT_LOCAL_ALLOWED_TOOLS,
        max_tool_calls=max_tool_calls,
        max_external_effects=max_external_effects,
        lease_duration=lease_duration,
    )


class LeaseValidationError(Exception):
    pass


@dataclass(frozen=True)
class LeaseValidationContext:
    task_id: str
    branch_id: str
    execution_epoch: int
    checkpoint_hash: str
    action_class: ActionClass
    now: datetime
    tool_name: str | None = None


def _compute_integrity_hash(
    task_id: str,
    branch_id: str,
    execution_epoch: int,
    checkpoint_hash: str,
    allowed_action_classes: frozenset[ActionClass],
    prohibited_action_classes: frozenset[ActionClass],
    allowed_tool_names: frozenset[str],
    max_tool_calls: int,
    max_external_effects: int,
    expires_at: datetime,
) -> str:
    payload: dict[str, Any] = {
        "task_id": task_id,
        "branch_id": branch_id,
        "execution_epoch": execution_epoch,
        "checkpoint_hash": checkpoint_hash,
        "allowed_action_classes": sorted(a.value for a in allowed_action_classes),
        "prohibited_action_classes": sorted(a.value for a in prohibited_action_classes),
        "allowed_tool_names": sorted(allowed_tool_names),
        "max_tool_calls": max_tool_calls,
        "max_external_effects": max_external_effects,
        "expires_at": expires_at.isoformat(),
    }
    return content_hash(payload)


def validate_lease_for_action(lease: ExecutionLease, context: LeaseValidationContext) -> None:
    """Raise `LeaseValidationError` unless `lease` currently authorizes the
    action described by `context`. Never returns a "maybe" — every check
    either passes silently or raises."""
    if lease.status != LeaseStatus.ACTIVE:
        raise LeaseValidationError(f"lease {lease.id} is not active (status={lease.status.value})")
    if lease.is_expired(context.now):
        raise LeaseValidationError(f"lease {lease.id} expired at {lease.expires_at.isoformat()}")
    if lease.task_id != context.task_id:
        raise LeaseValidationError("lease task_id does not match the execution context")
    if lease.branch_id != context.branch_id:
        raise LeaseValidationError("lease branch_id does not match the execution context")
    if lease.execution_epoch != context.execution_epoch:
        raise LeaseValidationError(
            f"lease was issued for execution_epoch {lease.execution_epoch}, current epoch is "
            f"{context.execution_epoch} (invariant 8: a stale checkpoint cannot authorize a "
            "newer causal epoch)"
        )
    if lease.checkpoint_hash != context.checkpoint_hash:
        raise LeaseValidationError(
            "lease checkpoint_hash does not match the current checkpoint (stale checkpoint)"
        )
    if context.action_class in lease.prohibited_action_classes:
        raise LeaseValidationError(
            f"action class {context.action_class.value} is explicitly prohibited by this lease"
        )
    if context.action_class not in lease.allowed_action_classes:
        raise LeaseValidationError(
            f"action class {context.action_class.value} is not permitted by this lease"
        )
    if context.tool_name is not None and context.tool_name not in lease.allowed_tool_names:
        raise LeaseValidationError(f"tool '{context.tool_name}' is not permitted by this lease")


class LeaseAuthority:
    def __init__(
        self, cloud_policy: LeasePolicy | None = None, local_policy: LeasePolicy | None = None
    ) -> None:
        self.cloud_policy = cloud_policy or default_cloud_policy()
        self.local_policy = local_policy or default_local_policy()

    def issue(
        self,
        branch_type: BranchType,
        task_id: str,
        branch_id: str,
        execution_epoch: int,
        checkpoint_hash: str,
        now: datetime,
        policy_override: LeasePolicy | None = None,
    ) -> ExecutionLease:
        policy = policy_override or (
            self.cloud_policy if branch_type == BranchType.CLOUD else self.local_policy
        )
        expires_at = now + policy.lease_duration
        integrity_hash = _compute_integrity_hash(
            task_id,
            branch_id,
            execution_epoch,
            checkpoint_hash,
            policy.allowed_action_classes,
            policy.prohibited_action_classes,
            policy.allowed_tool_names,
            policy.max_tool_calls,
            policy.max_external_effects,
            expires_at,
        )
        return ExecutionLease.create(
            task_id=task_id,
            branch_id=branch_id,
            execution_epoch=execution_epoch,
            checkpoint_hash=checkpoint_hash,
            allowed_action_classes=tuple(
                sorted(policy.allowed_action_classes, key=lambda a: a.value)
            ),
            prohibited_action_classes=tuple(
                sorted(policy.prohibited_action_classes, key=lambda a: a.value)
            ),
            allowed_tool_names=tuple(sorted(policy.allowed_tool_names)),
            max_tool_calls=policy.max_tool_calls,
            max_external_effects=policy.max_external_effects,
            expires_at=expires_at,
            integrity_hash=integrity_hash,
            now=now,
        )

    def revoke(self, lease: ExecutionLease, now: datetime) -> ExecutionLease:
        return lease.transition_to(LeaseStatus.REVOKED, now)

    def expire_if_due(self, lease: ExecutionLease, now: datetime) -> ExecutionLease:
        if lease.status == LeaseStatus.ACTIVE and lease.is_expired(now):
            return lease.transition_to(LeaseStatus.EXPIRED, now)
        return lease

    def verify_integrity(self, lease: ExecutionLease) -> bool:
        """Tamper-evidence, not tamper-proofing: if only the stored fields
        were corrupted (not also `integrity_hash` itself), recomputing
        from the current fields will no longer match. An attacker who
        rewrites both consistently defeats this — the same limitation as
        any hash stored alongside the data it protects, and is acceptable
        for this prototype's threat model (see docs/security/THREAT_MODEL.md)."""
        expected = _compute_integrity_hash(
            lease.task_id,
            lease.branch_id,
            lease.execution_epoch,
            lease.checkpoint_hash,
            frozenset(lease.allowed_action_classes),
            frozenset(lease.prohibited_action_classes),
            frozenset(lease.allowed_tool_names),
            lease.max_tool_calls,
            lease.max_external_effects,
            lease.expires_at,
        )
        return expected == lease.integrity_hash
