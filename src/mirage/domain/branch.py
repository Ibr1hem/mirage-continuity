"""ExecutionBranch entity (spec section 9.4)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from mirage.domain.enums import BranchStatus, BranchType
from mirage.domain.value_objects import guard_transition, new_id

BRANCH_TRANSITIONS: dict[BranchStatus, frozenset[BranchStatus]] = {
    BranchStatus.ACTIVE: frozenset({BranchStatus.PAUSED, BranchStatus.CLOSED}),
    BranchStatus.PAUSED: frozenset({BranchStatus.ACTIVE, BranchStatus.CLOSED}),
    BranchStatus.CLOSED: frozenset(),
}


class ExecutionBranch(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    task_id: str
    branch_type: BranchType
    parent_branch_id: str | None = None
    model_id: str
    execution_epoch: int = 1
    status: BranchStatus = BranchStatus.ACTIVE
    created_at: datetime
    closed_at: datetime | None = None

    @classmethod
    def create(
        cls,
        task_id: str,
        branch_type: BranchType,
        model_id: str,
        now: datetime,
        parent_branch_id: str | None = None,
        execution_epoch: int = 1,
    ) -> ExecutionBranch:
        return cls(
            id=new_id(),
            task_id=task_id,
            branch_type=branch_type,
            parent_branch_id=parent_branch_id,
            model_id=model_id,
            execution_epoch=execution_epoch,
            created_at=now,
        )

    def transition_to(self, target: BranchStatus, now: datetime) -> ExecutionBranch:
        guard_transition("ExecutionBranch", self.status, target, BRANCH_TRANSITIONS)
        updates: dict[str, object] = {"status": target}
        if target == BranchStatus.CLOSED:
            updates["closed_at"] = now
        return self.model_copy(update=updates)
