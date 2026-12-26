"""FastAPI dependency providers.

Everything below is a singleton for the process lifetime (`@lru_cache` on a
zero-argument factory) except the per-request database session. This
matches `TaskService`'s own requirement (documented in
`mirage.application.task_service`) that the *same* instance handle a given
task's `create_task` -> `start` -> `disconnect` -> `reconnect` sequence, so
its in-process interpretation cache stays valid; `dependency_overrides` in
tests replaces every one of these with test doubles.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from mirage.application.alias_resolver import AliasResolver
from mirage.application.contact_directory import ContactDirectory
from mirage.application.experiment_service import ExperimentService
from mirage.application.task_service import TaskService
from mirage.config.settings import MirageSettings, get_settings
from mirage.domain.enums import ActionClass, PlanStepType, RiskLevel
from mirage.domain.plan import PlanStep
from mirage.execution.lease_authority import LeaseAuthority
from mirage.execution.tool_gateway import ToolGateway
from mirage.models.cloud_anthropic import AnthropicModelAdapter
from mirage.models.local_ollama import OllamaModelAdapter
from mirage.models.mock_model import MockModelAdapter
from mirage.models.schemas import (
    EntityType,
    InterpretedEntity,
    PlanGenerationResponse,
    RequestInterpretation,
    RequestType,
)
from mirage.ports.model import ModelAdapter
from mirage.ports.tools import Tool
from mirage.simulation.failure_injector import FailureInjector
from mirage.storage.database import create_all_tables, create_sqlite_engine, make_session_factory
from mirage.tools.mock_calendar import MockCalendarTool
from mirage.tools.mock_email import MockEmailTool
from mirage.tools.virtual_files import VirtualFileReadTool, VirtualFileWriteTool


class TaskScenarioStore:
    """In-memory `task_id -> TaskRunConfig` map (spec section 37: the
    scenario's failure modes and execution flags are supplied once, at task
    creation, and applied automatically by later lifecycle calls). Same
    prototype-scope rationale as `TaskService._interpretations` — no
    dedicated table exists for this either, and none is needed for a
    single-process demo API."""

    def __init__(self) -> None:
        self._by_task_id: dict[str, object] = {}

    def put(self, task_id: str, scenario: object) -> None:
        self._by_task_id[task_id] = scenario

    def get(self, task_id: str) -> object | None:
        return self._by_task_id.get(task_id)


_engine_lock = threading.Lock()


@lru_cache
def get_engine() -> Engine:
    """`@lru_cache` alone is not enough here: FastAPI runs sync
    dependencies in a thread pool, and `lru_cache` only serializes *cache
    storage*, not the wrapped call itself — concurrent first requests can
    each hit a cache miss and race to build a separate `Engine` and call
    `create_all_tables` at the same time. Running the server under real
    concurrent HTTP load (Phase 13's e2e tests) hit this as a genuine
    `OperationalError: table tasks already exists`. The lock makes engine
    construction + schema creation happen at most once even if several
    threads reach here before the first call returns."""
    with _engine_lock:
        settings = get_settings()
        engine = create_sqlite_engine(settings.mirage_database_url)
        create_all_tables(engine)
        return engine


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return make_session_factory(get_engine())


def get_db_session() -> Iterator[Session]:
    factory = get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


_E2E_INTERPRETATION = RequestInterpretation(
    request_type=RequestType.MULTI_STEP_TASK,
    objective="Prepare the final report and send it to Ahmed.",
    entities=[InterpretedEntity(type=EntityType.PERSON, value="Ahmed")],
    required_tools=["mock_email.send"],
    risk_level=RiskLevel.MODERATE,
)

_E2E_PLAN = PlanGenerationResponse(
    steps=[
        PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read the latest report"),
        PlanStep(
            id="step_2",
            type=PlanStepType.GENERATE,
            description="Summarize it",
            dependencies=("step_1",),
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


def _build_e2e_mock_cloud_model() -> MockModelAdapter:
    """Only ever constructed when `MIRAGE_E2E_MOCK_MODELS=true` (see
    `get_cloud_model` below) — the same env-var gating pattern as
    `MIRAGE_DEV_ROUTES`. Playwright e2e tests (`apps/web/tests/`) need a
    real running server exercising the real routing/rendering, but this
    sandboxed environment has no real Anthropic credentials to call; every
    freeform message a test types into the launcher gets the same scripted
    interpretation/plan back, regardless of its actual text — good enough
    to exercise the full task lifecycle end to end, not a substitute for
    testing interpretation quality (which is Phase 04's job, already
    covered by `tests/unit`/`tests/property`)."""
    model = MockModelAdapter(model_id="anthropic:e2e-mock")
    for _ in range(200):
        model.queue_structured(_E2E_INTERPRETATION)
        model.queue_structured(_E2E_PLAN)
    return model


@lru_cache
def get_cloud_model() -> ModelAdapter:
    settings = get_settings()
    if settings.mirage_e2e_mock_models:
        return _build_e2e_mock_cloud_model()
    return AnthropicModelAdapter(
        model=settings.mirage_cloud_model,
        timeout_seconds=float(settings.mirage_cloud_timeout_seconds),
        api_key=settings.anthropic_api_key,
    )


@lru_cache
def get_local_model() -> ModelAdapter:
    settings = get_settings()
    return OllamaModelAdapter(
        model=settings.mirage_local_model,
        base_url=settings.ollama_base_url,
        timeout_seconds=float(settings.mirage_local_timeout_seconds),
    )


@lru_cache
def get_contacts() -> ContactDirectory:
    return ContactDirectory.from_json_file()


@lru_cache
def get_aliases() -> AliasResolver:
    return AliasResolver.from_json_file()


@lru_cache
def get_lease_authority() -> LeaseAuthority:
    return LeaseAuthority()


@lru_cache
def get_tools() -> dict[str, Tool]:
    injector = FailureInjector(seed=1)
    return {
        "virtual_file.read": VirtualFileReadTool(),
        "virtual_file.write": VirtualFileWriteTool(),
        "mock_email.send": MockEmailTool(injector),
        "mock_calendar.create": MockCalendarTool(injector),
    }


@lru_cache
def get_tool_gateway() -> ToolGateway:
    return ToolGateway(get_tools())


@lru_cache
def get_task_service() -> TaskService:
    settings = get_settings()
    return TaskService(
        model=get_cloud_model(),
        contacts=get_contacts(),
        aliases=get_aliases(),
        lease_authority=get_lease_authority(),
        tool_gateway=get_tool_gateway(),
        tools=get_tools(),
        max_plan_steps=settings.mirage_max_plan_steps,
    )


@lru_cache
def get_experiment_service() -> ExperimentService:
    return ExperimentService()


@lru_cache
def get_task_scenario_store() -> TaskScenarioStore:
    return TaskScenarioStore()


__all__ = [
    "MirageSettings",
    "TaskScenarioStore",
    "get_aliases",
    "get_cloud_model",
    "get_contacts",
    "get_db_session",
    "get_engine",
    "get_experiment_service",
    "get_lease_authority",
    "get_local_model",
    "get_session_factory",
    "get_settings",
    "get_task_scenario_store",
    "get_task_service",
    "get_tool_gateway",
    "get_tools",
]
