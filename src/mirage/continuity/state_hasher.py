"""Checkpoint state hashing (spec section 27).

Reuses `mirage.security.integrity.content_hash` — the same canonical-JSON-
then-SHA-256 primitive the event ledger and effect identity both build on.
List-valued fields are sorted before hashing: a checkpoint's completed
steps, verified facts, etc. are conceptually sets ("which of these are
true/done"), not ordered sequences — the plan itself (`Plan.steps`) is
where step order lives.
"""

from __future__ import annotations

from collections.abc import Sequence

from mirage.security.integrity import content_hash


def compute_state_hash(
    task_id: str,
    branch_id: str,
    sequence: int,
    plan_version: int,
    completed_step_ids: Sequence[str] = (),
    active_step_id: str | None = None,
    verified_facts: Sequence[str] = (),
    assumptions: Sequence[str] = (),
    pending_actions: Sequence[str] = (),
    uncertain_effect_ids: Sequence[str] = (),
) -> str:
    payload = {
        "task_id": task_id,
        "branch_id": branch_id,
        "sequence": sequence,
        "plan_version": plan_version,
        "completed_step_ids": sorted(completed_step_ids),
        "active_step_id": active_step_id,
        "verified_facts": sorted(verified_facts),
        "assumptions": sorted(assumptions),
        "pending_actions": sorted(pending_actions),
        "uncertain_effect_ids": sorted(uncertain_effect_ids),
    }
    return content_hash(payload)
