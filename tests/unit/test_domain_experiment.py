from datetime import UTC, datetime

import pytest

from mirage.domain.enums import ExperimentStatus
from mirage.domain.errors import InvalidStateTransitionError
from mirage.domain.experiment import ExperimentRun

NOW = datetime(2026, 1, 1, tzinfo=UTC)
LATER = datetime(2026, 1, 1, 0, 1, tzinfo=UTC)


def make_run() -> ExperimentRun:
    return ExperimentRun.create(
        scenario_name="commit-then-timeout-email",
        baseline_name="MIRAGE",
        configuration={"seed": 42},
        now=NOW,
    )


def test_happy_path_to_completed_with_metrics() -> None:
    run = make_run().transition_to(ExperimentStatus.RUNNING, LATER)
    run = run.with_metrics(
        metrics={"duplicate_effect_count": 0.0}, result={"task_completed": True}
    )
    run = run.transition_to(ExperimentStatus.COMPLETED, LATER)
    assert run.status == ExperimentStatus.COMPLETED
    assert run.metrics["duplicate_effect_count"] == 0.0
    assert run.result["task_completed"] is True


def test_cannot_skip_running_state() -> None:
    run = make_run()
    with pytest.raises(InvalidStateTransitionError):
        run.transition_to(ExperimentStatus.COMPLETED, LATER)


def test_completed_is_terminal() -> None:
    run = make_run().transition_to(ExperimentStatus.RUNNING, LATER)
    run = run.transition_to(ExperimentStatus.COMPLETED, LATER)
    with pytest.raises(InvalidStateTransitionError):
        run.transition_to(ExperimentStatus.RUNNING, LATER)
