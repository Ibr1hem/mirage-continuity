"""Canonicalization (spec section 31 steps 9-11; section 32's automatic
resolution rules). Only reachable once conflict classification found
nothing requiring manual review — this module doesn't re-check that; the
caller (`mirage.application.reconciliation_service`) is responsible for
only calling it in that case.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from mirage.domain.branch import ExecutionBranch
from mirage.domain.effect import CanonicalEffect
from mirage.domain.enums import BranchType, EffectState
from mirage.reconciliation.effect_matcher import EffectFingerprintGroup


def merge_verified_facts(cloud_facts: Sequence[str], local_facts: Sequence[str]) -> tuple[str, ...]:
    """Automatic rule: "Identical verified facts -> merge." A
    deterministically sorted union — order must never depend on branch
    processing order."""
    return tuple(sorted(set(cloud_facts) | set(local_facts)))


def select_canonical_effects(
    all_effects: Sequence[CanonicalEffect],
    duplicate_groups: Sequence[EffectFingerprintGroup],
) -> tuple[CanonicalEffect, ...]:
    """For every duplicate-fingerprint group, keep exactly one committed
    effect (the rest are equivalent proposals of the one real action); for
    every other effect, keep it as-is. This is what makes "canonical
    timeline contains one committed effect" true by construction rather
    than by later filtering."""
    superseded_ids: set[str] = set()
    for group in duplicate_groups:
        committed = [e for e in group.effects if e.state == EffectState.COMMITTED]
        keep = committed[0] if committed else group.effects[0]
        for effect in group.effects:
            if effect.id != keep.id:
                superseded_ids.add(effect.id)

    return tuple(effect for effect in all_effects if effect.id not in superseded_ids)


def build_canonical_branch(
    task_id: str,
    local_branch_id: str,
    canonical_execution_epoch: int,
    now: datetime,
) -> ExecutionBranch:
    """`canonical_execution_epoch` should be one beyond the local branch's
    epoch — the canonical branch is the causal step *after* local
    execution concluded, not a continuation of either source branch."""
    return ExecutionBranch.create(
        task_id=task_id,
        branch_type=BranchType.CANONICAL,
        model_id="mirage:reconciliation",
        now=now,
        parent_branch_id=local_branch_id,
        execution_epoch=canonical_execution_epoch,
    )
