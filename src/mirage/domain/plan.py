"""Plan and PlanStep entities (spec sections 9.2, 9.3, 20)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from mirage.domain.enums import ActionClass, PlanStepStatus, PlanStepType, RiskLevel
from mirage.domain.value_objects import guard_transition, new_id

PLAN_STEP_TRANSITIONS: dict[PlanStepStatus, frozenset[PlanStepStatus]] = {
    PlanStepStatus.PENDING: frozenset(
        {PlanStepStatus.IN_PROGRESS, PlanStepStatus.SKIPPED, PlanStepStatus.FAILED}
    ),
    PlanStepStatus.IN_PROGRESS: frozenset({PlanStepStatus.COMPLETED, PlanStepStatus.FAILED}),
    PlanStepStatus.COMPLETED: frozenset(),
    PlanStepStatus.FAILED: frozenset(),
    PlanStepStatus.SKIPPED: frozenset(),
}


class PlanStep(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    type: PlanStepType
    description: str
    dependencies: tuple[str, ...] = ()
    status: PlanStepStatus = PlanStepStatus.PENDING
    tool_name: str | None = None
    risk_level: RiskLevel = RiskLevel.LOW
    action_class: ActionClass | None = None
    logical_action_id: str | None = None
    result_reference: str | None = None

    def transition_to(self, target: PlanStepStatus) -> PlanStep:
        guard_transition("PlanStep", self.status, target, PLAN_STEP_TRANSITIONS)
        return self.model_copy(update={"status": target})


class Plan(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    task_id: str
    version: int = 1
    steps: tuple[PlanStep, ...] = Field(default_factory=tuple)
    completion_conditions: tuple[str, ...] = ()
    created_by_model: str
    created_at: datetime

    @classmethod
    def create(
        cls,
        task_id: str,
        steps: tuple[PlanStep, ...],
        created_by_model: str,
        now: datetime,
        version: int = 1,
        completion_conditions: tuple[str, ...] = (),
    ) -> Plan:
        return cls(
            id=new_id(),
            task_id=task_id,
            version=version,
            steps=steps,
            completion_conditions=completion_conditions,
            created_by_model=created_by_model,
            created_at=now,
        )

    def step_by_id(self, step_id: str) -> PlanStep | None:
        return next((s for s in self.steps if s.id == step_id), None)
