"""Semantic checkpoint construction (spec sections 9.5, 27).

This is invention component #1 (see `docs/invention/INVENTION_NUCLEUS.md`).
`build_checkpoint` is the only place a `Checkpoint` should be constructed —
it guarantees `state_hash` is always derived from the checkpoint's own
declared fields via `state_hasher.compute_state_hash`, never set
independently (which would let a checkpoint's hash silently drift from
what it actually contains).

Per spec section 27, checkpoints are created at: after interpretation,
after plan validation, after retrieval, before an external effect, after a
verified external effect, before handoff, after local continuation, before
reconciliation, and after reconciliation. Deciding *when* to call this
builder belongs to whichever service orchestrates a task's execution
(Phase 09's handoff controller is the first caller) — this module only
guarantees that *however* a checkpoint is built, it's built correctly and
never contains a raw token stream or hidden chain-of-thought (there is no
field for either on the `Checkpoint` domain type to begin with).
"""

from __future__ import annotations

from datetime import datetime

from mirage.continuity.state_hasher import compute_state_hash
from mirage.domain.checkpoint import Checkpoint


def build_checkpoint(
    task_id: str,
    branch_id: str,
    sequence: int,
    plan_version: int,
    now: datetime,
    completed_step_ids: tuple[str, ...] = (),
    active_step_id: str | None = None,
    verified_facts: tuple[str, ...] = (),
    assumptions: tuple[str, ...] = (),
    pending_actions: tuple[str, ...] = (),
    uncertain_effect_ids: tuple[str, ...] = (),
) -> Checkpoint:
    state_hash = compute_state_hash(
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
    )
    return Checkpoint.create(
        task_id=task_id,
        branch_id=branch_id,
        sequence=sequence,
        plan_version=plan_version,
        state_hash=state_hash,
        now=now,
        completed_step_ids=completed_step_ids,
        active_step_id=active_step_id,
        verified_facts=verified_facts,
        assumptions=assumptions,
        pending_actions=pending_actions,
        uncertain_effect_ids=uncertain_effect_ids,
    )
