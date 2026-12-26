from datetime import UTC, datetime

from mirage.continuity.capsule_builder import build_capsule
from mirage.continuity.checkpoint_builder import build_checkpoint
from mirage.continuity.rehydrator import (
    RehydrationPayload,
    build_rehydration_payload,
    build_rehydration_prompt,
)
from mirage.domain.enums import ActionClass, PlanStepType
from mirage.domain.plan import Plan, PlanStep

NOW = datetime(2026, 1, 1, tzinfo=UTC)

EXPECTED_REHYDRATION_FIELDS = {
    "objective",
    "plan",
    "completed_steps",
    "active_step",
    "verified_facts",
    "uncertain_effects",
    "allowed_tool_names",
    "prohibited_action_classes",
    "expected_response_format",
}


def _capsule():
    plan = Plan.create(
        task_id="task_1",
        steps=(
            PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read report"),
            PlanStep(
                id="step_4",
                type=PlanStepType.PROPOSE_EFFECT,
                description="Send to Ahmed",
                action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
                logical_action_id="send_summary_to_ahmed",
            ),
        ),
        created_by_model="mock:cloud",
        now=NOW,
    )
    checkpoint = build_checkpoint(
        task_id="task_1",
        branch_id="branch_cloud",
        sequence=1,
        plan_version=1,
        now=NOW,
        completed_step_ids=("step_1",),
        active_step_id="step_4",
        verified_facts=("report_v2 exists",),
        uncertain_effect_ids=("effect_1",),
    )
    return build_capsule(
        checkpoint=checkpoint,
        plan=plan,
        execution_epoch=2,
        objective="Prepare and send a report",
        allowed_action_classes=(ActionClass.READ, ActionClass.GENERATE, ActionClass.CREATE_FILE),
        prohibited_action_classes=(ActionClass.SEND_EXTERNAL_MESSAGE,),
        now=NOW,
    )


def test_rehydration_payload_carries_required_state() -> None:
    capsule = _capsule()
    payload = build_rehydration_payload(capsule, allowed_tool_names=("virtual_file.read",))
    assert payload.objective == capsule.objective
    assert payload.completed_steps == ("step_1",)
    assert payload.active_step == "step_4"
    assert payload.verified_facts == ("report_v2 exists",)
    assert payload.uncertain_effects == ("effect_1",)
    assert payload.allowed_tool_names == ("virtual_file.read",)
    assert payload.prohibited_action_classes == (ActionClass.SEND_EXTERNAL_MESSAGE,)


def test_rehydration_payload_has_no_hidden_state_fields() -> None:
    """Spec section 30: the local model must not receive cloud hidden
    chain-of-thought, KV cache, provider-internal state, unrestricted tool
    credentials, or raw secrets — verified structurally: there is no field
    for any of them."""
    assert set(RehydrationPayload.model_fields.keys()) == EXPECTED_REHYDRATION_FIELDS


def test_rehydration_prompt_includes_uncertain_effects_warning() -> None:
    capsule = _capsule()
    payload = build_rehydration_payload(capsule, allowed_tool_names=("virtual_file.read",))
    prompt = build_rehydration_prompt(payload)
    assert "effect_1" in prompt
    assert "do not re-attempt" in prompt
    assert "SEND_EXTERNAL_MESSAGE" in prompt
