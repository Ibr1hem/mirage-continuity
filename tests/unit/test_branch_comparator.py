from datetime import UTC, datetime

from mirage.domain.effect import CanonicalEffect, EffectAttempt
from mirage.domain.enums import EffectType
from mirage.reconciliation.branch_comparator import group_effects_by_branch_origin

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _effect(fingerprint: str) -> CanonicalEffect:
    return CanonicalEffect.create(
        task_id="task_1",
        logical_action_id="send_x",
        effect_type=EffectType.SEND_EMAIL,
        canonical_target={"recipients": ["ahmed@example.test"]},
        canonical_payload={"subject": "x"},
        semantic_fingerprint=fingerprint,
        execution_epoch=1,
        now=NOW,
    )


def _attempt(effect_id: str, branch_id: str, attempt_number: int) -> EffectAttempt:
    return EffectAttempt.create(
        effect_id=effect_id,
        branch_id=branch_id,
        lease_id="lease_1",
        attempt_number=attempt_number,
        request_payload={},
        request_hash="sha256:req",
        now=NOW,
    )


def test_effect_attempted_only_by_cloud() -> None:
    effect = _effect("SEND_EMAIL:a")
    attempts = {effect.id: (_attempt(effect.id, "branch_cloud", 1),)}
    result = group_effects_by_branch_origin([effect], attempts, "branch_cloud", "branch_local")
    assert result.cloud_effects == (effect,)
    assert result.local_effects == ()
    assert result.shared_effects == ()


def test_effect_attempted_only_by_local() -> None:
    effect = _effect("SEND_EMAIL:a")
    attempts = {effect.id: (_attempt(effect.id, "branch_local", 1),)}
    result = group_effects_by_branch_origin([effect], attempts, "branch_cloud", "branch_local")
    assert result.local_effects == (effect,)


def test_effect_attempted_by_both_branches_is_shared() -> None:
    effect = _effect("SEND_EMAIL:a")
    attempts = {
        effect.id: (
            _attempt(effect.id, "branch_cloud", 1),
            _attempt(effect.id, "branch_local", 2),
        )
    }
    result = group_effects_by_branch_origin([effect], attempts, "branch_cloud", "branch_local")
    assert result.shared_effects == (effect,)
    assert result.cloud_effects == ()
    assert result.local_effects == ()


def test_effect_with_no_attempts_is_unassigned() -> None:
    effect = _effect("SEND_EMAIL:a")
    result = group_effects_by_branch_origin([effect], {}, "branch_cloud", "branch_local")
    assert result.cloud_effects == ()
    assert result.local_effects == ()
    assert result.shared_effects == ()
