"""Handoff controller integration tests (spec section 29)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from mirage.continuity.checkpoint_builder import build_checkpoint
from mirage.continuity.handoff_controller import (
    HandoffAbstainedError,
    HandoffController,
    HandoffResult,
)
from mirage.domain.branch import ExecutionBranch
from mirage.domain.enums import ActionClass, BranchStatus, BranchType, PlanStepType, TaskStatus
from mirage.domain.plan import Plan, PlanStep
from mirage.domain.task import Task
from mirage.execution.lease_authority import LeaseAuthority
from mirage.storage.event_ledger import EventLedger
from mirage.storage.repositories import (
    SqlBranchRepository,
    SqlCheckpointRepository,
    SqlTaskRepository,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _plan() -> Plan:
    steps = (
        PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read report"),
        PlanStep(id="step_2", type=PlanStepType.GENERATE, description="Summarize"),
        PlanStep(id="step_3", type=PlanStepType.CREATE_ARTIFACT, description="Save summary"),
        PlanStep(
            id="step_4",
            type=PlanStepType.PROPOSE_EFFECT,
            description="Send to Ahmed",
            dependencies=("step_3",),
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            logical_action_id="send_summary_to_ahmed",
        ),
        PlanStep(id="step_5", type=PlanStepType.RESPOND, description="Respond", dependencies=("step_4",)),
    )
    return Plan.create(task_id="task_1", steps=steps, created_by_model="mock:cloud", now=NOW)


def _setup(db_session):
    task = Task.create("send report to ahmed", "send report to ahmed", NOW)
    task = task.transition_to(TaskStatus.INTERPRETING, NOW)
    task = task.transition_to(TaskStatus.PLANNING, NOW)
    task = task.transition_to(TaskStatus.RUNNING_CLOUD, NOW)
    SqlTaskRepository(db_session).save(task)

    cloud_branch = ExecutionBranch.create(
        task_id=task.id, branch_type=BranchType.CLOUD, model_id="mock:cloud", now=NOW
    )
    SqlBranchRepository(db_session).save(cloud_branch)

    controller = HandoffController(LeaseAuthority())
    ledger = EventLedger()
    return task, cloud_branch, controller, ledger


def test_successful_handoff_produces_paused_cloud_and_restricted_local_branch(db_session) -> None:
    task, cloud_branch, controller, ledger = _setup(db_session)
    checkpoint = build_checkpoint(
        task_id=task.id,
        branch_id=cloud_branch.id,
        sequence=1,
        plan_version=1,
        now=NOW,
        completed_step_ids=("step_1", "step_2", "step_3"),
        active_step_id="step_4",
        uncertain_effect_ids=("effect_1",),
    )
    SqlCheckpointRepository(db_session).save(checkpoint)

    result = controller.handoff(
        session=db_session,
        ledger=ledger,
        task=task,
        cloud_branch=cloud_branch,
        checkpoint=checkpoint,
        plan=_plan(),
        objective="Prepare and send a report",
        local_model_id="ollama:qwen3:4b",
        now=NOW,
    )

    assert isinstance(result, HandoffResult)
    assert result.cloud_branch.status == BranchStatus.PAUSED
    assert result.local_branch.branch_type == BranchType.LOCAL
    assert result.local_branch.parent_branch_id == cloud_branch.id
    assert result.local_branch.execution_epoch == cloud_branch.execution_epoch + 1
    assert ActionClass.SEND_EXTERNAL_MESSAGE not in result.local_lease.allowed_action_classes
    assert ActionClass.SEND_EXTERNAL_MESSAGE in result.local_lease.prohibited_action_classes
    assert result.local_lease.checkpoint_hash == checkpoint.state_hash
    assert result.rehydration.uncertain_effects == ("effect_1",)


def test_handoff_uses_latest_checkpoint_from_repository(db_session) -> None:
    """Spec section 49 (Phase 09): "Local branch uses latest valid
    checkpoint" — demonstrated by combining the checkpoint repository's
    latest_for_branch query with the handoff controller."""
    task, cloud_branch, controller, ledger = _setup(db_session)
    checkpoint_repo = SqlCheckpointRepository(db_session)

    first = build_checkpoint(
        task_id=task.id, branch_id=cloud_branch.id, sequence=1, plan_version=1, now=NOW,
        completed_step_ids=("step_1",), active_step_id="step_2",
    )
    checkpoint_repo.save(first)
    second = build_checkpoint(
        task_id=task.id, branch_id=cloud_branch.id, sequence=2, plan_version=1, now=NOW,
        completed_step_ids=("step_1", "step_2", "step_3"), active_step_id="step_4",
        uncertain_effect_ids=("effect_1",),
    )
    checkpoint_repo.save(second)

    latest = checkpoint_repo.latest_for_branch(cloud_branch.id)
    assert latest is not None
    assert latest == second

    result = controller.handoff(
        session=db_session,
        ledger=ledger,
        task=task,
        cloud_branch=cloud_branch,
        checkpoint=latest,
        plan=_plan(),
        objective="Prepare and send a report",
        local_model_id="ollama:qwen3:4b",
        now=NOW,
    )
    assert result.capsule.checkpoint_hash == second.state_hash
    assert result.capsule.active_step == "step_4"


def test_checkpoint_from_wrong_branch_rejected(db_session) -> None:
    task, cloud_branch, controller, ledger = _setup(db_session)
    mismatched_checkpoint = build_checkpoint(
        task_id=task.id, branch_id="some_other_branch", sequence=1, plan_version=1, now=NOW
    )
    with pytest.raises(ValueError, match="does not belong"):
        controller.handoff(
            session=db_session,
            ledger=ledger,
            task=task,
            cloud_branch=cloud_branch,
            checkpoint=mismatched_checkpoint,
            plan=_plan(),
            objective="x",
            local_model_id="ollama:qwen3:4b",
            now=NOW,
        )


def test_failed_capsule_validation_raises_abstained_and_persists_no_local_branch(db_session) -> None:
    """Spec section 29: "If capsule validation fails: Task -> ABSTAINED,
    No local continuation.\""""
    task, cloud_branch, controller, ledger = _setup(db_session)
    # A checkpoint referencing a step that doesn't exist in the plan makes
    # the resulting capsule fail validation (unknown active_step).
    bad_checkpoint = build_checkpoint(
        task_id=task.id,
        branch_id=cloud_branch.id,
        sequence=1,
        plan_version=1,
        now=NOW,
        active_step_id="step_does_not_exist",
    )
    SqlCheckpointRepository(db_session).save(bad_checkpoint)

    with pytest.raises(HandoffAbstainedError):
        controller.handoff(
            session=db_session,
            ledger=ledger,
            task=task,
            cloud_branch=cloud_branch,
            checkpoint=bad_checkpoint,
            plan=_plan(),
            objective="x",
            local_model_id="ollama:qwen3:4b",
            now=NOW,
        )

    branches = SqlBranchRepository(db_session).list_for_task(task.id)
    assert len(branches) == 1
    assert branches[0].branch_type == BranchType.CLOUD


def test_ledger_records_complete_handoff_sequence(db_session) -> None:
    from mirage.domain.enums import EventType

    task, cloud_branch, controller, ledger = _setup(db_session)
    checkpoint = build_checkpoint(
        task_id=task.id, branch_id=cloud_branch.id, sequence=1, plan_version=1, now=NOW,
        completed_step_ids=("step_1", "step_2", "step_3"), active_step_id="step_4",
        uncertain_effect_ids=("effect_1",),
    )
    SqlCheckpointRepository(db_session).save(checkpoint)

    controller.handoff(
        session=db_session,
        ledger=ledger,
        task=task,
        cloud_branch=cloud_branch,
        checkpoint=checkpoint,
        plan=_plan(),
        objective="Prepare and send a report",
        local_model_id="ollama:qwen3:4b",
        now=NOW,
    )
    db_session.commit()

    timeline = ledger.replay_timeline(db_session, task.id)
    event_types = [e.event_type for e in timeline]
    assert event_types == [
        EventType.HANDOFF_STARTED,
        EventType.BRANCH_PAUSED,
        EventType.CAPSULE_CREATED,
        EventType.CAPSULE_VALIDATED,
        EventType.BRANCH_CREATED,
        EventType.LEASE_ISSUED,
        EventType.HANDOFF_COMPLETED,
    ]
