"""Task lifecycle endpoints (spec section 36): the HTTP surface over
`mirage.application.task_service.TaskService` and the read-only
projections (timeline, checkpoint, capsule, effects, reconciliation) spec
section 36 lists alongside it.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from mirage.application.task_service import InvalidTaskStateError, TaskNotFoundError, TaskService
from mirage.domain.capsule import ContinuityCapsule
from mirage.domain.checkpoint import Checkpoint
from mirage.domain.effect import CanonicalEffect
from mirage.domain.events import LedgerEvent
from mirage.domain.reconciliation import ReconciliationRun
from mirage.domain.task import Task
from mirage.ports.model import ModelAdapter
from mirage.storage.event_ledger import EventLedger
from mirage.storage.repositories import (
    SqlCapsuleRepository,
    SqlCheckpointRepository,
    SqlEffectRepository,
    SqlReconciliationRepository,
    SqlTaskRepository,
)
from mirage_api.dependencies import (
    TaskScenarioStore,
    get_db_session,
    get_local_model,
    get_task_scenario_store,
    get_task_service,
)
from mirage_api.schemas import (
    CreateTaskRequest,
    CreateTaskResponse,
    DisconnectRequest,
    EffectDetail,
    TaskRunConfig,
)

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


def _now() -> datetime:
    return datetime.now(UTC)


def _require_task(session: Session, task_id: str) -> Task:
    task = SqlTaskRepository(session).get(task_id)
    if task is None:
        raise TaskNotFoundError(f"no task with id '{task_id}'")
    return task


@router.post("", response_model=CreateTaskResponse, status_code=201)
async def create_task(
    body: CreateTaskRequest,
    session: Session = Depends(get_db_session),
    service: TaskService = Depends(get_task_service),
    scenarios: TaskScenarioStore = Depends(get_task_scenario_store),
) -> CreateTaskResponse:
    task = await service.create_task(session, body.message, _now())
    scenarios.put(task.id, TaskRunConfig(scenario=body.scenario, execution=body.execution))
    return CreateTaskResponse(
        task_id=task.id, status=task.status, stream_url=f"/api/v1/tasks/{task.id}/timeline"
    )


@router.get("", response_model=list[Task])
def list_tasks(session: Session = Depends(get_db_session)) -> list[Task]:
    return SqlTaskRepository(session).list_all()


@router.get("/{task_id}", response_model=Task)
def get_task(task_id: str, session: Session = Depends(get_db_session)) -> Task:
    return _require_task(session, task_id)


@router.post("/{task_id}/start", response_model=Task)
async def start_task(
    task_id: str,
    session: Session = Depends(get_db_session),
    service: TaskService = Depends(get_task_service),
    scenarios: TaskScenarioStore = Depends(get_task_scenario_store),
) -> Task:
    stored = scenarios.get(task_id)
    config = stored if isinstance(stored, TaskRunConfig) else TaskRunConfig()
    return await service.start(
        session, task_id, _now(), failure_mode=config.scenario.tool_failure_mode
    )


@router.post("/{task_id}/disconnect", response_model=Task)
async def disconnect_task(
    task_id: str,
    body: DisconnectRequest,
    session: Session = Depends(get_db_session),
    service: TaskService = Depends(get_task_service),
    local_model: ModelAdapter = Depends(get_local_model),
    scenarios: TaskScenarioStore = Depends(get_task_scenario_store),
) -> Task:
    stored = scenarios.get(task_id)
    config = stored if isinstance(stored, TaskRunConfig) else TaskRunConfig()
    if not config.execution.local_fallback:
        raise InvalidTaskStateError(
            f"task '{task_id}' was created with execution.local_fallback=false; "
            "local continuation is disabled for this task"
        )
    local_model_id = body.local_model_id or local_model.model_id
    return await service.disconnect(session, task_id, _now(), local_model_id=local_model_id)


@router.post("/{task_id}/reconnect", response_model=Task)
async def reconnect_task(
    task_id: str,
    session: Session = Depends(get_db_session),
    service: TaskService = Depends(get_task_service),
) -> Task:
    return await service.reconnect(session, task_id, _now())


@router.get("/{task_id}/timeline", response_model=list[LedgerEvent])
def get_timeline(task_id: str, session: Session = Depends(get_db_session)) -> list[LedgerEvent]:
    _require_task(session, task_id)
    return EventLedger().timeline(session, task_id)


@router.get("/{task_id}/checkpoint", response_model=Checkpoint | None)
def get_checkpoint(task_id: str, session: Session = Depends(get_db_session)) -> Checkpoint | None:
    task = _require_task(session, task_id)
    if task.active_branch_id is None:
        return None
    return SqlCheckpointRepository(session).latest_for_branch(task.active_branch_id)


@router.get("/{task_id}/capsule", response_model=ContinuityCapsule | None)
def get_capsule(task_id: str, session: Session = Depends(get_db_session)) -> ContinuityCapsule | None:
    _require_task(session, task_id)
    return SqlCapsuleRepository(session).latest_for_task(task_id)


@router.get("/{task_id}/effects", response_model=list[CanonicalEffect])
def get_effects(task_id: str, session: Session = Depends(get_db_session)) -> list[CanonicalEffect]:
    _require_task(session, task_id)
    return SqlEffectRepository(session).list_for_task(task_id)


@router.get("/{task_id}/effects/{effect_id}", response_model=EffectDetail)
def get_effect_detail(
    task_id: str, effect_id: str, session: Session = Depends(get_db_session)
) -> EffectDetail:
    """Spec section 40.4 (Effect Inspector): a single effect's attempts,
    receipts, and any other effect in this task sharing its semantic
    fingerprint - a duplicate match, which should be empty for any real
    MIRAGE run (invariant 10)."""
    _require_task(session, task_id)
    repo = SqlEffectRepository(session)
    effect = repo.get_effect(effect_id)
    if effect is None or effect.task_id != task_id:
        raise TaskNotFoundError(f"no effect '{effect_id}' on task '{task_id}'")
    duplicates = [
        e.id
        for e in repo.list_for_task(task_id)
        if e.id != effect.id and e.semantic_fingerprint == effect.semantic_fingerprint
    ]
    return EffectDetail(
        effect=effect,
        attempts=repo.list_attempts(effect.id),
        receipts=repo.list_receipts(effect.id),
        duplicate_effect_ids=duplicates,
    )


@router.get("/{task_id}/reconciliation", response_model=list[ReconciliationRun])
def get_reconciliation(
    task_id: str, session: Session = Depends(get_db_session)
) -> list[ReconciliationRun]:
    _require_task(session, task_id)
    return SqlReconciliationRepository(session).list_for_task(task_id)
