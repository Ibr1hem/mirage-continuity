"""Branch comparison (spec section 31, steps 1-2).

There is one hash-chained event ledger *per task*, not one per branch —
`branch_id` on a `LedgerEvent` tags which branch an event occurred on, but
sequencing and chaining span the whole task (spec section 18). "Validate
event chains" therefore means validating the task's single chain (already
implemented by `mirage.storage.event_ledger.EventLedger.replay_timeline`);
this module's job is to filter that unified timeline and effect set by
branch of origin for the effect matcher and conflict classifier to consume.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from mirage.domain.effect import CanonicalEffect, EffectAttempt
from mirage.domain.events import LedgerEvent
from mirage.storage.event_ledger import EventLedger


@dataclass(frozen=True)
class BranchEffects:
    cloud_effects: tuple[CanonicalEffect, ...]
    local_effects: tuple[CanonicalEffect, ...]
    shared_effects: tuple[CanonicalEffect, ...]


def validate_task_event_chain(session: Session, ledger: EventLedger, task_id: str) -> list[LedgerEvent]:
    """Step 1: validate event chains. Raises `LedgerTamperError`
    (propagated from `EventLedger.replay_timeline`) if the chain is broken."""
    return ledger.replay_timeline(session, task_id)


def group_effects_by_branch_origin(
    effects: list[CanonicalEffect],
    attempts_by_effect: dict[str, tuple[EffectAttempt, ...]],
    cloud_branch_id: str,
    local_branch_id: str,
) -> BranchEffects:
    """An effect "belongs" to whichever branch(es) attempted it. Most
    effects belong to exactly one branch; an effect attempted by both
    (e.g. cloud proposed it, then local also referenced the same logical
    action after handoff — `EffectRegistry` resolves that to the *same*
    `CanonicalEffect`, so it naturally shows up here as shared) is
    reported separately rather than arbitrarily assigned to one side.
    """
    cloud_effects: list[CanonicalEffect] = []
    local_effects: list[CanonicalEffect] = []
    shared_effects: list[CanonicalEffect] = []

    for effect in effects:
        branch_ids = {a.branch_id for a in attempts_by_effect.get(effect.id, ())}
        touched_cloud = cloud_branch_id in branch_ids
        touched_local = local_branch_id in branch_ids
        if touched_cloud and touched_local:
            shared_effects.append(effect)
        elif touched_cloud:
            cloud_effects.append(effect)
        elif touched_local:
            local_effects.append(effect)

    return BranchEffects(
        cloud_effects=tuple(cloud_effects),
        local_effects=tuple(local_effects),
        shared_effects=tuple(shared_effects),
    )
