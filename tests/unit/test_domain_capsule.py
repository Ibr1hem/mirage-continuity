from datetime import UTC, datetime

from mirage.domain.capsule import ContinuityCapsule
from mirage.domain.enums import ActionClass, PlanStepType, RiskLevel
from mirage.domain.plan import Plan, PlanStep

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def make_plan() -> Plan:
    steps = (
        PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read report"),
        PlanStep(
            id="step_4",
            type=PlanStepType.PROPOSE_EFFECT,
            description="Send to Ahmed",
            risk_level=RiskLevel.HIGH,
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            logical_action_id="send_summary_to_ahmed",
        ),
    )
    return Plan.create(task_id="task_1", steps=steps, created_by_model="mock:cloud", now=NOW)


def test_capsule_create_and_round_trip() -> None:
    plan = make_plan()
    capsule = ContinuityCapsule.create(
        task_id="task_1",
        source_branch_id="branch_cloud",
        execution_epoch=2,
        objective="Prepare and send a report",
        plan_snapshot=plan,
        checkpoint_hash="sha256:checkpoint",
        capsule_hash="sha256:capsule",
        now=NOW,
        completed_steps=("step_1",),
        active_step="step_4",
        uncertain_effects=("effect_1",),
        allowed_action_classes=(ActionClass.READ, ActionClass.GENERATE, ActionClass.CREATE_FILE),
        prohibited_action_classes=(ActionClass.SEND_EXTERNAL_MESSAGE,),
    )
    assert capsule.schema_version == "1.0"
    assert capsule.parent_capsule_hash is None
    assert capsule.plan_snapshot.id == plan.id
    dumped = capsule.model_dump_json()
    assert ContinuityCapsule.model_validate_json(dumped) == capsule


def test_capsule_prohibited_and_allowed_are_disjoint_in_practice() -> None:
    plan = make_plan()
    capsule = ContinuityCapsule.create(
        task_id="task_1",
        source_branch_id="branch_cloud",
        execution_epoch=2,
        objective="Prepare and send a report",
        plan_snapshot=plan,
        checkpoint_hash="sha256:checkpoint",
        capsule_hash="sha256:capsule",
        now=NOW,
        allowed_action_classes=(ActionClass.READ,),
        prohibited_action_classes=(ActionClass.SEND_EXTERNAL_MESSAGE,),
    )
    assert set(capsule.allowed_action_classes).isdisjoint(capsule.prohibited_action_classes)
