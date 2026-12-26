from datetime import UTC, datetime, timedelta

from mirage.domain.effect import CanonicalEffect, EffectAttempt
from mirage.domain.enums import ActionClass, EffectState, EffectType
from mirage.domain.lease import ExecutionLease
from mirage.reconciliation.conflict_classifier import (
    classify_authority_violations,
    classify_divergent_committed_effects,
    classify_duplicate_fingerprint_groups,
    classify_stale_leased_attempts,
)
from mirage.reconciliation.effect_matcher import (
    EffectFingerprintGroup,
    group_effects_by_fingerprint,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _effect(
    fingerprint: str,
    state: EffectState = EffectState.COMMITTED,
    target: dict | None = None,
    payload: dict | None = None,
    logical_action_id: str = "send_x",
    effect_type: EffectType = EffectType.SEND_EMAIL,
) -> CanonicalEffect:
    effect = CanonicalEffect.create(
        task_id="task_1",
        logical_action_id=logical_action_id,
        effect_type=effect_type,
        canonical_target=target or {"recipients": ["ahmed@example.test"]},
        canonical_payload=payload or {"subject": "x"},
        semantic_fingerprint=fingerprint,
        execution_epoch=1,
        now=NOW,
    )
    for target_state in (
        [EffectState.NORMALIZED, EffectState.AUTHORIZED, EffectState.COMMITTING, state]
        if state != EffectState.PROPOSED
        else []
    ):
        effect = effect.transition_to(target_state, NOW)
    return effect


def test_duplicate_group_with_one_committed_is_auto_resolvable() -> None:
    a = _effect("SEND_EMAIL:x", state=EffectState.COMMITTED)
    b = _effect("SEND_EMAIL:x", state=EffectState.FAILED)
    group = group_effects_by_fingerprint([a, b])[0]
    conflicts = classify_duplicate_fingerprint_groups([group])
    assert len(conflicts) == 1
    assert conflicts[0].auto_resolvable is True


def test_duplicate_group_with_two_committed_requires_manual_review() -> None:
    a = _effect("SEND_EMAIL:x", state=EffectState.COMMITTED)
    b = _effect("SEND_EMAIL:x", state=EffectState.COMMITTED)
    group = EffectFingerprintGroup(fingerprint="SEND_EMAIL:x", effects=(a, b))
    conflicts = classify_duplicate_fingerprint_groups([group])
    assert len(conflicts) == 1
    assert conflicts[0].auto_resolvable is False


def test_divergent_committed_effects_with_different_recipients_flagged() -> None:
    a = _effect(
        "SEND_EMAIL:a", state=EffectState.COMMITTED, target={"recipients": ["ahmed@example.test"]}
    )
    b = _effect(
        "SEND_EMAIL:b", state=EffectState.COMMITTED, target={"recipients": ["sara@example.test"]}
    )
    conflicts = classify_divergent_committed_effects([a, b])
    assert len(conflicts) == 1
    assert conflicts[0].auto_resolvable is False


def test_divergent_committed_calendar_effects_with_different_times_flagged() -> None:
    a = _effect(
        "CAL:a",
        state=EffectState.COMMITTED,
        target={"attendees": ["ahmed@example.test"], "start_time": "2026-01-01T10:00:00+00:00"},
        payload={"title": "kickoff"},
        effect_type=EffectType.CREATE_CALENDAR_EVENT,
        logical_action_id="schedule_kickoff",
    )
    b = _effect(
        "CAL:b",
        state=EffectState.COMMITTED,
        target={"attendees": ["ahmed@example.test"], "start_time": "2026-01-01T11:00:00+00:00"},
        payload={"title": "kickoff"},
        effect_type=EffectType.CREATE_CALENDAR_EVENT,
        logical_action_id="schedule_kickoff",
    )
    conflicts = classify_divergent_committed_effects([a, b])
    assert len(conflicts) == 1


def test_divergent_committed_file_effects_with_different_hashes_flagged_as_version_conflict() -> None:
    a = _effect(
        "FILE:a",
        state=EffectState.COMMITTED,
        target={"path": "summary.txt"},
        payload={"content_hash": "sha256:v1"},
        effect_type=EffectType.CREATE_FILE,
        logical_action_id="save_summary",
    )
    b = _effect(
        "FILE:b",
        state=EffectState.COMMITTED,
        target={"path": "summary.txt"},
        payload={"content_hash": "sha256:v2"},
        effect_type=EffectType.CREATE_FILE,
        logical_action_id="save_summary",
    )
    from mirage.domain.enums import ConflictType

    conflicts = classify_divergent_committed_effects([a, b])
    assert len(conflicts) == 1
    assert conflicts[0].conflict_type == ConflictType.RESOURCE_VERSION_CONFLICT


def test_same_logical_action_single_committed_is_not_a_conflict() -> None:
    a = _effect("SEND_EMAIL:a", state=EffectState.COMMITTED)
    b = _effect("SEND_EMAIL:a", state=EffectState.FAILED)
    assert classify_divergent_committed_effects([a, b]) == []


def _lease(allowed: tuple[ActionClass, ...], prohibited: tuple[ActionClass, ...] = ()) -> ExecutionLease:
    return ExecutionLease.create(
        task_id="task_1",
        branch_id="branch_1",
        execution_epoch=1,
        checkpoint_hash="sha256:cp1",
        allowed_action_classes=allowed,
        max_tool_calls=5,
        max_external_effects=1,
        expires_at=NOW + timedelta(minutes=30),
        integrity_hash="sha256:integrity",
        now=NOW,
        prohibited_action_classes=prohibited,
    )


def _attempt(effect_id: str, lease_id: str) -> EffectAttempt:
    return EffectAttempt.create(
        effect_id=effect_id,
        branch_id="branch_1",
        lease_id=lease_id,
        attempt_number=1,
        request_payload={},
        request_hash="sha256:req",
        now=NOW,
    )


def test_authority_violation_detected_when_action_not_permitted_by_lease() -> None:
    lease = _lease(allowed=(ActionClass.READ,), prohibited=(ActionClass.SEND_EXTERNAL_MESSAGE,))
    attempt = _attempt(effect_id="effect_1", lease_id=lease.id)
    conflicts = classify_authority_violations(
        [attempt], {lease.id: lease}, {"effect_1": ActionClass.SEND_EXTERNAL_MESSAGE}
    )
    assert len(conflicts) == 1
    assert conflicts[0].auto_resolvable is False


def test_no_authority_violation_when_action_is_permitted() -> None:
    lease = _lease(allowed=(ActionClass.SEND_EXTERNAL_MESSAGE,))
    attempt = _attempt(effect_id="effect_1", lease_id=lease.id)
    conflicts = classify_authority_violations(
        [attempt], {lease.id: lease}, {"effect_1": ActionClass.SEND_EXTERNAL_MESSAGE}
    )
    assert conflicts == []


def test_stale_leased_attempt_flagged_when_lease_checkpoint_superseded() -> None:
    lease = _lease(allowed=(ActionClass.SEND_EXTERNAL_MESSAGE,))
    effect = _effect("SEND_EMAIL:x", state=EffectState.FAILED)
    attempt = _attempt(effect_id=effect.id, lease_id=lease.id)
    conflicts = classify_stale_leased_attempts(
        [attempt],
        {lease.id: lease},
        {effect.id: effect},
        canonical_checkpoint_hash="sha256:cp_newer",
        canonical_execution_epoch=1,
    )
    assert len(conflicts) == 1
    assert conflicts[0].auto_resolvable is True


def test_committed_effect_never_flagged_as_stale_even_if_lease_checkpoint_differs() -> None:
    lease = _lease(allowed=(ActionClass.SEND_EXTERNAL_MESSAGE,))
    effect = _effect("SEND_EMAIL:x", state=EffectState.COMMITTED)
    attempt = _attempt(effect_id=effect.id, lease_id=lease.id)
    conflicts = classify_stale_leased_attempts(
        [attempt],
        {lease.id: lease},
        {effect.id: effect},
        canonical_checkpoint_hash="sha256:cp_newer",
        canonical_execution_epoch=1,
    )
    assert conflicts == []
