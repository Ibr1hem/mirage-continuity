from datetime import UTC, datetime, timedelta

import pytest

from mirage.domain.enums import ActionClass, LeaseStatus
from mirage.domain.errors import InvalidStateTransitionError
from mirage.domain.lease import ExecutionLease

NOW = datetime(2026, 1, 1, tzinfo=UTC)
LATER = NOW + timedelta(minutes=5)


def make_lease(expires_at: datetime | None = None) -> ExecutionLease:
    return ExecutionLease.create(
        task_id="task_1",
        branch_id="branch_1",
        execution_epoch=1,
        checkpoint_hash="sha256:abc",
        allowed_action_classes=(ActionClass.READ, ActionClass.GENERATE),
        max_tool_calls=5,
        max_external_effects=1,
        expires_at=expires_at or (NOW + timedelta(minutes=10)),
        integrity_hash="sha256:integrity",
        now=NOW,
    )


def test_lease_created_active_with_nonce() -> None:
    lease = make_lease()
    assert lease.status == LeaseStatus.ACTIVE
    assert lease.nonce
    assert lease.is_active


def test_revoke_lease() -> None:
    lease = make_lease().transition_to(LeaseStatus.REVOKED, LATER)
    assert lease.status == LeaseStatus.REVOKED
    assert lease.revoked_at == LATER


@pytest.mark.parametrize(
    "terminal",
    [LeaseStatus.EXPIRED, LeaseStatus.REVOKED, LeaseStatus.CONSUMED, LeaseStatus.INVALID],
)
def test_revoked_lease_can_never_become_active_again(terminal: LeaseStatus) -> None:
    lease = make_lease().transition_to(terminal, LATER)
    for target in LeaseStatus:
        with pytest.raises(InvalidStateTransitionError):
            lease.transition_to(target, LATER)


def test_is_expired() -> None:
    lease = make_lease(expires_at=NOW + timedelta(minutes=1))
    assert not lease.is_expired(NOW)
    assert lease.is_expired(NOW + timedelta(minutes=2))
