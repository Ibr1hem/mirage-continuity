"""Property tests for domain state machines (spec section 47).

These test the shared `guard_transition` primitive against every entity's
transition table using arbitrary (current, target) pairs, plus explicit
structural properties encoding invariants 7 and 11 (spec section 3):
revoked/expired leases never re-validate, and a committed effect never
transitions back out.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from mirage.domain.branch import BRANCH_TRANSITIONS
from mirage.domain.effect import EFFECT_TRANSITIONS, CanonicalEffect
from mirage.domain.enums import (
    BranchStatus,
    EffectState,
    EffectType,
    ExperimentStatus,
    LeaseStatus,
    PlanStepStatus,
    ReconciliationStatus,
    TaskStatus,
)
from mirage.domain.errors import InvalidStateTransitionError
from mirage.domain.experiment import EXPERIMENT_TRANSITIONS
from mirage.domain.lease import LEASE_TRANSITIONS
from mirage.domain.plan import PLAN_STEP_TRANSITIONS
from mirage.domain.reconciliation import RECONCILIATION_TRANSITIONS
from mirage.domain.task import TASK_TRANSITIONS
from mirage.domain.value_objects import guard_transition

NOW = datetime(2026, 1, 1, tzinfo=UTC)

STATE_MACHINES = [
    ("Task", TaskStatus, TASK_TRANSITIONS),
    ("Effect", EffectState, EFFECT_TRANSITIONS),
    ("Lease", LeaseStatus, LEASE_TRANSITIONS),
    ("Branch", BranchStatus, BRANCH_TRANSITIONS),
    ("Reconciliation", ReconciliationStatus, RECONCILIATION_TRANSITIONS),
    ("Experiment", ExperimentStatus, EXPERIMENT_TRANSITIONS),
    ("PlanStep", PlanStepStatus, PLAN_STEP_TRANSITIONS),
]


@pytest.mark.parametrize("name,enum_cls,transitions", STATE_MACHINES)
@given(data=st.data())
def test_guard_matches_transition_table_exactly(name, enum_cls, transitions, data) -> None:
    current = data.draw(st.sampled_from(list(enum_cls)))
    target = data.draw(st.sampled_from(list(enum_cls)))
    allowed = target in transitions.get(current, frozenset())

    if allowed:
        guard_transition(name, current, target, transitions)
    else:
        with pytest.raises(InvalidStateTransitionError):
            guard_transition(name, current, target, transitions)


@pytest.mark.parametrize(
    "terminal",
    [LeaseStatus.EXPIRED, LeaseStatus.REVOKED, LeaseStatus.CONSUMED, LeaseStatus.INVALID],
)
def test_lease_terminal_states_have_no_outgoing_transitions(terminal: LeaseStatus) -> None:
    """Invariant 7: a revoked (or otherwise terminal) lease can never become valid again."""
    assert LEASE_TRANSITIONS[terminal] == frozenset()


def test_committed_effect_has_no_outgoing_transitions() -> None:
    """Invariant 11: a committed effect cannot transition back to pending or failed."""
    assert EFFECT_TRANSITIONS[EffectState.COMMITTED] == frozenset()


def test_commit_unknown_never_permits_blind_retry_into_committing() -> None:
    """Invariants 5 and 6: COMMIT_UNKNOWN is not FAILED and must not retry blindly."""
    assert EffectState.COMMITTING not in EFFECT_TRANSITIONS[EffectState.COMMIT_UNKNOWN]
    assert EffectState.COMMIT_UNKNOWN != EffectState.FAILED


@given(
    original=st.text(min_size=1, max_size=80),
    normalized=st.text(min_size=1, max_size=80),
)
def test_task_serialization_round_trip_is_deterministic(original: str, normalized: str) -> None:
    from mirage.domain.task import Task

    task = Task.create(original, normalized, NOW)
    dumped_a = task.model_dump_json()
    dumped_b = task.model_dump_json()
    assert dumped_a == dumped_b
    assert Task.model_validate_json(dumped_a) == task


@given(
    logical_action_id=st.text(min_size=1, max_size=40),
    fingerprint=st.text(min_size=1, max_size=40),
)
def test_effect_serialization_round_trip_is_deterministic(
    logical_action_id: str, fingerprint: str
) -> None:
    effect = CanonicalEffect.create(
        task_id="task_1",
        logical_action_id=logical_action_id,
        effect_type=EffectType.SEND_EMAIL,
        canonical_target={"recipients": ["ahmed@example.test"]},
        canonical_payload={"subject": "final report"},
        semantic_fingerprint=fingerprint,
        execution_epoch=1,
        now=NOW,
    )
    dumped_a = effect.model_dump_json()
    dumped_b = effect.model_dump_json()
    assert dumped_a == dumped_b
    assert CanonicalEffect.model_validate_json(dumped_a) == effect
