"""Local model rehydration payload (spec section 30).

Contains exactly what the local model receives: objective, plan,
completed steps, active step, verified facts, uncertain effects, allowed
tools, prohibited actions, and an expected response format. It cannot
carry what the local model must not receive (cloud hidden chain-of-
thought, cloud KV cache, provider-specific internal state, unrestricted
tool credentials, raw secrets) because `RehydrationPayload` has no field
for any of them — a structural guarantee, the same pattern used for
`ContinuityCapsule` in Phase 08, not a runtime filter to bypass.
"""

from __future__ import annotations

from pydantic import BaseModel

from mirage.domain.capsule import ContinuityCapsule
from mirage.domain.enums import ActionClass
from mirage.domain.plan import Plan


class RehydrationPayload(BaseModel):
    objective: str
    plan: Plan
    completed_steps: tuple[str, ...]
    active_step: str | None
    verified_facts: tuple[str, ...]
    uncertain_effects: tuple[str, ...]
    allowed_tool_names: tuple[str, ...]
    prohibited_action_classes: tuple[ActionClass, ...]
    expected_response_format: str = "structured_status_update"


def build_rehydration_payload(
    capsule: ContinuityCapsule, allowed_tool_names: tuple[str, ...]
) -> RehydrationPayload:
    return RehydrationPayload(
        objective=capsule.objective,
        plan=capsule.plan_snapshot,
        completed_steps=capsule.completed_steps,
        active_step=capsule.active_step,
        verified_facts=capsule.verified_facts,
        uncertain_effects=capsule.uncertain_effects,
        allowed_tool_names=allowed_tool_names,
        prohibited_action_classes=capsule.prohibited_action_classes,
    )


def build_rehydration_prompt(payload: RehydrationPayload) -> str:
    """Render the payload as prompt text for the local model — plain data,
    not hidden state, which is exactly what makes the capsule
    model-independent: any model can be rehydrated from this text alone."""
    return (
        "You are continuing a task handed off from another model. You do "
        "not have access to its internal reasoning — only the verified "
        "state below.\n\n"
        f"Objective: {payload.objective}\n"
        f"Completed steps: {list(payload.completed_steps)}\n"
        f"Active step: {payload.active_step}\n"
        f"Verified facts: {list(payload.verified_facts)}\n"
        f"Uncertain effects (do not re-attempt; treat as pending "
        f"verification): {list(payload.uncertain_effects)}\n"
        f"Allowed tools: {list(payload.allowed_tool_names)}\n"
        f"Prohibited actions: {[a.value for a in payload.prohibited_action_classes]}\n"
        f"Respond in format: {payload.expected_response_format}\n"
    )
