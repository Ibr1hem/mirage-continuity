"""ReconciliationRun entity and state machine (spec sections 9.11, 10.3)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from mirage.domain.enums import ConflictType, ReconciliationStatus
from mirage.domain.value_objects import guard_transition, new_id

RECONCILIATION_TRANSITIONS: dict[ReconciliationStatus, frozenset[ReconciliationStatus]] = {
    ReconciliationStatus.CREATED: frozenset(
        {ReconciliationStatus.VALIDATING_BRANCHES, ReconciliationStatus.FAILED}
    ),
    ReconciliationStatus.VALIDATING_BRANCHES: frozenset(
        {ReconciliationStatus.MATCHING_EFFECTS, ReconciliationStatus.FAILED}
    ),
    ReconciliationStatus.MATCHING_EFFECTS: frozenset(
        {ReconciliationStatus.CLASSIFYING_CONFLICTS, ReconciliationStatus.FAILED}
    ),
    ReconciliationStatus.CLASSIFYING_CONFLICTS: frozenset(
        {
            ReconciliationStatus.RESOLVING,
            ReconciliationStatus.MANUAL_REVIEW_REQUIRED,
            ReconciliationStatus.FAILED,
        }
    ),
    ReconciliationStatus.RESOLVING: frozenset(
        {
            ReconciliationStatus.CANONICALIZING,
            ReconciliationStatus.MANUAL_REVIEW_REQUIRED,
            ReconciliationStatus.FAILED,
        }
    ),
    ReconciliationStatus.CANONICALIZING: frozenset(
        {ReconciliationStatus.COMPLETED, ReconciliationStatus.FAILED}
    ),
    ReconciliationStatus.COMPLETED: frozenset(),
    ReconciliationStatus.FAILED: frozenset(),
    ReconciliationStatus.MANUAL_REVIEW_REQUIRED: frozenset(),
}


class ReconciliationConflict(BaseModel):
    model_config = ConfigDict(frozen=True)

    conflict_type: ConflictType
    description: str
    related_effect_ids: tuple[str, ...] = ()
    related_branch_ids: tuple[str, ...] = ()


class ReconciliationRun(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    task_id: str
    cloud_branch_id: str
    local_branch_id: str
    status: ReconciliationStatus = ReconciliationStatus.CREATED
    conflicts: tuple[ReconciliationConflict, ...] = Field(default_factory=tuple)
    resolution: str | None = None
    canonical_branch_id: str | None = None
    started_at: datetime
    completed_at: datetime | None = None

    @classmethod
    def create(
        cls, task_id: str, cloud_branch_id: str, local_branch_id: str, now: datetime
    ) -> ReconciliationRun:
        return cls(
            id=new_id(),
            task_id=task_id,
            cloud_branch_id=cloud_branch_id,
            local_branch_id=local_branch_id,
            started_at=now,
        )

    def transition_to(self, target: ReconciliationStatus, now: datetime) -> ReconciliationRun:
        guard_transition("ReconciliationRun", self.status, target, RECONCILIATION_TRANSITIONS)
        updates: dict[str, object] = {"status": target}
        if target in (ReconciliationStatus.COMPLETED, ReconciliationStatus.FAILED):
            updates["completed_at"] = now
        return self.model_copy(update=updates)

    def with_conflicts(self, conflicts: tuple[ReconciliationConflict, ...]) -> ReconciliationRun:
        return self.model_copy(update={"conflicts": conflicts})
