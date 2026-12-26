"""Handoff controller (spec section 29): connectivity failure -> cloud
branch pause -> capsule generation/validation -> local branch creation ->
local lease issuance -> local model rehydration.

    Connectivity failure detected     (upstream: caller consults
                                        mirage.ports.connectivity)
      v
    Cloud branch paused                <- this module
    Pending effects inspected           (upstream: caller supplies the
                                        latest checkpoint's uncertain_effect_ids)
    COMMIT_UNKNOWN effects frozen        (enforced downstream by the local
                                        lease's scope + tool_gateway's
                                        blind-retry guard, Phase 07)
    Latest safe checkpoint selected     (upstream: caller passes the
                                        checkpoint, e.g. via
                                        SqlCheckpointRepository.latest_for_branch)
    Capsule generated                  <- this module (Phase 08 builder)
    Capsule validated                  <- this module (Phase 08 validator)
    Local branch created               <- this module
    Local lease issued                 <- this module (Phase 06 authority)
    Local model rehydrated             <- this module (Phase 09 rehydrator)
    Local execution begins              (upstream: caller's orchestration loop)

If capsule validation fails, `HandoffAbstainedError` is raised and no
local branch/lease is ever created — spec section 29: "Task -> ABSTAINED,
No local continuation." The caller is responsible for the actual Task
state transition (this module doesn't reach into a task repository).

This controller does persist branches (via `SqlBranchRepository`) as it
pauses/creates them — `ledger_events.branch_id` has a foreign key to
`branches.id`, so a branch must exist in storage before any event
referencing it can be recorded. The lease itself is not persisted here;
it is returned on `HandoffResult` for the caller to persist alongside
whatever else it commits in the same unit of work.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from mirage.continuity.capsule_builder import build_capsule
from mirage.continuity.capsule_validator import CapsuleValidationError, validate_capsule
from mirage.continuity.rehydrator import RehydrationPayload, build_rehydration_payload
from mirage.domain.branch import ExecutionBranch
from mirage.domain.capsule import ContinuityCapsule
from mirage.domain.checkpoint import Checkpoint
from mirage.domain.enums import BranchStatus, BranchType, EventType
from mirage.domain.lease import ExecutionLease
from mirage.domain.plan import Plan
from mirage.domain.task import Task
from mirage.execution.lease_authority import LeaseAuthority, LeasePolicy
from mirage.storage.event_ledger import EventLedger
from mirage.storage.repositories import SqlBranchRepository


class HandoffAbstainedError(Exception):
    """Capsule validation failed — the caller must transition the task to
    ABSTAINED and must not create a local branch (spec section 29)."""


@dataclass(frozen=True)
class HandoffResult:
    cloud_branch: ExecutionBranch
    local_branch: ExecutionBranch
    capsule: ContinuityCapsule
    local_lease: ExecutionLease
    rehydration: RehydrationPayload


class HandoffController:
    def __init__(self, lease_authority: LeaseAuthority) -> None:
        self._lease_authority = lease_authority

    def handoff(
        self,
        session: Session,
        ledger: EventLedger,
        task: Task,
        cloud_branch: ExecutionBranch,
        checkpoint: Checkpoint,
        plan: Plan,
        objective: str,
        local_model_id: str,
        now: datetime,
        evidence_references: tuple[str, ...] = (),
        committed_effects: tuple[str, ...] = (),
        parent_capsule_hash: str | None = None,
        local_policy_override: LeasePolicy | None = None,
    ) -> HandoffResult:
        if checkpoint.task_id != task.id or checkpoint.branch_id != cloud_branch.id:
            raise ValueError("checkpoint does not belong to the given task/cloud branch")

        branch_repo = SqlBranchRepository(session)

        ledger.append(
            session, task.id, cloud_branch.id, EventType.HANDOFF_STARTED,
            {"cloud_branch_id": cloud_branch.id, "checkpoint_id": checkpoint.id}, now,
        )

        paused_cloud_branch = cloud_branch.transition_to(BranchStatus.PAUSED, now)
        branch_repo.save(paused_cloud_branch)
        ledger.append(session, task.id, cloud_branch.id, EventType.BRANCH_PAUSED, {}, now)

        local_epoch = cloud_branch.execution_epoch + 1
        policy = local_policy_override or self._lease_authority.local_policy

        capsule = build_capsule(
            checkpoint=checkpoint,
            plan=plan,
            execution_epoch=local_epoch,
            objective=objective,
            allowed_action_classes=tuple(sorted(policy.allowed_action_classes, key=lambda a: a.value)),
            prohibited_action_classes=tuple(
                sorted(policy.prohibited_action_classes, key=lambda a: a.value)
            ),
            now=now,
            evidence_references=evidence_references,
            committed_effects=committed_effects,
            parent_capsule_hash=parent_capsule_hash,
        )
        ledger.append(
            session, task.id, cloud_branch.id, EventType.CAPSULE_CREATED, {"capsule_id": capsule.id}, now
        )

        try:
            validate_capsule(capsule, expected_task_id=task.id, current_execution_epoch=local_epoch)
        except CapsuleValidationError as exc:
            ledger.append(
                session, task.id, cloud_branch.id, EventType.CAPSULE_REJECTED, {"reason": str(exc)}, now
            )
            raise HandoffAbstainedError(str(exc)) from exc
        ledger.append(
            session, task.id, cloud_branch.id, EventType.CAPSULE_VALIDATED, {"capsule_id": capsule.id}, now
        )

        local_branch = ExecutionBranch.create(
            task_id=task.id,
            branch_type=BranchType.LOCAL,
            model_id=local_model_id,
            now=now,
            parent_branch_id=cloud_branch.id,
            execution_epoch=local_epoch,
        )
        branch_repo.save(local_branch)
        ledger.append(
            session, task.id, local_branch.id, EventType.BRANCH_CREATED,
            {"parent_branch_id": cloud_branch.id}, now,
        )

        local_lease = self._lease_authority.issue(
            BranchType.LOCAL,
            task.id,
            local_branch.id,
            execution_epoch=local_epoch,
            checkpoint_hash=checkpoint.state_hash,
            now=now,
            policy_override=local_policy_override,
        )
        ledger.append(
            session, task.id, local_branch.id, EventType.LEASE_ISSUED, {"lease_id": local_lease.id}, now
        )

        rehydration = build_rehydration_payload(capsule, local_lease.allowed_tool_names)

        ledger.append(
            session, task.id, local_branch.id, EventType.HANDOFF_COMPLETED,
            {"local_branch_id": local_branch.id}, now,
        )

        return HandoffResult(
            cloud_branch=paused_cloud_branch,
            local_branch=local_branch,
            capsule=capsule,
            local_lease=local_lease,
            rehydration=rehydration,
        )
