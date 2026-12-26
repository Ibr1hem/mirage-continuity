from datetime import UTC, datetime

from mirage.domain.effect import CanonicalEffect
from mirage.domain.enums import EffectType
from mirage.reconciliation.effect_matcher import (
    find_duplicate_fingerprint_groups,
    group_effects_by_fingerprint,
    group_effects_by_logical_action,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _effect(fingerprint: str, logical_action_id: str = "send_x") -> CanonicalEffect:
    return CanonicalEffect.create(
        task_id="task_1",
        logical_action_id=logical_action_id,
        effect_type=EffectType.SEND_EMAIL,
        canonical_target={"recipients": ["ahmed@example.test"]},
        canonical_payload={"subject": "x"},
        semantic_fingerprint=fingerprint,
        execution_epoch=1,
        now=NOW,
    )


def test_group_by_fingerprint_groups_matching_effects() -> None:
    a = _effect("SEND_EMAIL:same")
    b = _effect("SEND_EMAIL:same")
    c = _effect("SEND_EMAIL:different")
    groups = group_effects_by_fingerprint([a, b, c])
    fingerprints = {g.fingerprint: len(g.effects) for g in groups}
    assert fingerprints == {"SEND_EMAIL:same": 2, "SEND_EMAIL:different": 1}


def test_find_duplicate_groups_only_returns_groups_with_more_than_one() -> None:
    a = _effect("SEND_EMAIL:same")
    b = _effect("SEND_EMAIL:same")
    c = _effect("SEND_EMAIL:unique")
    duplicates = find_duplicate_fingerprint_groups([a, b, c])
    assert len(duplicates) == 1
    assert duplicates[0].fingerprint == "SEND_EMAIL:same"
    assert len(duplicates[0].effects) == 2


def test_no_duplicates_when_all_fingerprints_distinct() -> None:
    a = _effect("SEND_EMAIL:a")
    b = _effect("SEND_EMAIL:b")
    assert find_duplicate_fingerprint_groups([a, b]) == []


def test_group_by_logical_action() -> None:
    a = _effect("SEND_EMAIL:a", logical_action_id="send_to_ahmed")
    b = _effect("SEND_EMAIL:b", logical_action_id="send_to_ahmed")
    c = _effect("SEND_EMAIL:c", logical_action_id="send_to_sara")
    groups = group_effects_by_logical_action([a, b, c])
    assert len(groups["send_to_ahmed"]) == 2
    assert len(groups["send_to_sara"]) == 1
