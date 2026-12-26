"""ContinuityCapsule entity (spec sections 9.6, 28).

This is the model-independent continuity capsule: the transferable unit
handed from one branch/model to another. Validation rules (schema-valid,
hash integrity, no committed effect listed as pending, etc. — spec
section 28) are implemented by `mirage.continuity.capsule_validator`
(Phase 08), not here; this module only defines the typed shape.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from mirage.domain.enums import ActionClass
from mirage.domain.plan import Plan
from mirage.domain.value_objects import new_id

CAPSULE_SCHEMA_VERSION = "1.0"


class ContinuityCapsule(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    schema_version: str = CAPSULE_SCHEMA_VERSION
    task_id: str
    source_branch_id: str
    execution_epoch: int
    objective: str
    constraints: tuple[str, ...] = ()
    plan_snapshot: Plan
    completed_steps: tuple[str, ...] = ()
    active_step: str | None = None
    verified_facts: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()
    evidence_references: tuple[str, ...] = ()
    committed_effects: tuple[str, ...] = ()
    uncertain_effects: tuple[str, ...] = ()
    pending_actions: tuple[str, ...] = ()
    allowed_action_classes: tuple[ActionClass, ...] = ()
    prohibited_action_classes: tuple[ActionClass, ...] = ()
    checkpoint_hash: str
    parent_capsule_hash: str | None = None
    capsule_hash: str
    created_at: datetime

    @classmethod
    def create(
        cls,
        task_id: str,
        source_branch_id: str,
        execution_epoch: int,
        objective: str,
        plan_snapshot: Plan,
        checkpoint_hash: str,
        capsule_hash: str,
        now: datetime,
        constraints: tuple[str, ...] = (),
        completed_steps: tuple[str, ...] = (),
        active_step: str | None = None,
        verified_facts: tuple[str, ...] = (),
        assumptions: tuple[str, ...] = (),
        evidence_references: tuple[str, ...] = (),
        committed_effects: tuple[str, ...] = (),
        uncertain_effects: tuple[str, ...] = (),
        pending_actions: tuple[str, ...] = (),
        allowed_action_classes: tuple[ActionClass, ...] = (),
        prohibited_action_classes: tuple[ActionClass, ...] = (),
        parent_capsule_hash: str | None = None,
    ) -> ContinuityCapsule:
        return cls(
            id=new_id(),
            task_id=task_id,
            source_branch_id=source_branch_id,
            execution_epoch=execution_epoch,
            objective=objective,
            constraints=constraints,
            plan_snapshot=plan_snapshot,
            completed_steps=completed_steps,
            active_step=active_step,
            verified_facts=verified_facts,
            assumptions=assumptions,
            evidence_references=evidence_references,
            committed_effects=committed_effects,
            uncertain_effects=uncertain_effects,
            pending_actions=pending_actions,
            allowed_action_classes=allowed_action_classes,
            prohibited_action_classes=prohibited_action_classes,
            checkpoint_hash=checkpoint_hash,
            parent_capsule_hash=parent_capsule_hash,
            capsule_hash=capsule_hash,
            created_at=now,
        )
