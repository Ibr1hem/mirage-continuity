from datetime import UTC, datetime

import pytest

from mirage.domain.enums import ActionClass, PlanStepStatus, PlanStepType, RiskLevel
from mirage.domain.errors import InvalidStateTransitionError
from mirage.domain.plan import Plan, PlanStep

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def make_step(step_id: str = "step_1") -> PlanStep:
    return PlanStep(
        id=step_id,
        type=PlanStepType.RETRIEVE,
        description="Read the latest report",
        risk_level=RiskLevel.LOW,
    )


def test_plan_step_transition_happy_path() -> None:
    step = make_step()
    step = step.transition_to(PlanStepStatus.IN_PROGRESS)
    step = step.transition_to(PlanStepStatus.COMPLETED)
    assert step.status == PlanStepStatus.COMPLETED


def test_plan_step_invalid_transition_raises() -> None:
    step = make_step().transition_to(PlanStepStatus.IN_PROGRESS)
    step = step.transition_to(PlanStepStatus.COMPLETED)
    with pytest.raises(InvalidStateTransitionError):
        step.transition_to(PlanStepStatus.IN_PROGRESS)


def test_plan_step_high_risk_effect_has_logical_action_id() -> None:
    step = PlanStep(
        id="step_4",
        type=PlanStepType.PROPOSE_EFFECT,
        description="Send the file to Ahmed",
        dependencies=("step_3",),
        risk_level=RiskLevel.HIGH,
        action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
        logical_action_id="send_summary_to_ahmed",
    )
    assert step.logical_action_id == "send_summary_to_ahmed"


def test_plan_create_and_lookup() -> None:
    steps = (make_step("step_1"), make_step("step_2"))
    plan = Plan.create(task_id="task_1", steps=steps, created_by_model="mock:test", now=NOW)
    assert plan.version == 1
    assert plan.step_by_id("step_2") is not None
    assert plan.step_by_id("missing") is None


def test_plan_round_trip_serialization() -> None:
    steps = (make_step("step_1"),)
    plan = Plan.create(task_id="task_1", steps=steps, created_by_model="mock:test", now=NOW)
    dumped = plan.model_dump_json()
    assert Plan.model_validate_json(dumped) == plan
