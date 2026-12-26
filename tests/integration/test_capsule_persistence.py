"""Capsule persistence through the real builder pipeline (spec section 49,
Phase 08: "Capsule persistence")."""

from __future__ import annotations

from datetime import UTC, datetime

from mirage.continuity.capsule_builder import build_capsule
from mirage.continuity.capsule_validator import validate_capsule
from mirage.continuity.checkpoint_builder import build_checkpoint
from mirage.domain.branch import ExecutionBranch
from mirage.domain.enums import ActionClass, BranchType, PlanStepType
from mirage.domain.plan import Plan, PlanStep
from mirage.domain.task import Task
from mirage.storage.repositories import (
    SqlBranchRepository,
    SqlCapsuleRepository,
    SqlCheckpointRepository,
    SqlTaskRepository,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_checkpoint_and_capsule_round_trip_through_storage(db_session) -> None:
    task = Task.create("send report to ahmed", "send report to ahmed", NOW)
    SqlTaskRepository(db_session).save(task)
    branch = ExecutionBranch.create(
        task_id=task.id, branch_type=BranchType.CLOUD, model_id="mock:cloud", now=NOW
    )
    SqlBranchRepository(db_session).save(branch)

    plan = Plan.create(
        task_id=task.id,
        steps=(
            PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read report"),
            PlanStep(
                id="step_4",
                type=PlanStepType.PROPOSE_EFFECT,
                description="Send to Ahmed",
                action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
                logical_action_id="send_summary_to_ahmed",
            ),
        ),
        created_by_model="mock:cloud",
        now=NOW,
    )

    checkpoint = build_checkpoint(
        task_id=task.id,
        branch_id=branch.id,
        sequence=1,
        plan_version=1,
        now=NOW,
        completed_step_ids=("step_1",),
        active_step_id="step_4",
        uncertain_effect_ids=("effect_1",),
    )
    checkpoint_repo = SqlCheckpointRepository(db_session)
    checkpoint_repo.save(checkpoint)
    reloaded_checkpoint = checkpoint_repo.get(checkpoint.id)
    assert reloaded_checkpoint == checkpoint

    capsule = build_capsule(
        checkpoint=checkpoint,
        plan=plan,
        execution_epoch=1,
        objective="Prepare and send a report",
        allowed_action_classes=(ActionClass.READ, ActionClass.GENERATE, ActionClass.CREATE_FILE),
        prohibited_action_classes=(ActionClass.SEND_EXTERNAL_MESSAGE,),
        now=NOW,
    )
    capsule_repo = SqlCapsuleRepository(db_session)
    capsule_repo.save(capsule)
    reloaded_capsule = capsule_repo.get(capsule.id)

    assert reloaded_capsule is not None
    assert reloaded_capsule == capsule
    assert reloaded_capsule.plan_snapshot == plan
    assert capsule_repo.latest_for_task(task.id) == capsule

    # The reloaded capsule must still pass validation - persistence must not
    # silently alter anything that would break the integrity hash.
    validate_capsule(reloaded_capsule, expected_task_id=task.id, current_execution_epoch=1)
