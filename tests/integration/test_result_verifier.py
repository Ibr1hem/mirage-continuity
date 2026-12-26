"""Destination verification resolving COMMIT_UNKNOWN uncertainty
(spec section 49, Phase 07 acceptance criterion)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from mirage.application.contact_directory import ContactDirectory
from mirage.domain.branch import ExecutionBranch
from mirage.domain.enums import ActionClass, BranchType, EffectState, FailureMode
from mirage.domain.task import Task
from mirage.execution.effect_normalizer import EffectNormalizer
from mirage.execution.effect_registry import EffectRegistry
from mirage.execution.lease_authority import LeaseAuthority
from mirage.execution.result_verifier import VerificationError, verify_commit_unknown
from mirage.execution.tool_gateway import ToolGateway
from mirage.simulation.failure_injector import FailureInjector
from mirage.storage.repositories import SqlBranchRepository, SqlEffectRepository, SqlTaskRepository
from mirage.tools.mock_email import MockEmailTool

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _setup(db_session):
    task = Task.create("send report", "send report", NOW)
    SqlTaskRepository(db_session).save(task)
    branch = ExecutionBranch.create(
        task_id=task.id, branch_type=BranchType.CLOUD, model_id="mock:cloud", now=NOW
    )
    SqlBranchRepository(db_session).save(branch)
    lease = LeaseAuthority().issue(
        BranchType.CLOUD, task.id, branch.id, execution_epoch=1, checkpoint_hash="sha256:cp1", now=NOW
    )
    email_tool = MockEmailTool(FailureInjector(seed=1))
    gateway = ToolGateway({"mock_email.send": email_tool})
    registry = EffectRegistry(SqlEffectRepository(db_session))
    normalizer = EffectNormalizer(ContactDirectory.from_json_file())
    return task, branch, lease, gateway, registry, normalizer, email_tool


def test_verify_resolves_commit_then_timeout_to_committed_with_receipt(db_session) -> None:
    task, branch, lease, gateway, registry, normalizer, email_tool = _setup(db_session)
    normalized = normalizer.normalize_email(["ahmed@example.test"], "final report", "deliver_summary")
    effect, _ = registry.register_or_get(task.id, "send_summary_to_ahmed", normalized, 1, NOW)

    uncertain = gateway.execute(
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
    assert uncertain.effect.state == EffectState.COMMIT_UNKNOWN

    verified_effect, receipt = verify_commit_unknown(
        uncertain.effect, uncertain.attempt, email_tool, NOW
    )
    assert verified_effect.state == EffectState.COMMITTED
    assert receipt is not None
    assert receipt.verified is True


def test_verify_resolves_to_failed_when_provider_has_no_record(db_session) -> None:
    """If the tool never actually received/committed the request (e.g. a
    disconnect before the tool call even reached the provider), querying
    finds nothing and the effect resolves to FAILED, not left dangling."""
    task, branch, lease, gateway, registry, normalizer, email_tool = _setup(db_session)
    normalized = normalizer.normalize_email(["ahmed@example.test"], "final report", "deliver_summary")
    effect, _ = registry.register_or_get(task.id, "send_summary_to_ahmed", normalized, 1, NOW)

    # Manually construct a COMMIT_UNKNOWN effect + attempt whose idempotency
    # key was never actually invoked against the tool.
    from mirage.domain.effect import EffectAttempt

    committing = effect.transition_to(EffectState.NORMALIZED, NOW)
    committing = committing.transition_to(EffectState.AUTHORIZED, NOW)
    committing = committing.transition_to(EffectState.COMMITTING, NOW)
    uncertain_effect = committing.transition_to(EffectState.COMMIT_UNKNOWN, NOW)
    attempt = EffectAttempt.create(
        effect_id=uncertain_effect.id,
        branch_id=branch.id,
        lease_id=lease.id,
        attempt_number=1,
        request_payload={},
        request_hash="sha256:unused",
        now=NOW,
    )

    resolved_effect, receipt = verify_commit_unknown(uncertain_effect, attempt, email_tool, NOW)
    assert resolved_effect.state == EffectState.FAILED
    assert receipt is None


def test_verify_raises_if_effect_is_not_commit_unknown(db_session) -> None:
    task, branch, lease, gateway, registry, normalizer, email_tool = _setup(db_session)
    normalized = normalizer.normalize_email(["ahmed@example.test"], "x", "p")
    effect, _ = registry.register_or_get(task.id, "send_x", normalized, 1, NOW)

    from mirage.domain.effect import EffectAttempt

    attempt = EffectAttempt.create(
        effect_id=effect.id,
        branch_id=branch.id,
        lease_id=lease.id,
        attempt_number=1,
        request_payload={},
        request_hash="sha256:unused",
        now=NOW,
    )
    with pytest.raises(VerificationError):
        verify_commit_unknown(effect, attempt, email_tool, NOW)
