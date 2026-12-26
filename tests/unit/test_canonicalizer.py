from datetime import UTC, datetime

from mirage.domain.effect import CanonicalEffect
from mirage.domain.enums import BranchType, EffectState, EffectType
from mirage.reconciliation.canonicalizer import (
    build_canonical_branch,
    merge_verified_facts,
    select_canonical_effects,
)
from mirage.reconciliation.effect_matcher import EffectFingerprintGroup

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _effect(fingerprint: str, state: EffectState) -> CanonicalEffect:
    effect = CanonicalEffect.create(
        task_id="task_1",
        logical_action_id="send_x",
        effect_type=EffectType.SEND_EMAIL,
        canonical_target={"recipients": ["ahmed@example.test"]},
        canonical_payload={"subject": "x"},
        semantic_fingerprint=fingerprint,
        execution_epoch=1,
        now=NOW,
    )
    if state == EffectState.COMMITTED or state == EffectState.FAILED:
        for target in (EffectState.NORMALIZED, EffectState.AUTHORIZED, EffectState.COMMITTING, state):
            effect = effect.transition_to(target, NOW)
    return effect


def test_merge_verified_facts_is_a_deterministic_sorted_union() -> None:
    merged = merge_verified_facts(["b fact", "a fact"], ["a fact", "c fact"])
    assert merged == ("a fact", "b fact", "c fact")


def test_merge_verified_facts_deduplicates_identical_facts() -> None:
    merged = merge_verified_facts(["same fact"], ["same fact"])
    assert merged == ("same fact",)


def test_select_canonical_effects_keeps_one_committed_from_duplicate_group() -> None:
    committed = _effect("SEND_EMAIL:x", EffectState.COMMITTED)
    failed = _effect("SEND_EMAIL:x", EffectState.FAILED)
    other = _effect("SEND_EMAIL:y", EffectState.COMMITTED)
    group = EffectFingerprintGroup(fingerprint="SEND_EMAIL:x", effects=(committed, failed))

    canonical = select_canonical_effects([committed, failed, other], [group])
    assert committed in canonical
    assert failed not in canonical
    assert other in canonical
    assert len(canonical) == 2


def test_select_canonical_effects_with_no_duplicates_returns_all() -> None:
    a = _effect("SEND_EMAIL:a", EffectState.COMMITTED)
    b = _effect("SEND_EMAIL:b", EffectState.COMMITTED)
    assert select_canonical_effects([a, b], []) == (a, b)


def test_build_canonical_branch_has_correct_type_and_parent() -> None:
    branch = build_canonical_branch(
        task_id="task_1", local_branch_id="branch_local", canonical_execution_epoch=3, now=NOW
    )
    assert branch.branch_type == BranchType.CANONICAL
    assert branch.parent_branch_id == "branch_local"
    assert branch.execution_epoch == 3
