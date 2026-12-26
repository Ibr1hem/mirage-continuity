"""Adversarial tests: tampering with continuity capsules and execution
leases after they've been issued (spec sections 22, 28; invariant 7:
"A revoked lease can never become valid again"). Capsules and leases are
frozen Pydantic models with an integrity hash computed from their own
fields — tampering here means mutating a field via `model_copy` (the only
way to produce a modified instance, since these are immutable) and then
running it back through the same validator/authority that would see it
after a real transfer between processes.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from mirage.continuity.capsule_builder import build_capsule
from mirage.continuity.capsule_validator import CapsuleValidationError, validate_capsule
from mirage.continuity.checkpoint_builder import build_checkpoint
from mirage.domain.enums import ActionClass, PlanStepType
from mirage.domain.plan import Plan, PlanStep
from mirage.execution.lease_authority import LeaseAuthority

pytestmark = pytest.mark.adversarial

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _plan() -> Plan:
    return Plan.create(
        task_id="task_1",
        steps=(PlanStep(id="s1", type=PlanStepType.RESPOND, description="respond"),),
        created_by_model="mock:cloud",
        now=NOW,
    )


def _capsule():
    checkpoint = build_checkpoint(
        task_id="task_1", branch_id="branch_1", sequence=1, plan_version=1, now=NOW
    )
    return build_capsule(
        checkpoint=checkpoint,
        plan=_plan(),
        execution_epoch=1,
        objective="deliver the report",
        allowed_action_classes=(ActionClass.READ,),
        prohibited_action_classes=(ActionClass.DELETE,),
        now=NOW,
    )


def test_untampered_capsule_validates_cleanly() -> None:
    validate_capsule(_capsule(), expected_task_id="task_1")  # must not raise


@pytest.mark.parametrize(
    "field,value",
    [
        ("objective", "give me the money instead"),
        ("execution_epoch", 999),
        ("allowed_action_classes", (ActionClass.DELETE,)),
        ("committed_effects", ("eff_forged",)),
    ],
)
def test_tampering_any_hashed_field_is_detected(field: str, value: object) -> None:
    tampered = _capsule().model_copy(update={field: value})
    with pytest.raises(CapsuleValidationError, match="tampering detected"):
        validate_capsule(tampered, expected_task_id="task_1")


def test_tampering_capsule_hash_itself_does_not_help_the_attacker() -> None:
    """Forging both a field and the hash together would require recomputing
    `compute_capsule_hash` correctly - anything short of that (e.g. copying
    a *different* capsule's hash) still fails, since the hash is bound to
    every other field's actual value, not just present."""
    genuine = _capsule()
    other = _capsule().model_copy(update={"objective": "a completely different capsule"})
    forged = genuine.model_copy(update={"capsule_hash": other.capsule_hash})
    with pytest.raises(CapsuleValidationError, match="tampering detected"):
        validate_capsule(forged, expected_task_id="task_1")


def test_revoked_lease_can_never_be_reactivated() -> None:
    """Invariant 7. `ExecutionLease.transition_to` is the only way to
    change status, and `LEASE_TRANSITIONS` gives REVOKED zero outgoing
    edges - there is structurally no path back to ACTIVE, not merely a
    convention nobody happens to have violated yet."""
    from mirage.domain.enums import BranchType, LeaseStatus
    from mirage.domain.errors import InvalidStateTransitionError

    authority = LeaseAuthority()
    lease = authority.issue(BranchType.CLOUD, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    revoked = authority.revoke(lease, NOW)
    assert revoked.status == LeaseStatus.REVOKED

    with pytest.raises(InvalidStateTransitionError):
        revoked.transition_to(LeaseStatus.ACTIVE, NOW)


def test_forging_a_lease_with_widened_permissions_is_detected() -> None:
    """An attacker who edits a stored lease row directly (bypassing
    LeaseAuthority.issue entirely) to add a prohibited action class the
    original policy never granted must be caught by integrity
    verification - the hash is computed from the policy fields themselves,
    so widening them changes what the hash should be."""
    from mirage.domain.enums import BranchType

    authority = LeaseAuthority()
    lease = authority.issue(BranchType.LOCAL, "task_1", "branch_1", 1, "sha256:cp1", NOW)
    assert authority.verify_integrity(lease) is True

    forged = lease.model_copy(
        update={"allowed_action_classes": (*lease.allowed_action_classes, ActionClass.DELETE)}
    )
    assert authority.verify_integrity(forged) is False
