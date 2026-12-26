from datetime import UTC, datetime

import pytest

from mirage.domain.effect import CanonicalEffect, EffectAttempt, EffectReceipt
from mirage.domain.enums import EffectAttemptStatus, EffectState, EffectType
from mirage.domain.errors import InvalidStateTransitionError

NOW = datetime(2026, 1, 1, tzinfo=UTC)
LATER = datetime(2026, 1, 1, 0, 1, tzinfo=UTC)


def make_effect() -> CanonicalEffect:
    return CanonicalEffect.create(
        task_id="task_1",
        logical_action_id="send_summary_to_ahmed",
        effect_type=EffectType.SEND_EMAIL,
        canonical_target={"recipients": ["ahmed@example.test"]},
        canonical_payload={"subject": "final report", "purpose": "deliver_summary"},
        semantic_fingerprint="SEND_EMAIL:9f1ab",
        execution_epoch=1,
        now=NOW,
    )


def test_happy_path_to_committed() -> None:
    effect = make_effect()
    for target in [
        EffectState.NORMALIZED,
        EffectState.AUTHORIZED,
        EffectState.COMMITTING,
        EffectState.COMMITTED,
    ]:
        effect = effect.transition_to(target, LATER)
    assert effect.state == EffectState.COMMITTED
    assert effect.is_terminal


def test_committed_effect_cannot_transition_back() -> None:
    effect = make_effect()
    for target in [
        EffectState.NORMALIZED,
        EffectState.AUTHORIZED,
        EffectState.COMMITTING,
        EffectState.COMMITTED,
    ]:
        effect = effect.transition_to(target, LATER)
    for target in [EffectState.PROPOSED, EffectState.FAILED, EffectState.COMMIT_UNKNOWN]:
        with pytest.raises(InvalidStateTransitionError):
            effect.transition_to(target, LATER)


def test_commit_unknown_cannot_blindly_retry_to_committing() -> None:
    effect = make_effect()
    for target in [EffectState.NORMALIZED, EffectState.AUTHORIZED, EffectState.COMMITTING]:
        effect = effect.transition_to(target, LATER)
    effect = effect.transition_to(EffectState.COMMIT_UNKNOWN, LATER)
    with pytest.raises(InvalidStateTransitionError):
        effect.transition_to(EffectState.COMMITTING, LATER)


def test_commit_unknown_can_resolve_to_committed_failed_or_compensation() -> None:
    for resolution in [
        EffectState.COMMITTED,
        EffectState.FAILED,
        EffectState.COMPENSATION_REQUIRED,
    ]:
        effect = make_effect()
        for target in [
            EffectState.NORMALIZED,
            EffectState.AUTHORIZED,
            EffectState.COMMITTING,
            EffectState.COMMIT_UNKNOWN,
        ]:
            effect = effect.transition_to(target, LATER)
        effect = effect.transition_to(resolution, LATER)
        assert effect.state == resolution


def test_compensation_required_leads_to_compensated() -> None:
    effect = make_effect()
    for target in [
        EffectState.NORMALIZED,
        EffectState.AUTHORIZED,
        EffectState.COMMITTING,
        EffectState.COMMIT_UNKNOWN,
        EffectState.COMPENSATION_REQUIRED,
        EffectState.COMPENSATED,
    ]:
        effect = effect.transition_to(target, LATER)
    assert effect.state == EffectState.COMPENSATED
    assert effect.is_terminal


def test_proposal_can_be_rejected_before_committing() -> None:
    effect = make_effect().transition_to(EffectState.REJECTED, LATER)
    assert effect.state == EffectState.REJECTED
    assert effect.is_terminal


def test_effect_attempt_lifecycle() -> None:
    effect = make_effect()
    attempt = EffectAttempt.create(
        effect_id=effect.id,
        branch_id="branch_1",
        lease_id="lease_1",
        attempt_number=1,
        request_payload={"to": ["ahmed@example.test"]},
        request_hash="sha256:req",
        now=NOW,
    )
    assert attempt.status == EffectAttemptStatus.STARTED
    completed = attempt.complete(
        EffectAttemptStatus.COMMIT_UNKNOWN, LATER, provider_request_id="prov_req_1"
    )
    assert completed.status == EffectAttemptStatus.COMMIT_UNKNOWN
    assert completed.provider_request_id == "prov_req_1"
    assert completed.completed_at == LATER


def test_effect_round_trip_serialization() -> None:
    effect = make_effect()
    dumped = effect.model_dump_json()
    assert CanonicalEffect.model_validate_json(dumped) == effect


def test_effect_receipt_creation_and_verification() -> None:
    effect = make_effect()
    receipt = EffectReceipt.create(
        effect_id=effect.id,
        attempt_id="attempt_1",
        receipt_payload={"provider_message_id": "prov_1"},
        now=NOW,
        provider_reference="prov_1",
    )
    assert receipt.verified is False
    assert receipt.verified_at is None
    verified = receipt.mark_verified(LATER)
    assert verified.verified is True
    assert verified.verified_at == LATER


def test_effect_receipt_round_trip_serialization() -> None:
    receipt = EffectReceipt.create(
        effect_id="effect_1",
        attempt_id="attempt_1",
        receipt_payload={"k": "v"},
        now=NOW,
    )
    dumped = receipt.model_dump_json()
    assert EffectReceipt.model_validate_json(dumped) == receipt
