"""Continuity capsule construction (spec sections 9.6, 28).

This is invention component #2. `build_capsule` derives every field it can
directly from the source `Checkpoint` (completed steps, active step,
verified facts, assumptions, uncertain effects, pending actions) rather
than accepting them as independent parameters that could silently drift
from the checkpoint they claim to represent. `evidence_references` and
`committed_effects` aren't tracked on `Checkpoint` itself, so those remain
explicit inputs supplied by the caller.

`compute_capsule_hash` covers every field on the capsule except the hash
itself and `id`/`created_at` — unlike the effect identity fingerprint
(Phase 05), there is no reason to exclude anything here: a capsule's
integrity check exists specifically to detect *any* tampering with the
capsule's contents, not to establish semantic equivalence across
variations.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from mirage.domain.capsule import ContinuityCapsule
from mirage.domain.checkpoint import Checkpoint
from mirage.domain.enums import ActionClass
from mirage.domain.plan import Plan
from mirage.security.integrity import content_hash


def compute_capsule_hash(
    task_id: str,
    source_branch_id: str,
    execution_epoch: int,
    objective: str,
    constraints: Sequence[str],
    plan_snapshot: Plan,
    completed_steps: Sequence[str],
    active_step: str | None,
    verified_facts: Sequence[str],
    assumptions: Sequence[str],
    evidence_references: Sequence[str],
    committed_effects: Sequence[str],
    uncertain_effects: Sequence[str],
    pending_actions: Sequence[str],
    allowed_action_classes: Sequence[ActionClass],
    prohibited_action_classes: Sequence[ActionClass],
    checkpoint_hash: str,
    parent_capsule_hash: str | None,
) -> str:
    payload = {
        "task_id": task_id,
        "source_branch_id": source_branch_id,
        "execution_epoch": execution_epoch,
        "objective": objective,
        "constraints": sorted(constraints),
        "plan_snapshot": plan_snapshot.model_dump(mode="json"),
        "completed_steps": sorted(completed_steps),
        "active_step": active_step,
        "verified_facts": sorted(verified_facts),
        "assumptions": sorted(assumptions),
        "evidence_references": sorted(evidence_references),
        "committed_effects": sorted(committed_effects),
        "uncertain_effects": sorted(uncertain_effects),
        "pending_actions": sorted(pending_actions),
        "allowed_action_classes": sorted(a.value for a in allowed_action_classes),
        "prohibited_action_classes": sorted(a.value for a in prohibited_action_classes),
        "checkpoint_hash": checkpoint_hash,
        "parent_capsule_hash": parent_capsule_hash,
    }
    return content_hash(payload)


def build_capsule(
    checkpoint: Checkpoint,
    plan: Plan,
    execution_epoch: int,
    objective: str,
    allowed_action_classes: tuple[ActionClass, ...],
    prohibited_action_classes: tuple[ActionClass, ...],
    now: datetime,
    constraints: tuple[str, ...] = (),
    evidence_references: tuple[str, ...] = (),
    committed_effects: tuple[str, ...] = (),
    parent_capsule_hash: str | None = None,
) -> ContinuityCapsule:
    capsule_hash = compute_capsule_hash(
        task_id=checkpoint.task_id,
        source_branch_id=checkpoint.branch_id,
        execution_epoch=execution_epoch,
        objective=objective,
        constraints=constraints,
        plan_snapshot=plan,
        completed_steps=checkpoint.completed_step_ids,
        active_step=checkpoint.active_step_id,
        verified_facts=checkpoint.verified_facts,
        assumptions=checkpoint.assumptions,
        evidence_references=evidence_references,
        committed_effects=committed_effects,
        uncertain_effects=checkpoint.uncertain_effect_ids,
        pending_actions=checkpoint.pending_actions,
        allowed_action_classes=allowed_action_classes,
        prohibited_action_classes=prohibited_action_classes,
        checkpoint_hash=checkpoint.state_hash,
        parent_capsule_hash=parent_capsule_hash,
    )
    return ContinuityCapsule.create(
        task_id=checkpoint.task_id,
        source_branch_id=checkpoint.branch_id,
        execution_epoch=execution_epoch,
        objective=objective,
        plan_snapshot=plan,
        checkpoint_hash=checkpoint.state_hash,
        capsule_hash=capsule_hash,
        now=now,
        constraints=constraints,
        completed_steps=checkpoint.completed_step_ids,
        active_step=checkpoint.active_step_id,
        verified_facts=checkpoint.verified_facts,
        assumptions=checkpoint.assumptions,
        evidence_references=evidence_references,
        committed_effects=committed_effects,
        uncertain_effects=checkpoint.uncertain_effect_ids,
        pending_actions=checkpoint.pending_actions,
        allowed_action_classes=allowed_action_classes,
        prohibited_action_classes=prohibited_action_classes,
        parent_capsule_hash=parent_capsule_hash,
    )
