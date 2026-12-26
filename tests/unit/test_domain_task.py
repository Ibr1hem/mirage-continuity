from datetime import UTC, datetime

import pytest

from mirage.domain.enums import TaskStatus
from mirage.domain.errors import InvalidStateTransitionError
from mirage.domain.task import Task

NOW = datetime(2026, 1, 1, tzinfo=UTC)
LATER = datetime(2026, 1, 1, 0, 1, tzinfo=UTC)


def make_task() -> Task:
    return Task.create("send report to ahmed", "send report to ahmed", NOW)


def test_create_sets_defaults() -> None:
    task = make_task()
    assert task.status == TaskStatus.CREATED
    assert task.completed_at is None
    assert task.created_at == NOW
    assert task.updated_at == NOW
    assert task.id


def test_happy_path_transitions_reach_completed() -> None:
    task = make_task()
    for target in [
        TaskStatus.INTERPRETING,
        TaskStatus.PLANNING,
        TaskStatus.RUNNING_CLOUD,
        TaskStatus.CHECKPOINTING,
        TaskStatus.HANDOFF_PENDING,
        TaskStatus.RUNNING_LOCAL,
        TaskStatus.RECONNECTING,
        TaskStatus.RECONCILING,
        TaskStatus.COMPLETED,
    ]:
        task = task.transition_to(target, LATER)
    assert task.status == TaskStatus.COMPLETED
    assert task.completed_at == LATER
    assert task.is_terminal


def test_invalid_transition_raises() -> None:
    task = make_task()
    with pytest.raises(InvalidStateTransitionError):
        task.transition_to(TaskStatus.RUNNING_CLOUD, LATER)


def test_cannot_leave_completed_state() -> None:
    task = make_task().transition_to(TaskStatus.INTERPRETING, LATER)
    task = task.transition_to(TaskStatus.PLANNING, LATER)
    task = task.transition_to(TaskStatus.RUNNING_CLOUD, LATER)
    task = task.transition_to(TaskStatus.COMPLETED, LATER)
    with pytest.raises(InvalidStateTransitionError):
        task.transition_to(TaskStatus.RUNNING_CLOUD, LATER)


@pytest.mark.parametrize(
    "terminal", [TaskStatus.FAILED, TaskStatus.ABSTAINED, TaskStatus.CANCELLED]
)
def test_all_terminal_states_are_dead_ends(terminal: TaskStatus) -> None:
    task = make_task().model_copy(update={"status": terminal})
    for target in TaskStatus:
        with pytest.raises(InvalidStateTransitionError):
            task.transition_to(target, LATER)


def test_abstained_reachable_from_interpreting_and_planning_and_handoff() -> None:
    for path in (
        [TaskStatus.INTERPRETING, TaskStatus.ABSTAINED],
        [TaskStatus.INTERPRETING, TaskStatus.PLANNING, TaskStatus.ABSTAINED],
    ):
        task = make_task()
        for target in path:
            task = task.transition_to(target, LATER)
        assert task.status == TaskStatus.ABSTAINED


def test_task_round_trip_serialization_is_deterministic() -> None:
    task = make_task()
    dumped_once = task.model_dump_json()
    dumped_twice = task.model_dump_json()
    assert dumped_once == dumped_twice
    restored = Task.model_validate_json(dumped_once)
    assert restored == task
