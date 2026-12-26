from datetime import UTC, datetime

import pytest

from mirage.application.alias_resolver import AliasResolver
from mirage.application.planner_service import PlannerService, PlanningAbstainedError
from mirage.domain.enums import ActionClass, PlanStepStatus, PlanStepType, RiskLevel
from mirage.domain.plan import PlanStep
from mirage.models.mock_model import MockModelAdapter
from mirage.models.schemas import PlanGenerationResponse, RequestInterpretation, RequestType

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _interpretation() -> RequestInterpretation:
    return RequestInterpretation(
        request_type=RequestType.MULTI_STEP_TASK,
        objective="Prepare and send a report",
        risk_level=RiskLevel.HIGH,
    )


async def test_generate_plan_forces_pending_status_regardless_of_model_output() -> None:
    model = MockModelAdapter()
    model.queue_structured(
        PlanGenerationResponse(
            steps=[
                PlanStep(
                    id="step_1",
                    type=PlanStepType.RETRIEVE,
                    description="Read the report",
                    status=PlanStepStatus.COMPLETED,
                ),
                PlanStep(id="step_2", type=PlanStepType.RESPOND, description="Respond"),
            ]
        )
    )
    planner = PlannerService(model, AliasResolver.from_json_file(), max_plan_steps=12)
    plan = await planner.generate_plan("task_1", _interpretation(), NOW)

    assert all(step.status == PlanStepStatus.PENDING for step in plan.steps)
    assert plan.created_by_model == model.model_id


async def test_generate_plan_fills_missing_action_class_via_alias_resolver() -> None:
    model = MockModelAdapter()
    model.queue_structured(
        PlanGenerationResponse(
            steps=[
                PlanStep(
                    id="step_1",
                    type=PlanStepType.PROPOSE_EFFECT,
                    description="ارسل التقرير الى أحمد",
                    risk_level=RiskLevel.HIGH,
                    logical_action_id="send_summary_to_ahmed",
                ),
                PlanStep(id="step_2", type=PlanStepType.RESPOND, description="Respond"),
            ]
        )
    )
    planner = PlannerService(model, AliasResolver.from_json_file(), max_plan_steps=12)
    plan = await planner.generate_plan("task_1", _interpretation(), NOW)

    assert plan.steps[0].action_class == ActionClass.SEND_EXTERNAL_MESSAGE


async def test_generate_plan_keeps_model_provided_action_class() -> None:
    model = MockModelAdapter()
    model.queue_structured(
        PlanGenerationResponse(
            steps=[
                PlanStep(
                    id="step_1",
                    type=PlanStepType.PROPOSE_EFFECT,
                    description="do the thing",
                    risk_level=RiskLevel.HIGH,
                    action_class=ActionClass.PUBLISH,
                    logical_action_id="publish_x",
                ),
                PlanStep(id="step_2", type=PlanStepType.RESPOND, description="Respond"),
            ]
        )
    )
    planner = PlannerService(model, AliasResolver.from_json_file(), max_plan_steps=12)
    plan = await planner.generate_plan("task_1", _interpretation(), NOW)

    assert plan.steps[0].action_class == ActionClass.PUBLISH


async def _plan_with_ids(model: MockModelAdapter) -> None:
    model.queue_structured(
        PlanGenerationResponse(
            steps=[
                PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read the report"),
                PlanStep(
                    id="step_2",
                    type=PlanStepType.RESPOND,
                    description="Respond",
                    dependencies=("step_1",),
                ),
            ]
        )
    )


async def test_generate_plan_namespaces_step_ids_to_be_globally_unique() -> None:
    """Regression test: `PlanStepRow.id` is a global primary key, but a
    model asked for ids merely unique *within* one plan will very plausibly
    reuse the same obvious names ("step_1", "step_2", ...) across different
    tasks. Running the full stack end to end (Phase 13's e2e tests) hit
    exactly this as a real `UNIQUE constraint failed: plan_steps.id` error
    the first time two tasks were created against the same persistent
    database - not visible in earlier phases' per-test isolated databases.
    Two plans generated from model output using the identical step ids
    must not collide, and each plan's own dependency references must still
    correctly point at its own (remapped) steps."""
    model = MockModelAdapter()
    await _plan_with_ids(model)
    await _plan_with_ids(model)
    planner = PlannerService(model, AliasResolver.from_json_file(), max_plan_steps=12)

    plan_1 = await planner.generate_plan("task_1", _interpretation(), NOW)
    plan_2 = await planner.generate_plan("task_2", _interpretation(), NOW)

    plan_1_ids = {step.id for step in plan_1.steps}
    plan_2_ids = {step.id for step in plan_2.steps}
    assert plan_1_ids.isdisjoint(plan_2_ids)

    for plan in (plan_1, plan_2):
        respond_step = next(s for s in plan.steps if s.type == PlanStepType.RESPOND)
        retrieve_step = next(s for s in plan.steps if s.type == PlanStepType.RETRIEVE)
        assert respond_step.dependencies == (retrieve_step.id,)


async def test_generate_plan_abstains_after_exhausting_retries() -> None:
    model = MockModelAdapter()
    model.queue_invalid_structured_text("nope")
    model.queue_invalid_structured_text("nope")
    model.queue_invalid_structured_text("nope")
    planner = PlannerService(model, AliasResolver.from_json_file(), max_plan_steps=12)
    with pytest.raises(PlanningAbstainedError):
        await planner.generate_plan("task_1", _interpretation(), NOW)
