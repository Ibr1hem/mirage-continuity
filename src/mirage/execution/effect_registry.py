"""Effect registry: the duplicate-prevention lookup (spec section 23,
invariant 10 — "Equivalent semantic effects must resolve to one canonical
effect identity").

`register_or_get` is the mechanism: given a proposed effect, compute its
fingerprint and check whether an equivalent `CanonicalEffect` already
exists for this task. If so, return the existing record instead of
creating a new one — this *is* duplicate prevention, not a description of
it. Phase 07's tool gateway calls this before ever attempting a tool call.
"""

from __future__ import annotations

from datetime import datetime

from mirage.domain.effect import CanonicalEffect
from mirage.execution.effect_identity import compute_semantic_fingerprint
from mirage.execution.effect_normalizer import NormalizedEffect
from mirage.ports.repositories import EffectRepository


class EffectRegistry:
    def __init__(self, repository: EffectRepository) -> None:
        self._repository = repository

    def find_existing(self, task_id: str, fingerprint: str) -> CanonicalEffect | None:
        return self._repository.find_by_fingerprint(task_id, fingerprint)

    def register_or_get(
        self,
        task_id: str,
        logical_action_id: str,
        normalized: NormalizedEffect,
        execution_epoch: int,
        now: datetime,
        checkpoint_hash: str | None = None,
    ) -> tuple[CanonicalEffect, bool]:
        """Returns `(effect, created)`. `created` is `False` when an
        equivalent effect already existed and was returned unchanged."""
        fingerprint = compute_semantic_fingerprint(task_id, logical_action_id, normalized)
        existing = self._repository.find_by_fingerprint(task_id, fingerprint)
        if existing is not None:
            return existing, False

        effect = CanonicalEffect.create(
            task_id=task_id,
            logical_action_id=logical_action_id,
            effect_type=normalized.effect_type,
            canonical_target=normalized.canonical_target,
            canonical_payload=normalized.canonical_payload,
            semantic_fingerprint=fingerprint,
            execution_epoch=execution_epoch,
            now=now,
            checkpoint_hash=checkpoint_hash,
        )
        self._repository.save_effect(effect)
        return effect, True
