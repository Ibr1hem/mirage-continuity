"""Property tests for execution leases (spec section 47):
"Revoked leases never validate. Expired leases never validate."
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from mirage.domain.enums import ActionClass, BranchType
from mirage.execution.lease_authority import (
    LeaseAuthority,
    LeaseValidationContext,
    LeaseValidationError,
    default_local_policy,
    validate_lease_for_action,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


@given(
    action_class=st.sampled_from(list(ActionClass)),
    tool_name=st.sampled_from([None, "virtual_file.read", "mock_email.send"]),
)
def test_revoked_lease_never_validates_for_any_action_or_tool(
    action_class: ActionClass, tool_name: str | None
) -> None:
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.CLOUD, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    revoked = authority.revoke(lease, NOW)
    with pytest.raises(LeaseValidationError):
        validate_lease_for_action(
            revoked,
            LeaseValidationContext(
                task_id="task_1",
                branch_id="branch_1",
                execution_epoch=1,
                checkpoint_hash="sha256:cp1",
                action_class=action_class,
                tool_name=tool_name,
                now=NOW,
            ),
        )


@given(
    action_class=st.sampled_from(list(ActionClass)),
    minutes_after_expiry=st.integers(min_value=0, max_value=100_000),
)
def test_expired_lease_never_validates_regardless_of_how_long_ago(
    action_class: ActionClass, minutes_after_expiry: int
) -> None:
    authority = LeaseAuthority(local_policy=default_local_policy(lease_duration=timedelta(minutes=1)))
    lease = authority.issue(BranchType.LOCAL, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    with pytest.raises(LeaseValidationError):
        validate_lease_for_action(
            lease,
            LeaseValidationContext(
                task_id="task_1",
                branch_id="branch_1",
                execution_epoch=1,
                checkpoint_hash="sha256:cp1",
                action_class=action_class,
                now=NOW + timedelta(minutes=1 + minutes_after_expiry),
            ),
        )
