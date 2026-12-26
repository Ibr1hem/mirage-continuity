from datetime import UTC, datetime

from mirage.continuity.capsule_builder import build_capsule, compute_capsule_hash
from mirage.continuity.checkpoint_builder import build_checkpoint
from mirage.domain.capsule import ContinuityCapsule
from mirage.domain.enums import ActionClass, PlanStepType
from mirage.domain.plan import Plan, PlanStep

NOW = datetime(2026, 1, 1, tzinfo=UTC)

# Every field spec section 28's capsule schema example lists, used to prove
# no hidden/extra state (e.g. chain-of-thought, KV cache) sneaks onto the
# capsule (spec: "Capsule independent of provider hidden state").
EXPECTED_CAPSULE_FIELDS = {
    "schema_version",
    "capsule_id",
    "task_id",
    "source_branch_id",
    "execution_epoch",
    "objective",
    "constraints",
    "plan_snapshot",
    "completed_steps",
    "active_step",
    "verified_facts",
    "assumptions",
    "evidence_references",
    "committed_effects",
    "uncertain_effects",
    "pending_actions",
    "allowed_action_classes",
    "prohibited_action_classes",
    "checkpoint_hash",
    "parent_capsule_hash",
    "capsule_hash",
    "created_at",
}
# Our domain field names differ slightly from the illustrative JSON example
# (id vs capsule_id) — map for the comparison.
_FIELD_NAME_ALIASES = {"capsule_id": "id"}


def _plan() -> Plan:
    steps = (
        PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read report"),
        PlanStep(
            id="step_4",
            type=PlanStepType.PROPOSE_EFFECT,
            description="Send to Ahmed",
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            logical_action_id="send_summary_to_ahmed",
        ),
    )
    return Plan.create(task_id="task_1", steps=steps, created_by_model="mock:cloud", now=NOW)


def _checkpoint():
    return build_checkpoint(
        task_id="task_1",
        branch_id="branch_cloud",
        sequence=3,
        plan_version=1,
        now=NOW,
        completed_step_ids=("step_1",),
        active_step_id="step_4",
        uncertain_effect_ids=("effect_1",),
    )


def test_build_capsule_derives_progress_fields_from_checkpoint() -> None:
    checkpoint = _checkpoint()
    capsule = build_capsule(
        checkpoint=checkpoint,
        plan=_plan(),
        execution_epoch=1,
        objective="Prepare and send a report",
        allowed_action_classes=(ActionClass.READ, ActionClass.GENERATE, ActionClass.CREATE_FILE),
        prohibited_action_classes=(ActionClass.SEND_EXTERNAL_MESSAGE,),
        now=NOW,
    )
    assert capsule.completed_steps == checkpoint.completed_step_ids
    assert capsule.active_step == checkpoint.active_step_id
    assert capsule.uncertain_effects == checkpoint.uncertain_effect_ids
    assert capsule.checkpoint_hash == checkpoint.state_hash


def test_capsule_hash_is_deterministic() -> None:
    checkpoint = _checkpoint()
    plan = _plan()

    def _build() -> ContinuityCapsule:
        return build_capsule(
            checkpoint=checkpoint,
            plan=plan,
            execution_epoch=1,
            objective="x",
            allowed_action_classes=(ActionClass.READ,),
            prohibited_action_classes=(ActionClass.SEND_EXTERNAL_MESSAGE,),
            now=NOW,
        )

    a = _build()
    b = _build()
    assert a.capsule_hash == b.capsule_hash


def test_capsule_hash_changes_if_objective_changes() -> None:
    checkpoint = _checkpoint()
    plan = _plan()
    a = build_capsule(
        checkpoint=checkpoint,
        plan=plan,
        execution_epoch=1,
        objective="objective A",
        allowed_action_classes=(ActionClass.READ,),
        prohibited_action_classes=(),
        now=NOW,
    )
    b = build_capsule(
        checkpoint=checkpoint,
        plan=plan,
        execution_epoch=1,
        objective="objective B",
        allowed_action_classes=(ActionClass.READ,),
        prohibited_action_classes=(),
        now=NOW,
    )
    assert a.capsule_hash != b.capsule_hash


def test_capsule_round_trip_serialization() -> None:
    capsule = build_capsule(
        checkpoint=_checkpoint(),
        plan=_plan(),
        execution_epoch=1,
        objective="Prepare and send a report",
        allowed_action_classes=(ActionClass.READ, ActionClass.GENERATE),
        prohibited_action_classes=(ActionClass.SEND_EXTERNAL_MESSAGE,),
        now=NOW,
    )
    dumped = capsule.model_dump_json()
    assert ContinuityCapsule.model_validate_json(dumped) == capsule


def test_capsule_schema_has_no_hidden_provider_state_fields() -> None:
    """Spec: "Capsule independent of provider hidden state" — verified by
    checking the capsule's own field set contains nothing beyond what spec
    section 28 documents (no chain-of-thought, KV cache, or other
    provider-internal field can exist, because there is no such field on
    the type at all)."""
    declared_fields = set(ContinuityCapsule.model_fields.keys())
    mapped_expected = {_FIELD_NAME_ALIASES.get(f, f) for f in EXPECTED_CAPSULE_FIELDS}
    assert declared_fields == mapped_expected


def test_compute_capsule_hash_matches_builder_output() -> None:
    checkpoint = _checkpoint()
    plan = _plan()
    capsule = build_capsule(
        checkpoint=checkpoint,
        plan=plan,
        execution_epoch=1,
        objective="x",
        allowed_action_classes=(ActionClass.READ,),
        prohibited_action_classes=(),
        now=NOW,
    )
    recomputed = compute_capsule_hash(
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
    assert recomputed == capsule.capsule_hash
