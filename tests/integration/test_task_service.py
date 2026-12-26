"""Integration tests for `TaskService` (Phase 12): the orchestrator behind
the four task lifecycle endpoints (spec section 36). These exercise the
same mechanism as `tests/scenarios/test_commit_then_timeout_email.py`, but
driven through the orchestrator a real API route would call, with a
scripted `MockModelAdapter` standing in for the cloud model.
"""

from __future__ import annotations

from datetime import UTC, datetime

from mirage.application.alias_resolver import AliasResolver
from mirage.application.contact_directory import ContactDirectory
from mirage.application.task_service import InvalidTaskStateError, TaskService
from mirage.domain.enums import (
    ActionClass,
    EffectState,
    FailureMode,
    PlanStepType,
    RiskLevel,
    TaskStatus,
)
from mirage.domain.plan import PlanStep
from mirage.execution.lease_authority import LeaseAuthority
from mirage.execution.tool_gateway import ToolGateway, idempotency_key_for
from mirage.models.mock_model import MockModelAdapter
from mirage.models.schemas import (
    EntityType,
    InterpretedEntity,
    PlanGenerationResponse,
    RequestInterpretation,
    RequestType,
    Subgoal,
    SubgoalType,
)
from mirage.ports.tools import Tool
from mirage.simulation.failure_injector import FailureInjector
from mirage.storage.repositories import SqlEffectRepository
from mirage.tools.mock_email import MockEmailTool

NOW = datetime(2026, 1, 1, tzinfo=UTC)

_INTERPRETATION = RequestInterpretation(
    request_type=RequestType.MULTI_STEP_TASK,
    objective="Prepare the final report and send it to Ahmed.",
    subgoals=[
        Subgoal(id="sg_1", type=SubgoalType.SEND_EXTERNAL_MESSAGE, description="Send the summary to Ahmed")
    ],
    entities=[InterpretedEntity(type=EntityType.PERSON, value="Ahmed")],
    required_tools=["mock_email.send"],
    risk_level=RiskLevel.MODERATE,
)

_PLAN_RESPONSE = PlanGenerationResponse(
    steps=[
        PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read the latest report"),
        PlanStep(
            id="step_2", type=PlanStepType.GENERATE, description="Summarize it", dependencies=("step_1",)
        ),
        PlanStep(
            id="step_3",
            type=PlanStepType.CREATE_ARTIFACT,
            description="Save the summary",
            dependencies=("step_2",),
        ),
        PlanStep(
            id="step_4",
            type=PlanStepType.PROPOSE_EFFECT,
            description="Send the file to Ahmed",
            dependencies=("step_3",),
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            logical_action_id="send_summary_to_ahmed",
            tool_name="mock_email.send",
        ),
        PlanStep(id="step_5", type=PlanStepType.RESPOND, description="Respond", dependencies=("step_4",)),
    ],
    completion_conditions=["Ahmed received the summary"],
)


def _build_service(seed: int = 1) -> tuple[TaskService, dict[str, Tool]]:
    model = MockModelAdapter(model_id="mock:cloud")
    model.queue_structured(_INTERPRETATION)
    model.queue_structured(_PLAN_RESPONSE)
    contacts = ContactDirectory.from_json_file()
    aliases = AliasResolver.from_json_file()
    lease_authority = LeaseAuthority()
    tools: dict[str, Tool] = {"mock_email.send": MockEmailTool(FailureInjector(seed=seed))}
    gateway = ToolGateway(tools)
    service = TaskService(model, contacts, aliases, lease_authority, gateway, tools)
    return service, tools


async def test_create_task_reaches_running_cloud_with_a_validated_plan(db_session) -> None:
    service, _ = _build_service()
    task = await service.create_task(db_session, "Prepare the final report and send it to Ahmed.", NOW)
    assert task.status == TaskStatus.RUNNING_CLOUD
    assert task.active_branch_id is not None
    assert task.active_plan_version == 1


async def test_start_with_no_failure_completes_immediately(db_session) -> None:
    service, tools = _build_service(seed=7)
    task = await service.create_task(db_session, "Prepare the final report and send it to Ahmed.", NOW)
    task = await service.start(db_session, task.id, NOW)

    assert task.status == TaskStatus.COMPLETED
    effects = SqlEffectRepository(db_session).list_for_task(task.id)
    assert len(effects) == 1
    assert effects[0].state == EffectState.COMMITTED
    # The provider genuinely recorded the send - not just that our local
    # record says COMMITTED.
    provider_record = tools["mock_email.send"].query(idempotency_key_for(effects[0].id, 1))
    assert provider_record is not None
    assert provider_record.outcome.value == "SUCCEEDED"


async def test_full_commit_then_timeout_lifecycle_reaches_one_canonical_committed_effect(
    db_session,
) -> None:
    """Mirrors the primary demonstration scenario (spec section 5), but
    driven entirely through the orchestrator's four public lifecycle
    methods rather than by wiring the mechanism's internals directly."""
    service, _ = _build_service(seed=42)
    task = await service.create_task(db_session, "Prepare the final report and send it to Ahmed.", NOW)

    task = await service.start(db_session, task.id, NOW, failure_mode=FailureMode.COMMIT_THEN_TIMEOUT)
    assert task.status == TaskStatus.CHECKPOINTING
    effects = SqlEffectRepository(db_session).list_for_task(task.id)
    assert len(effects) == 1
    assert effects[0].state == EffectState.COMMIT_UNKNOWN

    task = await service.disconnect(db_session, task.id, NOW, local_model_id="ollama:qwen3:4b")
    assert task.status == TaskStatus.RUNNING_LOCAL

    task = await service.reconnect(db_session, task.id, NOW)
    assert task.status == TaskStatus.COMPLETED

    final_effects = SqlEffectRepository(db_session).list_for_task(task.id)
    assert len(final_effects) == 1
    assert final_effects[0].state == EffectState.COMMITTED


async def test_disconnect_before_running_cloud_is_rejected(db_session) -> None:
    service, _ = _build_service()
    task = await service.create_task(db_session, "Prepare the final report and send it to Ahmed.", NOW)
    try:
        await service.disconnect(db_session, task.id, NOW, local_model_id="ollama:qwen3:4b")
        raise AssertionError("expected InvalidTaskStateError")
    except InvalidTaskStateError:
        pass


async def test_interpretation_abstains_when_model_never_produces_valid_output(db_session) -> None:
    model = MockModelAdapter(model_id="mock:cloud")
    model.queue_invalid_structured_text("not json at all")
    contacts = ContactDirectory.from_json_file()
    aliases = AliasResolver.from_json_file()
    lease_authority = LeaseAuthority()
    tools: dict[str, Tool] = {"mock_email.send": MockEmailTool(FailureInjector(seed=1))}
    gateway = ToolGateway(tools)
    service = TaskService(model, contacts, aliases, lease_authority, gateway, tools)

    task = await service.create_task(db_session, "asdf???", NOW)
    assert task.status == TaskStatus.ABSTAINED
