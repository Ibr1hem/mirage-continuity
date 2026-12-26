from datetime import UTC, datetime, timedelta

import pytest

from mirage.domain.enums import ActionClass, BranchType, LeaseStatus
from mirage.domain.errors import InvalidStateTransitionError
from mirage.execution.lease_authority import (
    DEFAULT_CLOUD_ALLOWED_ACTIONS,
    DEFAULT_LOCAL_ALLOWED_ACTIONS,
    LeaseAuthority,
    LeasePolicy,
    LeaseValidationContext,
    LeaseValidationError,
    default_cloud_policy,
    default_local_policy,
    validate_lease_for_action,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_default_local_scope_is_subset_of_default_cloud_scope() -> None:
    """Invariant 9: local may receive equal or lower authority than cloud,
    never silently more — enforced structurally on the defaults."""
    assert DEFAULT_LOCAL_ALLOWED_ACTIONS.issubset(DEFAULT_CLOUD_ALLOWED_ACTIONS)


def test_cloud_and_local_default_scopes_differ() -> None:
    assert DEFAULT_CLOUD_ALLOWED_ACTIONS != DEFAULT_LOCAL_ALLOWED_ACTIONS
    assert ActionClass.SEND_EXTERNAL_MESSAGE in DEFAULT_CLOUD_ALLOWED_ACTIONS
    assert ActionClass.SEND_EXTERNAL_MESSAGE not in DEFAULT_LOCAL_ALLOWED_ACTIONS


def test_issue_cloud_lease_uses_cloud_policy() -> None:
    authority = LeaseAuthority()
    lease = authority.issue(
        BranchType.CLOUD, "task_1", "branch_1", 1, "sha256:cp1", NOW
    )
    assert ActionClass.SEND_EXTERNAL_MESSAGE in lease.allowed_action_classes
    assert lease.status == LeaseStatus.ACTIVE


def test_issue_local_lease_uses_restricted_local_policy() -> None:
    authority = LeaseAuthority()
    lease = authority.issue(
        BranchType.LOCAL, "task_1", "branch_1", 1, "sha256:cp1", NOW
    )
    assert ActionClass.SEND_EXTERNAL_MESSAGE not in lease.allowed_action_classes
    assert ActionClass.SEND_EXTERNAL_MESSAGE in lease.prohibited_action_classes
    assert ActionClass.CREATE_FILE in lease.allowed_action_classes


def test_explicit_experiment_fixture_override_can_grant_local_higher_risk_action() -> None:
    """Spec section 22: "A local lease may allow a higher-risk action only
    in an explicit experiment fixture" — this is that escape hatch."""
    authority = LeaseAuthority()
    experiment_policy = LeasePolicy(
        allowed_action_classes=frozenset({ActionClass.SEND_EXTERNAL_MESSAGE}),
        prohibited_action_classes=frozenset(),
        allowed_tool_names=frozenset({"mock_email.send"}),
        max_tool_calls=1,
        max_external_effects=1,
        lease_duration=timedelta(minutes=5),
    )
    lease = authority.issue(
        BranchType.LOCAL,
        "task_1",
        "branch_1",
        1,
        "sha256:cp1",
        NOW,
        policy_override=experiment_policy,
    )
    assert ActionClass.SEND_EXTERNAL_MESSAGE in lease.allowed_action_classes


def test_validate_lease_for_action_succeeds_for_permitted_action() -> None:
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.CLOUD, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    validate_lease_for_action(
        lease,
        LeaseValidationContext(
            task_id="task_1",
            branch_id="branch_1",
            execution_epoch=1,
            checkpoint_hash="sha256:cp1",
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            tool_name="mock_email.send",
            now=NOW,
        ),
    )


def test_prohibited_local_action_denied() -> None:
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.LOCAL, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    with pytest.raises(LeaseValidationError, match="prohibited"):
        validate_lease_for_action(
            lease,
            LeaseValidationContext(
                task_id="task_1",
                branch_id="branch_1",
                execution_epoch=1,
                checkpoint_hash="sha256:cp1",
                action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
                now=NOW,
            ),
        )


def test_unlisted_action_class_denied() -> None:
    """UPDATE_FILE is in neither the local allow-list nor the local
    prohibit-list — it must still be denied (default-deny, not
    default-allow)."""
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.LOCAL, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    assert ActionClass.UPDATE_FILE not in lease.allowed_action_classes
    assert ActionClass.UPDATE_FILE not in lease.prohibited_action_classes
    with pytest.raises(LeaseValidationError, match="not permitted"):
        validate_lease_for_action(
            lease,
            LeaseValidationContext(
                task_id="task_1",
                branch_id="branch_1",
                execution_epoch=1,
                checkpoint_hash="sha256:cp1",
                action_class=ActionClass.UPDATE_FILE,
                now=NOW,
            ),
        )


def test_expired_lease_denied() -> None:
    authority = LeaseAuthority(local_policy=default_local_policy(lease_duration=timedelta(minutes=1)))
    lease = authority.issue(BranchType.LOCAL, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    with pytest.raises(LeaseValidationError, match="expired"):
        validate_lease_for_action(
            lease,
            LeaseValidationContext(
                task_id="task_1",
                branch_id="branch_1",
                execution_epoch=1,
                checkpoint_hash="sha256:cp1",
                action_class=ActionClass.READ,
                now=NOW + timedelta(minutes=5),
            ),
        )


def test_revoked_lease_denied() -> None:
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.CLOUD, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    revoked = authority.revoke(lease, NOW)
    assert revoked.status == LeaseStatus.REVOKED
    with pytest.raises(LeaseValidationError, match="not active"):
        validate_lease_for_action(
            revoked,
            LeaseValidationContext(
                task_id="task_1",
                branch_id="branch_1",
                execution_epoch=1,
                checkpoint_hash="sha256:cp1",
                action_class=ActionClass.READ,
                now=NOW,
            ),
        )


def test_revoked_lease_can_never_become_active_again() -> None:
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.CLOUD, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    revoked = authority.revoke(lease, NOW)
    with pytest.raises(InvalidStateTransitionError):
        revoked.transition_to(LeaseStatus.ACTIVE, NOW)


@pytest.mark.parametrize(
    "terminal_status", [LeaseStatus.EXPIRED, LeaseStatus.REVOKED, LeaseStatus.CONSUMED, LeaseStatus.INVALID]
)
def test_all_non_active_lease_states_are_denied(terminal_status: LeaseStatus) -> None:
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.CLOUD, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    non_active = lease.model_copy(update={"status": terminal_status})
    with pytest.raises(LeaseValidationError, match="not active"):
        validate_lease_for_action(
            non_active,
            LeaseValidationContext(
                task_id="task_1",
                branch_id="branch_1",
                execution_epoch=1,
                checkpoint_hash="sha256:cp1",
                action_class=ActionClass.READ,
                now=NOW,
            ),
        )


def test_stale_checkpoint_denied() -> None:
    """Invariant 8: a stale checkpoint cannot authorize execution in a
    newer causal epoch."""
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.CLOUD, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    with pytest.raises(LeaseValidationError, match="stale checkpoint"):
        validate_lease_for_action(
            lease,
            LeaseValidationContext(
                task_id="task_1",
                branch_id="branch_1",
                execution_epoch=1,
                checkpoint_hash="sha256:cp2_newer",
                action_class=ActionClass.READ,
                now=NOW,
            ),
        )


def test_stale_execution_epoch_denied() -> None:
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.CLOUD, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    with pytest.raises(LeaseValidationError, match="epoch"):
        validate_lease_for_action(
            lease,
            LeaseValidationContext(
                task_id="task_1",
                branch_id="branch_1",
                execution_epoch=2,
                checkpoint_hash="sha256:cp1",
                action_class=ActionClass.READ,
                now=NOW,
            ),
        )


def test_mismatched_task_or_branch_denied() -> None:
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.CLOUD, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    with pytest.raises(LeaseValidationError, match="task_id"):
        validate_lease_for_action(
            lease,
            LeaseValidationContext(
                task_id="task_other",
                branch_id="branch_1",
                execution_epoch=1,
                checkpoint_hash="sha256:cp1",
                action_class=ActionClass.READ,
                now=NOW,
            ),
        )


def test_disallowed_tool_denied() -> None:
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.LOCAL, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    with pytest.raises(LeaseValidationError, match="tool"):
        validate_lease_for_action(
            lease,
            LeaseValidationContext(
                task_id="task_1",
                branch_id="branch_1",
                execution_epoch=1,
                checkpoint_hash="sha256:cp1",
                action_class=ActionClass.READ,
                tool_name="mock_email.send",
                now=NOW,
            ),
        )


def test_expire_if_due_transitions_expired_lease() -> None:
    authority = LeaseAuthority(local_policy=default_local_policy(lease_duration=timedelta(minutes=1)))
    lease = authority.issue(BranchType.LOCAL, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    updated = authority.expire_if_due(lease, NOW + timedelta(minutes=5))
    assert updated.status == LeaseStatus.EXPIRED


def test_expire_if_due_leaves_unexpired_lease_active() -> None:
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.CLOUD, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    updated = authority.expire_if_due(lease, NOW + timedelta(minutes=1))
    assert updated.status == LeaseStatus.ACTIVE


def test_verify_integrity_true_for_freshly_issued_lease() -> None:
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.CLOUD, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    assert authority.verify_integrity(lease) is True


def test_verify_integrity_false_when_fields_tampered_without_updating_hash() -> None:
    authority = LeaseAuthority()
    lease = authority.issue(BranchType.LOCAL, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    tampered = lease.model_copy(
        update={"allowed_action_classes": (*lease.allowed_action_classes, ActionClass.SEND_EXTERNAL_MESSAGE)}
    )
    assert authority.verify_integrity(tampered) is False


def test_default_cloud_and_local_policy_factories_are_independent_instances() -> None:
    assert default_cloud_policy() is not default_local_policy()
