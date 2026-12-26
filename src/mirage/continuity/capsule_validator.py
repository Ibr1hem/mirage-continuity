"""Capsule validation (spec section 28's validation requirements).

Self-contained checks (capsule-hash integrity, no committed effect listed
as pending, no action class both allowed and prohibited, every referenced
step exists in the plan snapshot) need nothing beyond the capsule itself.
Checks that inherently require live system state — branch existence,
current execution epoch, the latest known checkpoint/parent-capsule hash —
take that state as optional keyword arguments supplied by the caller
(Phase 09's handoff controller is the first real caller); a validator that
reached into a repository itself would no longer be a pure function and
would be much harder to test.
"""

from __future__ import annotations

from mirage.continuity.capsule_builder import compute_capsule_hash
from mirage.domain.capsule import ContinuityCapsule


class CapsuleValidationError(Exception):
    pass


def validate_capsule(
    capsule: ContinuityCapsule,
    expected_task_id: str,
    *,
    branch_exists: bool = True,
    current_execution_epoch: int | None = None,
    known_checkpoint_hash: str | None = None,
    latest_known_parent_capsule_hash: str | None = None,
) -> None:
    errors: list[str] = []

    if capsule.task_id != expected_task_id:
        errors.append(
            f"capsule task_id '{capsule.task_id}' does not match expected task '{expected_task_id}'"
        )

    if not branch_exists:
        errors.append(f"source_branch_id '{capsule.source_branch_id}' does not reference an existing branch")

    if current_execution_epoch is not None and capsule.execution_epoch < current_execution_epoch:
        errors.append(
            f"capsule execution_epoch {capsule.execution_epoch} is stale relative to current epoch "
            f"{current_execution_epoch} (invariant 8: a stale checkpoint cannot authorize a newer epoch)"
        )

    recomputed_hash = compute_capsule_hash(
        task_id=capsule.task_id,
        source_branch_id=capsule.source_branch_id,
        execution_epoch=capsule.execution_epoch,
        objective=capsule.objective,
        constraints=capsule.constraints,
        plan_snapshot=capsule.plan_snapshot,
        completed_steps=capsule.completed_steps,
        active_step=capsule.active_step,
        verified_facts=capsule.verified_facts,
        assumptions=capsule.assumptions,
        evidence_references=capsule.evidence_references,
        committed_effects=capsule.committed_effects,
        uncertain_effects=capsule.uncertain_effects,
        pending_actions=capsule.pending_actions,
        allowed_action_classes=capsule.allowed_action_classes,
        prohibited_action_classes=capsule.prohibited_action_classes,
        checkpoint_hash=capsule.checkpoint_hash,
        parent_capsule_hash=capsule.parent_capsule_hash,
    )
    if recomputed_hash != capsule.capsule_hash:
        errors.append("capsule_hash does not match recomputed hash (tampering detected)")

    if known_checkpoint_hash is not None and capsule.checkpoint_hash != known_checkpoint_hash:
        errors.append("checkpoint_hash does not match the known source checkpoint (stale checkpoint)")

    if (
        latest_known_parent_capsule_hash is not None
        and capsule.parent_capsule_hash != latest_known_parent_capsule_hash
    ):
        errors.append("parent_capsule_hash is stale relative to the latest known parent capsule")

    overlap_effects = set(capsule.committed_effects) & set(capsule.pending_actions)
    if overlap_effects:
        errors.append(f"committed effects listed as pending: {sorted(overlap_effects)}")

    overlap_classes = set(capsule.allowed_action_classes) & set(capsule.prohibited_action_classes)
    if overlap_classes:
        errors.append(
            f"action classes both allowed and prohibited: {sorted(a.value for a in overlap_classes)}"
        )

    known_step_ids = {step.id for step in capsule.plan_snapshot.steps}
    for step_id in capsule.completed_steps:
        if step_id not in known_step_ids:
            errors.append(f"completed step '{step_id}' does not exist in plan_snapshot")
    if capsule.active_step is not None and capsule.active_step not in known_step_ids:
        errors.append(f"active_step '{capsule.active_step}' does not exist in plan_snapshot")

    if errors:
        raise CapsuleValidationError("; ".join(errors))
