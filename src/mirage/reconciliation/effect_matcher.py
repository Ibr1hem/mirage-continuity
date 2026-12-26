"""Semantic effect matching (spec section 31, step 3: "Group effects by
semantic fingerprint"). `mirage.execution.effect_registry.EffectRegistry`
(Phase 05) should make it structurally impossible for two distinct
`CanonicalEffect` rows in the same task to share a fingerprint — this
module's `find_duplicate_fingerprint_groups` exists to *verify* that
invariant held, not to perform deduplication itself. Finding a group with
more than one effect indicates something bypassed the registry (a race,
direct DB write, etc.) and must be surfaced as a conflict
(`mirage.reconciliation.conflict_classifier`), never silently merged
(invariant 13).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from mirage.domain.effect import CanonicalEffect


@dataclass(frozen=True)
class EffectFingerprintGroup:
    fingerprint: str
    effects: tuple[CanonicalEffect, ...]


def group_effects_by_fingerprint(effects: list[CanonicalEffect]) -> list[EffectFingerprintGroup]:
    groups: dict[str, list[CanonicalEffect]] = defaultdict(list)
    for effect in effects:
        groups[effect.semantic_fingerprint].append(effect)
    return [
        EffectFingerprintGroup(fingerprint=fingerprint, effects=tuple(group))
        for fingerprint, group in groups.items()
    ]


def find_duplicate_fingerprint_groups(effects: list[CanonicalEffect]) -> list[EffectFingerprintGroup]:
    return [group for group in group_effects_by_fingerprint(effects) if len(group.effects) > 1]


def group_effects_by_logical_action(effects: list[CanonicalEffect]) -> dict[str, list[CanonicalEffect]]:
    groups: dict[str, list[CanonicalEffect]] = defaultdict(list)
    for effect in effects:
        groups[effect.logical_action_id].append(effect)
    return dict(groups)
