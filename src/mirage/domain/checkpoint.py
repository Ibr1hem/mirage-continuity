"""Checkpoint entity (spec sections 9.5, 27).

A checkpoint is an immutable, point-in-time typed snapshot — it has no
state machine of its own. `state_hash` is computed by
`mirage.continuity.state_hasher` (Phase 08) from the fields below; the
domain layer only carries the hash as an opaque value.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from mirage.domain.value_objects import new_id


class Checkpoint(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    task_id: str
    branch_id: str
    sequence: int
    plan_version: int
    completed_step_ids: tuple[str, ...] = ()
    active_step_id: str | None = None
    verified_facts: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()
    pending_actions: tuple[str, ...] = ()
    uncertain_effect_ids: tuple[str, ...] = ()
    state_hash: str
    created_at: datetime

    @classmethod
    def create(
        cls,
        task_id: str,
        branch_id: str,
        sequence: int,
        plan_version: int,
        state_hash: str,
        now: datetime,
        completed_step_ids: tuple[str, ...] = (),
        active_step_id: str | None = None,
        verified_facts: tuple[str, ...] = (),
        assumptions: tuple[str, ...] = (),
        pending_actions: tuple[str, ...] = (),
        uncertain_effect_ids: tuple[str, ...] = (),
    ) -> Checkpoint:
        return cls(
            id=new_id(),
            task_id=task_id,
            branch_id=branch_id,
            sequence=sequence,
            plan_version=plan_version,
            completed_step_ids=completed_step_ids,
            active_step_id=active_step_id,
            verified_facts=verified_facts,
            assumptions=assumptions,
            pending_actions=pending_actions,
            uncertain_effect_ids=uncertain_effect_ids,
            state_hash=state_hash,
            created_at=now,
        )
