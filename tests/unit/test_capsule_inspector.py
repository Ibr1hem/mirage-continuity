from datetime import UTC, datetime

from mirage.continuity.capsule_builder import build_capsule
from mirage.continuity.capsule_inspector import build_inspector_view
from mirage.continuity.checkpoint_builder import build_checkpoint
from mirage.domain.enums import ActionClass, PlanStepType
from mirage.domain.plan import Plan, PlanStep

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _capsule():
    plan = Plan.create(
        task_id="task_1",
        steps=(PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read"),),
        created_by_model="mock:cloud",
        now=NOW,
    )
    checkpoint = build_checkpoint(
        task_id="task_1",
        branch_id="branch_cloud",
        sequence=1,
        plan_version=1,
        now=NOW,
        verified_facts=("report_v2 exists",),
        uncertain_effect_ids=("effect_1",),
    )
    return build_capsule(
        checkpoint=checkpoint,
        plan=plan,
        execution_epoch=1,
        objective="Prepare and send a report",
        allowed_action_classes=(ActionClass.READ,),
        prohibited_action_classes=(ActionClass.SEND_EXTERNAL_MESSAGE,),
        now=NOW,
        evidence_references=("ev_001",),
        committed_effects=(),
    )


def test_inspector_view_maps_all_tabs() -> None:
    capsule = _capsule()
    view = build_inspector_view(capsule, is_valid=True)

    assert view.objective == capsule.objective
    assert view.plan == capsule.plan_snapshot
    assert view.facts.verified_facts == ("report_v2 exists",)
    assert view.facts.evidence_references == ("ev_001",)
    assert view.effects.uncertain_effects == ("effect_1",)
    assert view.permissions.allowed_action_classes == (ActionClass.READ,)
    assert view.permissions.prohibited_action_classes == (ActionClass.SEND_EXTERNAL_MESSAGE,)
    assert view.integrity.capsule_hash == capsule.capsule_hash
    assert view.integrity.is_valid is True
    assert view.raw["task_id"] == "task_1"


def test_inspector_view_carries_validation_error_when_invalid() -> None:
    capsule = _capsule()
    view = build_inspector_view(capsule, is_valid=False, validation_error="tampering detected")
    assert view.integrity.is_valid is False
    assert view.integrity.validation_error == "tampering detected"
