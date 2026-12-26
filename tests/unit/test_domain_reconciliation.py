from datetime import UTC, datetime

import pytest

from mirage.domain.enums import ConflictType, ReconciliationStatus
from mirage.domain.errors import InvalidStateTransitionError
from mirage.domain.reconciliation import ReconciliationConflict, ReconciliationRun

NOW = datetime(2026, 1, 1, tzinfo=UTC)
LATER = datetime(2026, 1, 1, 0, 1, tzinfo=UTC)


def make_run() -> ReconciliationRun:
    return ReconciliationRun.create(
        task_id="task_1", cloud_branch_id="branch_cloud", local_branch_id="branch_local", now=NOW
    )


def test_happy_path_to_completed() -> None:
    run = make_run()
    for target in [
        ReconciliationStatus.VALIDATING_BRANCHES,
        ReconciliationStatus.MATCHING_EFFECTS,
        ReconciliationStatus.CLASSIFYING_CONFLICTS,
        ReconciliationStatus.RESOLVING,
        ReconciliationStatus.CANONICALIZING,
        ReconciliationStatus.COMPLETED,
    ]:
        run = run.transition_to(target, LATER)
    assert run.status == ReconciliationStatus.COMPLETED
    assert run.completed_at == LATER


def test_manual_review_required_reachable_from_classifying_and_resolving() -> None:
    run = make_run()
    run = run.transition_to(ReconciliationStatus.VALIDATING_BRANCHES, LATER)
    run = run.transition_to(ReconciliationStatus.MATCHING_EFFECTS, LATER)
    run = run.transition_to(ReconciliationStatus.CLASSIFYING_CONFLICTS, LATER)
    run = run.transition_to(ReconciliationStatus.MANUAL_REVIEW_REQUIRED, LATER)
    assert run.status == ReconciliationStatus.MANUAL_REVIEW_REQUIRED
    with pytest.raises(InvalidStateTransitionError):
        run.transition_to(ReconciliationStatus.RESOLVING, LATER)


def test_with_conflicts_stores_typed_conflicts() -> None:
    run = make_run()
    conflict = ReconciliationConflict(
        conflict_type=ConflictType.DUPLICATE_EQUIVALENT_EFFECT,
        description="Two equivalent send-email proposals",
        related_effect_ids=("effect_1", "effect_2"),
    )
    run = run.with_conflicts((conflict,))
    assert run.conflicts[0].conflict_type == ConflictType.DUPLICATE_EQUIVALENT_EFFECT


def test_completed_run_is_terminal() -> None:
    run = make_run()
    for target in [
        ReconciliationStatus.VALIDATING_BRANCHES,
        ReconciliationStatus.MATCHING_EFFECTS,
        ReconciliationStatus.CLASSIFYING_CONFLICTS,
        ReconciliationStatus.RESOLVING,
        ReconciliationStatus.CANONICALIZING,
        ReconciliationStatus.COMPLETED,
    ]:
        run = run.transition_to(target, LATER)
    with pytest.raises(InvalidStateTransitionError):
        run.transition_to(ReconciliationStatus.RESOLVING, LATER)
