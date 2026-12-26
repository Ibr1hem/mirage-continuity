"""Request/response DTOs for the MIRAGE HTTP API (spec sections 36-38).

Domain entities (`Task`, `LedgerEvent`, `Checkpoint`, `ContinuityCapsule`,
`CanonicalEffect`, `ReconciliationRun`, `ExperimentRun`, ...) are already
immutable Pydantic models with no sensitive fields, so read endpoints
return them directly rather than duplicating every field into a parallel
DTO — only request bodies and response shapes with no domain equivalent
get dedicated schemas here.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from mirage.domain.effect import CanonicalEffect, EffectAttempt, EffectReceipt
from mirage.domain.enums import FailureMode, TaskStatus


class ScenarioConfig(BaseModel):
    """Spec section 37: failure modes to simulate for this task's run."""

    tool_failure_mode: FailureMode = FailureMode.NONE
    network_failure_mode: FailureMode = FailureMode.NONE


class ExecutionConfig(BaseModel):
    cloud_model: bool = True
    local_fallback: bool = True


class CreateTaskRequest(BaseModel):
    message: str = Field(min_length=1)
    scenario: ScenarioConfig = Field(default_factory=ScenarioConfig)
    execution: ExecutionConfig = Field(default_factory=ExecutionConfig)


class TaskRunConfig(BaseModel):
    """What `TaskScenarioStore` (see `mirage_api.dependencies`) keeps per
    task: the scenario and execution config supplied at creation, recalled
    by later lifecycle calls. `execution.local_fallback=False` is enforced
    by `disconnect_task` (a request-scoped policy the API layer applies on
    top of `TaskService`, not a `TaskService` concern itself);
    `execution.cloud_model` is accepted for spec-shape compatibility with
    section 37's request example but not wired to different behavior —
    every task in this prototype always starts on the cloud model,
    documented as a scope boundary in `docs/implementation/PHASE_13_UI.md`."""

    scenario: ScenarioConfig = Field(default_factory=ScenarioConfig)
    execution: ExecutionConfig = Field(default_factory=ExecutionConfig)


class CreateTaskResponse(BaseModel):
    """Spec section 38's exact response shape."""

    task_id: str
    status: TaskStatus
    stream_url: str


class DisconnectRequest(BaseModel):
    local_model_id: str | None = None


class EffectDetail(BaseModel):
    """Spec section 40.4 (Effect Inspector): a single effect plus the data
    with no dedicated endpoint of its own - attempts, receipts, and any
    other effect in the same task sharing its semantic fingerprint (a
    duplicate match, which should always be empty for MIRAGE's own runs -
    that emptiness is the patent-critical claim the inspector exists to
    make visible)."""

    effect: CanonicalEffect
    attempts: list[EffectAttempt]
    receipts: list[EffectReceipt]
    duplicate_effect_ids: list[str]


class ScenarioSummary(BaseModel):
    """One entry from `mirage.simulation.scenarios.SCENARIOS` (spec section
    34) — lets the operator UI populate a real "failure scenario" selector
    (spec section 40.1) instead of hand-duplicating the 25 scenario names
    in frontend code, where they could silently drift from the backend's
    actual set."""

    name: str
    description: str
    family: str
    seed: int
    tool_failure_mode: FailureMode


class RunExperimentsRequest(BaseModel):
    """`mode="all"` runs every scenario plus the full baseline comparison
    (what `scripts/run_experiments.py --all` does); `mode="scenario"` runs
    exactly one named scenario; `mode="baselines"` runs only the baseline
    comparison subset."""

    mode: str = "all"
    scenario_name: str | None = None
