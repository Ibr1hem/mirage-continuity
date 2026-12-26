from datetime import UTC, datetime

import pytest

from mirage.continuity.capsule_builder import build_capsule
from mirage.continuity.capsule_validator import CapsuleValidationError, validate_capsule
from mirage.continuity.checkpoint_builder import build_checkpoint
from mirage.domain.enums import ActionClass, PlanStepType
from mirage.domain.plan import Plan, PlanStep

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _plan() -> Plan:
    steps = (
        PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read report"),
        PlanStep(
            id="step_4",
            type=PlanStepType.PROPOSE_EFFECT,
            description="Send to Ahmed",
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            logical_action_id="send_summary_to_ahmed",
        ),
    )
    return Plan.create(task_id="task_1", steps=steps, created_by_model="mock:cloud", now=NOW)


def _valid_capsule():
    checkpoint = build_checkpoint(
        task_id="task_1",
        branch_id="branch_cloud",
        sequence=1,
        plan_version=1,
        now=NOW,
        completed_step_ids=("step_1",),
        active_step_id="step_4",
    )
    return build_capsule(
        checkpoint=checkpoint,
        plan=_plan(),
        execution_epoch=1,
        objective="Prepare and send a report",
        allowed_action_classes=(ActionClass.READ, ActionClass.GENERATE),
        prohibited_action_classes=(ActionClass.SEND_EXTERNAL_MESSAGE,),
        now=NOW,
    ), checkpoint


def test_valid_capsule_passes() -> None:
    capsule, checkpoint = _valid_capsule()
    validate_capsule(
        capsule,
        expected_task_id="task_1",
        current_execution_epoch=1,
        known_checkpoint_hash=checkpoint.state_hash,
    )


def test_wrong_task_id_rejected() -> None:
    capsule, _ = _valid_capsule()
    with pytest.raises(CapsuleValidationError, match="task_id"):
        validate_capsule(capsule, expected_task_id="task_other")


def test_branch_not_existing_rejected() -> None:
    capsule, _ = _valid_capsule()
    with pytest.raises(CapsuleValidationError, match="branch"):
        validate_capsule(capsule, expected_task_id="task_1", branch_exists=False)


def test_stale_execution_epoch_rejected() -> None:
    capsule, _ = _valid_capsule()
    with pytest.raises(CapsuleValidationError, match="stale"):
        validate_capsule(capsule, expected_task_id="task_1", current_execution_epoch=5)


def test_tampered_capsule_hash_detected() -> None:
    capsule, _ = _valid_capsule()
    tampered = capsule.model_copy(update={"objective": "a different objective entirely"})
    with pytest.raises(CapsuleValidationError, match="tampering"):
        validate_capsule(tampered, expected_task_id="task_1")


def test_stale_checkpoint_hash_rejected() -> None:
    capsule, _ = _valid_capsule()
    with pytest.raises(CapsuleValidationError, match="checkpoint"):
        validate_capsule(capsule, expected_task_id="task_1", known_checkpoint_hash="sha256:different")


def test_stale_parent_capsule_hash_rejected() -> None:
    capsule, _ = _valid_capsule()
    with pytest.raises(CapsuleValidationError, match="parent_capsule_hash"):
        validate_capsule(
            capsule, expected_task_id="task_1", latest_known_parent_capsule_hash="sha256:some_other_parent"
        )


def test_committed_effect_listed_as_pending_rejected() -> None:
    checkpoint = build_checkpoint(
        task_id="task_1",
        branch_id="branch_cloud",
        sequence=1,
        plan_version=1,
        now=NOW,
        pending_actions=("effect_1",),
    )
    capsule = build_capsule(
        checkpoint=checkpoint,
        plan=_plan(),
        execution_epoch=1,
        objective="x",
        allowed_action_classes=(ActionClass.READ,),
        prohibited_action_classes=(),
        now=NOW,
        committed_effects=("effect_1",),
    )
    with pytest.raises(CapsuleValidationError, match="pending"):
        validate_capsule(capsule, expected_task_id="task_1")


def test_allowed_and_prohibited_overlap_rejected() -> None:
    checkpoint = build_checkpoint(
        task_id="task_1", branch_id="branch_cloud", sequence=1, plan_version=1, now=NOW
    )
    capsule = build_capsule(
        checkpoint=checkpoint,
        plan=_plan(),
        execution_epoch=1,
        objective="x",
        allowed_action_classes=(ActionClass.SEND_EXTERNAL_MESSAGE,),
        prohibited_action_classes=(ActionClass.SEND_EXTERNAL_MESSAGE,),
        now=NOW,
    )
    with pytest.raises(CapsuleValidationError, match="allowed and prohibited"):
        validate_capsule(capsule, expected_task_id="task_1")


def test_unknown_completed_step_rejected() -> None:
    checkpoint = build_checkpoint(
        task_id="task_1",
        branch_id="branch_cloud",
        sequence=1,
        plan_version=1,
        now=NOW,
        completed_step_ids=("step_missing",),
    )
    capsule = build_capsule(
        checkpoint=checkpoint,
        plan=_plan(),
        execution_epoch=1,
        objective="x",
        allowed_action_classes=(ActionClass.READ,),
        prohibited_action_classes=(),
        now=NOW,
    )
    with pytest.raises(CapsuleValidationError, match="completed step"):
        validate_capsule(capsule, expected_task_id="task_1")


def test_unknown_active_step_rejected() -> None:
    checkpoint = build_checkpoint(
        task_id="task_1",
        branch_id="branch_cloud",
        sequence=1,
        plan_version=1,
        now=NOW,
        active_step_id="step_missing",
    )
    capsule = build_capsule(
        checkpoint=checkpoint,
        plan=_plan(),
        execution_epoch=1,
        objective="x",
        allowed_action_classes=(ActionClass.READ,),
        prohibited_action_classes=(),
        now=NOW,
    )
    with pytest.raises(CapsuleValidationError, match="active_step"):
        validate_capsule(capsule, expected_task_id="task_1")
