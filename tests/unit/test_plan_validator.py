from datetime import UTC, datetime

import pytest

from mirage.domain.enums import PlanStepType, RiskLevel
from mirage.domain.plan import Plan, PlanStep
from mirage.execution.plan_validator import PlanValidationError, validate_plan
from mirage.models.schemas import (
    EntityType,
    InterpretedEntity,
    RequestInterpretation,
    RequestType,
    ResolutionStatus,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _plan(steps: tuple[PlanStep, ...]) -> Plan:
    return Plan.create(task_id="task_1", steps=steps, created_by_model="mock:test", now=NOW)


def test_valid_plan_passes() -> None:
    plan = _plan(
        (
            PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read"),
            PlanStep(
                id="step_2",
                type=PlanStepType.RESPOND,
                description="Respond",
                dependencies=("step_1",),
            ),
        )
    )
    validate_plan(plan)


def test_duplicate_step_ids_rejected() -> None:
    plan = _plan(
        (
            PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="a"),
            PlanStep(id="step_1", type=PlanStepType.RESPOND, description="b"),
        )
    )
    with pytest.raises(PlanValidationError, match="duplicate"):
        validate_plan(plan)


def test_unknown_dependency_rejected() -> None:
    plan = _plan(
        (PlanStep(id="step_1", type=PlanStepType.RESPOND, description="a", dependencies=("missing",)),)
    )
    with pytest.raises(PlanValidationError, match="unknown step"):
        validate_plan(plan)


def test_dependency_cycle_rejected() -> None:
    plan = _plan(
        (
            PlanStep(
                id="step_1", type=PlanStepType.RETRIEVE, description="a", dependencies=("step_2",)
            ),
            PlanStep(
                id="step_2", type=PlanStepType.RESPOND, description="b", dependencies=("step_1",)
            ),
        )
    )
    with pytest.raises(PlanValidationError, match="cycle"):
        validate_plan(plan)


def test_unknown_tool_name_rejected() -> None:
    plan = _plan(
        (
            PlanStep(
                id="step_1",
                type=PlanStepType.RETRIEVE,
                description="a",
                tool_name="not_a_real_tool",
            ),
            PlanStep(id="step_2", type=PlanStepType.RESPOND, description="b"),
        )
    )
    with pytest.raises(PlanValidationError, match="unknown tool"):
        validate_plan(plan)


def test_propose_effect_without_logical_action_id_rejected() -> None:
    plan = _plan(
        (
            PlanStep(
                id="step_1",
                type=PlanStepType.PROPOSE_EFFECT,
                description="a",
                risk_level=RiskLevel.HIGH,
            ),
            PlanStep(id="step_2", type=PlanStepType.RESPOND, description="b"),
        )
    )
    with pytest.raises(PlanValidationError, match="logical_action_id"):
        validate_plan(plan)


def test_high_risk_step_without_logical_action_id_rejected() -> None:
    plan = _plan(
        (
            PlanStep(
                id="step_1",
                type=PlanStepType.GENERATE,
                description="a",
                risk_level=RiskLevel.CRITICAL,
            ),
            PlanStep(id="step_2", type=PlanStepType.RESPOND, description="b"),
        )
    )
    with pytest.raises(PlanValidationError, match="lease authorization"):
        validate_plan(plan)


def test_missing_respond_step_rejected() -> None:
    plan = _plan((PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="a"),))
    with pytest.raises(PlanValidationError, match="RESPOND"):
        validate_plan(plan)


def test_max_steps_exceeded_rejected() -> None:
    steps = tuple(
        PlanStep(id=f"step_{i}", type=PlanStepType.RETRIEVE, description="x") for i in range(5)
    )
    plan = _plan(steps + (PlanStep(id="step_last", type=PlanStepType.RESPOND, description="respond"),))
    with pytest.raises(PlanValidationError, match="maximum"):
        validate_plan(plan, max_steps=3)


def test_effect_step_with_unresolved_entity_rejected() -> None:
    plan = _plan(
        (
            PlanStep(
                id="step_1",
                type=PlanStepType.PROPOSE_EFFECT,
                description="send",
                risk_level=RiskLevel.HIGH,
                logical_action_id="send_to_x",
            ),
            PlanStep(id="step_2", type=PlanStepType.RESPOND, description="respond"),
        )
    )
    interpretation = RequestInterpretation(
        request_type=RequestType.MULTI_STEP_TASK,
        objective="x",
        entities=[
            InterpretedEntity(
                type=EntityType.PERSON, value="Someone", resolution_status=ResolutionStatus.UNRESOLVED
            )
        ],
        risk_level=RiskLevel.HIGH,
    )
    with pytest.raises(PlanValidationError, match="unresolved"):
        validate_plan(plan, interpretation=interpretation)


def test_effect_step_with_resolved_entity_passes() -> None:
    plan = _plan(
        (
            PlanStep(
                id="step_1",
                type=PlanStepType.PROPOSE_EFFECT,
                description="send",
                risk_level=RiskLevel.HIGH,
                logical_action_id="send_to_x",
            ),
            PlanStep(id="step_2", type=PlanStepType.RESPOND, description="respond"),
        )
    )
    interpretation = RequestInterpretation(
        request_type=RequestType.MULTI_STEP_TASK,
        objective="x",
        entities=[
            InterpretedEntity(
                type=EntityType.PERSON,
                value="Ahmed",
                resolved_value="ahmed@example.test",
                resolution_status=ResolutionStatus.RESOLVED,
            )
        ],
        risk_level=RiskLevel.HIGH,
    )
    validate_plan(plan, interpretation=interpretation)
