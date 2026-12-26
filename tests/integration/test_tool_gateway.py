"""End-to-end tool gateway tests (spec section 24): lease validation,
effect state machine advancement, tool execution, and the invariants that
make blind retry structurally impossible."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from mirage.application.contact_directory import ContactDirectory
from mirage.domain.branch import ExecutionBranch
from mirage.domain.enums import ActionClass, BranchType, EffectState, FailureMode
from mirage.domain.task import Task
from mirage.execution.effect_normalizer import EffectNormalizer
from mirage.execution.effect_registry import EffectRegistry
from mirage.execution.lease_authority import LeaseAuthority
from mirage.execution.tool_gateway import (
    BlindRetryError,
    ToolExecutionResult,
    ToolGateway,
    ToolNotFoundError,
)
from mirage.simulation.failure_injector import FailureInjector
from mirage.storage.repositories import SqlBranchRepository, SqlEffectRepository, SqlTaskRepository
from mirage.tools.mock_calendar import MockCalendarTool
from mirage.tools.mock_email import MockEmailTool
from mirage.tools.virtual_files import VirtualFileReadTool, VirtualFileWriteTool

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _setup(db_session):
    task = Task.create("send report to ahmed", "send report to ahmed", NOW)
    SqlTaskRepository(db_session).save(task)
    branch = ExecutionBranch.create(
        task_id=task.id, branch_type=BranchType.CLOUD, model_id="mock:cloud", now=NOW
    )
    SqlBranchRepository(db_session).save(branch)

    lease_authority = LeaseAuthority()
    lease = lease_authority.issue(
        BranchType.CLOUD, task.id, branch.id, execution_epoch=1, checkpoint_hash="sha256:cp1", now=NOW
    )

    injector = FailureInjector(seed=1)
    gateway = ToolGateway(
        {
            "mock_email.send": MockEmailTool(injector),
            "virtual_file.read": VirtualFileReadTool(),
            "virtual_file.write": VirtualFileWriteTool(),
            "mock_calendar.create": MockCalendarTool(injector),
        }
    )
    registry = EffectRegistry(SqlEffectRepository(db_session))
    normalizer = EffectNormalizer(ContactDirectory.from_json_file())
    return task, branch, lease, gateway, registry, normalizer


def test_successful_email_send_ends_committed(db_session) -> None:
    task, branch, lease, gateway, registry, normalizer = _setup(db_session)
    normalized = normalizer.normalize_email(["ahmed@example.test"], "final report", "deliver_summary")
    effect, _ = registry.register_or_get(task.id, "send_summary_to_ahmed", normalized, 1, NOW)

    result = gateway.execute(
        effect=effect,
        lease=lease,
        action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
        tool_name="mock_email.send",
        branch_id=branch.id,
        tool_target=normalized.canonical_target,
        tool_payload=normalized.canonical_payload,
        attempt_number=1,
        now=NOW,
    )
    assert isinstance(result, ToolExecutionResult)
    assert result.effect.state == EffectState.COMMITTED
    assert result.receipt is not None
    assert result.receipt.verified is True


def test_commit_then_timeout_ends_commit_unknown_not_failed(db_session) -> None:
    """Spec section 49 (Phase 07): "COMMIT_THEN_TIMEOUT yields
    COMMIT_UNKNOWN" — never FAILED (invariant 5)."""
    task, branch, lease, gateway, registry, normalizer = _setup(db_session)
    normalized = normalizer.normalize_email(["ahmed@example.test"], "final report", "deliver_summary")
    effect, _ = registry.register_or_get(task.id, "send_summary_to_ahmed", normalized, 1, NOW)

    result = gateway.execute(
        effect=effect,
        lease=lease,
        action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
        tool_name="mock_email.send",
        branch_id=branch.id,
        tool_target=normalized.canonical_target,
        tool_payload=normalized.canonical_payload,
        attempt_number=1,
        now=NOW,
        failure_mode=FailureMode.COMMIT_THEN_TIMEOUT,
    )
    assert result.effect.state == EffectState.COMMIT_UNKNOWN
    assert result.effect.state != EffectState.FAILED


def test_blind_retry_on_commit_unknown_effect_is_refused(db_session) -> None:
    """Invariant 6: no blind retry after COMMIT_UNKNOWN."""
    task, branch, lease, gateway, registry, normalizer = _setup(db_session)
    normalized = normalizer.normalize_email(["ahmed@example.test"], "final report", "deliver_summary")
    effect, _ = registry.register_or_get(task.id, "send_summary_to_ahmed", normalized, 1, NOW)

    first = gateway.execute(
        effect=effect,
        lease=lease,
        action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
        tool_name="mock_email.send",
        branch_id=branch.id,
        tool_target=normalized.canonical_target,
        tool_payload=normalized.canonical_payload,
        attempt_number=1,
        now=NOW,
        failure_mode=FailureMode.COMMIT_THEN_TIMEOUT,
    )

    with pytest.raises(BlindRetryError):
        gateway.execute(
            effect=first.effect,
            lease=lease,
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            tool_name="mock_email.send",
            branch_id=branch.id,
            tool_target=normalized.canonical_target,
            tool_payload=normalized.canonical_payload,
            attempt_number=2,
            now=NOW,
        )


def test_blind_retry_on_committed_effect_is_refused(db_session) -> None:
    task, branch, lease, gateway, registry, normalizer = _setup(db_session)
    normalized = normalizer.normalize_email(["ahmed@example.test"], "final report", "deliver_summary")
    effect, _ = registry.register_or_get(task.id, "send_summary_to_ahmed", normalized, 1, NOW)

    first = gateway.execute(
        effect=effect,
        lease=lease,
        action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
        tool_name="mock_email.send",
        branch_id=branch.id,
        tool_target=normalized.canonical_target,
        tool_payload=normalized.canonical_payload,
        attempt_number=1,
        now=NOW,
    )
    assert first.effect.state == EffectState.COMMITTED

    with pytest.raises(BlindRetryError):
        gateway.execute(
            effect=first.effect,
            lease=lease,
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            tool_name="mock_email.send",
            branch_id=branch.id,
            tool_target=normalized.canonical_target,
            tool_payload=normalized.canonical_payload,
            attempt_number=2,
            now=NOW,
        )


def test_prohibited_action_for_local_branch_is_denied_before_tool_runs(db_session) -> None:
    task, branch, _cloud_lease, gateway, registry, normalizer = _setup(db_session)
    local_branch = ExecutionBranch.create(
        task_id=task.id, branch_type=BranchType.LOCAL, model_id="ollama:qwen3:4b", now=NOW
    )
    SqlBranchRepository(db_session).save(local_branch)
    local_lease = LeaseAuthority().issue(
        BranchType.LOCAL, task.id, local_branch.id, execution_epoch=2, checkpoint_hash="sha256:cp2", now=NOW
    )
    normalized = normalizer.normalize_email(["ahmed@example.test"], "final report", "deliver_summary")
    effect, _ = registry.register_or_get(task.id, "send_summary_to_ahmed", normalized, 2, NOW)

    from mirage.execution.lease_authority import LeaseValidationError

    with pytest.raises(LeaseValidationError, match="prohibited"):
        gateway.execute(
            effect=effect,
            lease=local_lease,
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            tool_name="mock_email.send",
            branch_id=local_branch.id,
            tool_target=normalized.canonical_target,
            tool_payload=normalized.canonical_payload,
            attempt_number=1,
            now=NOW,
        )
    # Nothing was ever attempted against the tool.
    assert effect.state == EffectState.PROPOSED


def test_unknown_tool_name_raises(db_session) -> None:
    task, branch, lease, gateway, registry, normalizer = _setup(db_session)
    normalized = normalizer.normalize_email(["ahmed@example.test"], "x", "p")
    effect, _ = registry.register_or_get(task.id, "send_x", normalized, 1, NOW)
    with pytest.raises(ToolNotFoundError):
        gateway.execute(
            effect=effect,
            lease=lease,
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            tool_name="not_a_real_tool",
            branch_id=branch.id,
            tool_target=normalized.canonical_target,
            tool_payload=normalized.canonical_payload,
            attempt_number=1,
            now=NOW,
        )


def test_expired_lease_denies_execution(db_session) -> None:
    task, branch, _lease, gateway, registry, normalizer = _setup(db_session)
    short_authority = LeaseAuthority()
    from mirage.execution.lease_authority import default_cloud_policy

    expiring_lease = short_authority.issue(
        BranchType.CLOUD,
        task.id,
        branch.id,
        execution_epoch=1,
        checkpoint_hash="sha256:cp1",
        now=NOW,
        policy_override=default_cloud_policy(lease_duration=timedelta(seconds=1)),
    )
    normalized = normalizer.normalize_email(["ahmed@example.test"], "x", "p")
    effect, _ = registry.register_or_get(task.id, "send_x", normalized, 1, NOW)

    from mirage.execution.lease_authority import LeaseValidationError

    with pytest.raises(LeaseValidationError, match="expired"):
        gateway.execute(
            effect=effect,
            lease=expiring_lease,
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            tool_name="mock_email.send",
            branch_id=branch.id,
            tool_target=normalized.canonical_target,
            tool_payload=normalized.canonical_payload,
            attempt_number=1,
            now=NOW + timedelta(minutes=5),
        )
