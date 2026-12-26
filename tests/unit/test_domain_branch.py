from datetime import UTC, datetime

import pytest

from mirage.domain.branch import ExecutionBranch
from mirage.domain.enums import BranchStatus, BranchType
from mirage.domain.errors import InvalidStateTransitionError

NOW = datetime(2026, 1, 1, tzinfo=UTC)
LATER = datetime(2026, 1, 1, 0, 1, tzinfo=UTC)


def make_branch() -> ExecutionBranch:
    return ExecutionBranch.create(
        task_id="task_1", branch_type=BranchType.CLOUD, model_id="mock:cloud", now=NOW
    )


def test_pause_and_resume() -> None:
    branch = make_branch()
    branch = branch.transition_to(BranchStatus.PAUSED, LATER)
    assert branch.status == BranchStatus.PAUSED
    branch = branch.transition_to(BranchStatus.ACTIVE, LATER)
    assert branch.status == BranchStatus.ACTIVE


def test_close_sets_closed_at() -> None:
    branch = make_branch().transition_to(BranchStatus.CLOSED, LATER)
    assert branch.status == BranchStatus.CLOSED
    assert branch.closed_at == LATER


def test_closed_branch_is_terminal() -> None:
    branch = make_branch().transition_to(BranchStatus.CLOSED, LATER)
    with pytest.raises(InvalidStateTransitionError):
        branch.transition_to(BranchStatus.ACTIVE, LATER)


def test_local_branch_has_parent() -> None:
    cloud = make_branch()
    local = ExecutionBranch.create(
        task_id="task_1",
        branch_type=BranchType.LOCAL,
        model_id="ollama:qwen3:4b",
        now=LATER,
        parent_branch_id=cloud.id,
        execution_epoch=2,
    )
    assert local.parent_branch_id == cloud.id
    assert local.execution_epoch == 2
