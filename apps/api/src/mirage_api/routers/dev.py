"""Development-only routes (spec section 36: "Development endpoints must
be disabled outside development mode"). Mounted by `mirage_api.main` only
when `MIRAGE_DEV_ROUTES=true` and the app is running with `MIRAGE_ENV=
development` — never registered otherwise, so there is no route to
accidentally expose in a non-development deployment.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import Engine

from mirage.domain.enums import FailureMode
from mirage.storage.database import create_all_tables
from mirage.storage.models import Base
from mirage_api.dependencies import TaskScenarioStore, get_engine, get_task_scenario_store
from mirage_api.schemas import ScenarioConfig, TaskRunConfig

router = APIRouter(prefix="/api/v1/dev", tags=["dev"])


class FailureModeOverrideRequest(BaseModel):
    task_id: str
    tool_failure_mode: FailureMode = FailureMode.NONE
    network_failure_mode: FailureMode = FailureMode.NONE


@router.post("/reset", status_code=204)
def reset(engine: Engine = Depends(get_engine)) -> None:
    """Drop and recreate every table: a full, irreversible wipe of local
    dev/demo state, used between demo runs. Only reachable when dev routes
    are enabled (see module docstring)."""
    Base.metadata.drop_all(engine)
    create_all_tables(engine)


@router.post("/failure-mode", status_code=204)
def set_failure_mode(
    body: FailureModeOverrideRequest,
    scenarios: TaskScenarioStore = Depends(get_task_scenario_store),
) -> None:
    """Override the failure modes a given task's next `/start` (tool
    failure) applies — lets an operator change the simulated scenario for
    a task already created without re-creating it. Preserves whatever
    `execution` config the task was created with (e.g. local_fallback)."""
    stored = scenarios.get(body.task_id)
    existing_execution = stored.execution if isinstance(stored, TaskRunConfig) else None
    scenarios.put(
        body.task_id,
        TaskRunConfig(
            scenario=ScenarioConfig(
                tool_failure_mode=body.tool_failure_mode,
                network_failure_mode=body.network_failure_mode,
            ),
            **({"execution": existing_execution} if existing_execution is not None else {}),
        ),
    )
