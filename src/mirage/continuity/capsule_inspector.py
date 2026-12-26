"""Capsule inspector DTOs (spec section 40.3: Objective, Plan, Facts,
Effects, Permissions, Integrity, Raw JSON tabs). Phase 08 builds the typed
view; Phase 12/13 expose and render it — this module has no FastAPI or UI
dependency, only Pydantic.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from mirage.domain.capsule import ContinuityCapsule
from mirage.domain.enums import ActionClass
from mirage.domain.plan import Plan


class CapsuleFactsView(BaseModel):
    verified_facts: tuple[str, ...]
    assumptions: tuple[str, ...]
    evidence_references: tuple[str, ...]


class CapsuleEffectsView(BaseModel):
    committed_effects: tuple[str, ...]
    uncertain_effects: tuple[str, ...]
    pending_actions: tuple[str, ...]


class CapsulePermissionsView(BaseModel):
    allowed_action_classes: tuple[ActionClass, ...]
    prohibited_action_classes: tuple[ActionClass, ...]


class CapsuleIntegrityView(BaseModel):
    checkpoint_hash: str
    parent_capsule_hash: str | None
    capsule_hash: str
    is_valid: bool
    validation_error: str | None = None


class CapsuleInspectorView(BaseModel):
    objective: str
    plan: Plan
    facts: CapsuleFactsView
    effects: CapsuleEffectsView
    permissions: CapsulePermissionsView
    integrity: CapsuleIntegrityView
    raw: dict[str, Any]


def build_inspector_view(
    capsule: ContinuityCapsule, is_valid: bool, validation_error: str | None = None
) -> CapsuleInspectorView:
    return CapsuleInspectorView(
        objective=capsule.objective,
        plan=capsule.plan_snapshot,
        facts=CapsuleFactsView(
            verified_facts=capsule.verified_facts,
            assumptions=capsule.assumptions,
            evidence_references=capsule.evidence_references,
        ),
        effects=CapsuleEffectsView(
            committed_effects=capsule.committed_effects,
            uncertain_effects=capsule.uncertain_effects,
            pending_actions=capsule.pending_actions,
        ),
        permissions=CapsulePermissionsView(
            allowed_action_classes=capsule.allowed_action_classes,
            prohibited_action_classes=capsule.prohibited_action_classes,
        ),
        integrity=CapsuleIntegrityView(
            checkpoint_hash=capsule.checkpoint_hash,
            parent_capsule_hash=capsule.parent_capsule_hash,
            capsule_hash=capsule.capsule_hash,
            is_valid=is_valid,
            validation_error=validation_error,
        ),
        raw=capsule.model_dump(mode="json"),
    )
