"""Task entity and state machine (spec sections 9.1, 10.1).

Design note on the state machine: the spec presents the happy path as a
single linear chain (CREATED → ... → COMPLETED). In practice, checkpoints
are taken at many points during both cloud and local execution (spec
section 27), not only immediately before handoff, so `CHECKPOINTING` must be
re-enterable from — and able to return to — more than one state. The
transition map below is intentionally a superset of the documented happy
path: it allows checkpoint loops during `RUNNING_CLOUD`/`RUNNING_LOCAL`/
`RECONCILING`, allows `CANCELLED` from any non-terminal state, and allows
`ABSTAINED` from the states the spec explicitly calls out (interpretation
failure, planning failure, failed capsule validation at handoff, local
model unavailability) while rejecting everything else, in particular any
transition out of a terminal state.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from mirage.domain.enums import TaskStatus
from mirage.domain.value_objects import guard_transition, new_id

TERMINAL_TASK_STATUSES: frozenset[TaskStatus] = frozenset(
    {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.ABSTAINED, TaskStatus.CANCELLED}
)

_ACTIVE_TERMINAL_EXITS: frozenset[TaskStatus] = frozenset(
    {TaskStatus.FAILED, TaskStatus.CANCELLED}
)

TASK_TRANSITIONS: dict[TaskStatus, frozenset[TaskStatus]] = {
    TaskStatus.CREATED: frozenset({TaskStatus.INTERPRETING, TaskStatus.CANCELLED}),
    TaskStatus.INTERPRETING: frozenset(
        {TaskStatus.PLANNING, TaskStatus.ABSTAINED} | _ACTIVE_TERMINAL_EXITS
    ),
    TaskStatus.PLANNING: frozenset(
        {TaskStatus.RUNNING_CLOUD, TaskStatus.ABSTAINED} | _ACTIVE_TERMINAL_EXITS
    ),
    TaskStatus.RUNNING_CLOUD: frozenset(
        {TaskStatus.CHECKPOINTING, TaskStatus.COMPLETED} | _ACTIVE_TERMINAL_EXITS
    ),
    TaskStatus.CHECKPOINTING: frozenset(
        {
            TaskStatus.RUNNING_CLOUD,
            TaskStatus.HANDOFF_PENDING,
            TaskStatus.RUNNING_LOCAL,
            TaskStatus.RECONCILING,
            TaskStatus.COMPLETED,
        }
        | _ACTIVE_TERMINAL_EXITS
    ),
    TaskStatus.HANDOFF_PENDING: frozenset(
        {TaskStatus.RUNNING_LOCAL, TaskStatus.ABSTAINED} | _ACTIVE_TERMINAL_EXITS
    ),
    TaskStatus.RUNNING_LOCAL: frozenset(
        {TaskStatus.CHECKPOINTING, TaskStatus.RECONNECTING, TaskStatus.ABSTAINED}
        | _ACTIVE_TERMINAL_EXITS
    ),
    TaskStatus.RECONNECTING: frozenset({TaskStatus.RECONCILING} | _ACTIVE_TERMINAL_EXITS),
    TaskStatus.RECONCILING: frozenset(
        {TaskStatus.CHECKPOINTING, TaskStatus.COMPLETED} | _ACTIVE_TERMINAL_EXITS
    ),
    TaskStatus.COMPLETED: frozenset(),
    TaskStatus.FAILED: frozenset(),
    TaskStatus.ABSTAINED: frozenset(),
    TaskStatus.CANCELLED: frozenset(),
}


class Task(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    original_user_message: str
    normalized_user_message: str
    objective: str | None = None
    status: TaskStatus = TaskStatus.CREATED
    active_branch_id: str | None = None
    active_plan_version: int | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None

    @classmethod
    def create(cls, original_user_message: str, normalized_user_message: str, now: datetime) -> Task:
        return cls(
            id=new_id(),
            original_user_message=original_user_message,
            normalized_user_message=normalized_user_message,
            created_at=now,
            updated_at=now,
        )

    def transition_to(self, target: TaskStatus, now: datetime) -> Task:
        guard_transition("Task", self.status, target, TASK_TRANSITIONS)
        updates: dict[str, object] = {"status": target, "updated_at": now}
        if target in TERMINAL_TASK_STATUSES:
            updates["completed_at"] = now
        return self.model_copy(update=updates)

    @property
    def is_terminal(self) -> bool:
        return self.status in TERMINAL_TASK_STATUSES
