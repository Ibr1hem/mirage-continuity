"""Adversarial tests: forcing an effect backward through its state
machine, retrying blindly after uncertainty, and injecting a duplicate
`CanonicalEffect` directly into storage (bypassing `EffectRegistry`
entirely — the way a compromised caller or a bug that skips the registry
would). Each of these is a distinct invariant (3, 6, 10, 11) with its own
structural guard, not just a convention.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from mirage.application.contact_directory import ContactDirectory
from mirage.domain.effect import EFFECT_TRANSITIONS, CanonicalEffect
from mirage.domain.enums import ActionClass, BranchType, EffectState, EffectType, FailureMode
from mirage.domain.errors import InvalidStateTransitionError
from mirage.domain.task import Task
from mirage.execution.effect_identity import compute_semantic_fingerprint
from mirage.execution.effect_normalizer import EffectNormalizer
from mirage.execution.effect_registry import EffectRegistry
from mirage.execution.lease_authority import LeaseAuthority
from mirage.execution.tool_gateway import BlindRetryError, ToolGateway
from mirage.reconciliation.conflict_classifier import classify_duplicate_fingerprint_groups
from mirage.reconciliation.effect_matcher import find_duplicate_fingerprint_groups
from mirage.simulation.failure_injector import FailureInjector
from mirage.storage.repositories import SqlEffectRepository, SqlTaskRepository
from mirage.tools.mock_email import MockEmailTool

pytestmark = pytest.mark.adversarial

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_a_committed_effect_has_no_outgoing_transitions() -> None:
    """Invariant 11: once COMMITTED, structurally terminal."""
    assert EFFECT_TRANSITIONS[EffectState.COMMITTED] == frozenset()


@pytest.mark.parametrize("forged_target", list(EffectState))
def test_committed_effect_cannot_be_forced_into_any_other_state(forged_target: EffectState) -> None:
    effect = CanonicalEffect.create(
        task_id="task_1",
        logical_action_id="send_report",
        effect_type=EffectType.SEND_EMAIL,
        canonical_target={"recipients": ["ahmed@example.test"]},
        canonical_payload={"subject": "x"},
        semantic_fingerprint="SEND_EMAIL:deadbeef",
        execution_epoch=1,
        now=NOW,
    ).transition_to(EffectState.NORMALIZED, NOW)
    committed = (
        effect.transition_to(EffectState.AUTHORIZED, NOW)
        .transition_to(EffectState.COMMITTING, NOW)
        .transition_to(EffectState.COMMITTED, NOW)
    )

    with pytest.raises(InvalidStateTransitionError):
        committed.transition_to(forged_target, NOW)


def test_blind_retry_after_commit_unknown_is_refused_by_the_gateway(db_session) -> None:
    """Invariant 6: no blind retry after an uncertain outcome. This is
    enforced by `ToolGateway.execute` itself refusing to run at all when
    the effect is already COMMIT_UNKNOWN, not by callers remembering not
    to retry."""
    task = Task.create("send report", "send report", NOW)
    SqlTaskRepository(db_session).save(task)
    normalizer = EffectNormalizer(ContactDirectory.from_json_file())
    normalized = normalizer.normalize_email(["ahmed@example.test"], "report", "deliver")
    registry = EffectRegistry(SqlEffectRepository(db_session))
    effect, _ = registry.register_or_get(task.id, "send_report", normalized, execution_epoch=1, now=NOW)

    authority = LeaseAuthority()
    lease = authority.issue(BranchType.CLOUD, task.id, "branch_1", 1, "sha256:cp1", NOW)
    tool = MockEmailTool(FailureInjector(seed=1))
    gateway = ToolGateway({"mock_email.send": tool})

    first = gateway.execute(
        effect=effect,
        lease=lease,
        action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
        tool_name="mock_email.send",
        branch_id="branch_1",
        tool_target=normalized.canonical_target,
        tool_payload=normalized.canonical_payload,
        attempt_number=1,
        now=NOW,
        failure_mode=FailureMode.COMMIT_THEN_TIMEOUT,
    )
    assert first.effect.state == EffectState.COMMIT_UNKNOWN

    with pytest.raises(BlindRetryError):
        gateway.execute(
            effect=first.effect,
            lease=lease,
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            tool_name="mock_email.send",
            branch_id="branch_1",
            tool_target=normalized.canonical_target,
            tool_payload=normalized.canonical_payload,
            attempt_number=2,
            now=NOW,
        )


def test_a_duplicate_effect_injected_around_the_registry_is_still_caught_at_reconciliation() -> None:
    """`EffectRegistry.register_or_get` is the primary duplicate-prevention
    mechanism, but invariant 10 ("equivalent semantic effects must resolve
    to one canonical effect identity") should hold even if something
    bypasses it - e.g. a second process inserting a `CanonicalEffect` row
    directly with the same fingerprint. Reconciliation's own duplicate
    detection is the second, independent line of defense."""
    normalizer = EffectNormalizer(ContactDirectory.from_json_file())
    normalized = normalizer.normalize_email(["ahmed@example.test"], "report", "deliver")
    fingerprint = compute_semantic_fingerprint("task_1", "send_report", normalized)

    genuine = CanonicalEffect.create(
        task_id="task_1",
        logical_action_id="send_report",
        effect_type=normalized.effect_type,
        canonical_target=normalized.canonical_target,
        canonical_payload=normalized.canonical_payload,
        semantic_fingerprint=fingerprint,
        execution_epoch=1,
        now=NOW,
    )
    # A second effect with the identical fingerprint, constructed directly
    # rather than through EffectRegistry.register_or_get - simulating a
    # bypass, not calling the real dedup path a second time.
    injected_duplicate = genuine.model_copy(update={"id": "forged-duplicate-id"})

    duplicate_groups = find_duplicate_fingerprint_groups([genuine, injected_duplicate])
    assert len(duplicate_groups) == 1

    conflicts = classify_duplicate_fingerprint_groups(duplicate_groups)
    assert len(conflicts) == 1
    assert conflicts[0].auto_resolvable is True
    assert set(conflicts[0].related_effect_ids) == {genuine.id, injected_duplicate.id}
