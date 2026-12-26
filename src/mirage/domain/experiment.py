"""ExperimentRun entity (spec sections 9.12, 33–35).

`configuration`, `metrics`, and `result` are typed as open dictionaries
because their shape is scenario/baseline-specific (spec sections 34–35);
`mirage.simulation` (Phase 11) is responsible for populating them from real
run data. No result stored here may be fabricated — every field must be
traceable to an actual run.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from mirage.domain.enums import ExperimentStatus
from mirage.domain.value_objects import guard_transition, new_id

EXPERIMENT_TRANSITIONS: dict[ExperimentStatus, frozenset[ExperimentStatus]] = {
    ExperimentStatus.PENDING: frozenset({ExperimentStatus.RUNNING}),
    ExperimentStatus.RUNNING: frozenset({ExperimentStatus.COMPLETED, ExperimentStatus.FAILED}),
    ExperimentStatus.COMPLETED: frozenset(),
    ExperimentStatus.FAILED: frozenset(),
}


class ExperimentRun(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    scenario_name: str
    baseline_name: str
    configuration: dict[str, Any] = Field(default_factory=dict)
    status: ExperimentStatus = ExperimentStatus.PENDING
    metrics: dict[str, float] = Field(default_factory=dict)
    result: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime
    completed_at: datetime | None = None

    @classmethod
    def create(
        cls,
        scenario_name: str,
        baseline_name: str,
        configuration: dict[str, Any],
        now: datetime,
    ) -> ExperimentRun:
        return cls(
            id=new_id(),
            scenario_name=scenario_name,
            baseline_name=baseline_name,
            configuration=configuration,
            started_at=now,
        )

    def transition_to(self, target: ExperimentStatus, now: datetime) -> ExperimentRun:
        guard_transition("ExperimentRun", self.status, target, EXPERIMENT_TRANSITIONS)
        updates: dict[str, object] = {"status": target}
        if target in (ExperimentStatus.COMPLETED, ExperimentStatus.FAILED):
            updates["completed_at"] = now
        return self.model_copy(update=updates)

    def with_metrics(self, metrics: dict[str, float], result: dict[str, Any]) -> ExperimentRun:
        return self.model_copy(update={"metrics": metrics, "result": result})
