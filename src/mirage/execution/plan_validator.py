"""Deterministic plan validation (spec section 21).

Checks unique step IDs, valid/acyclic dependencies, known tool names,
external effects carrying a `logical_action_id`, high-risk steps carrying
one too (needed later for lease authorization, spec section 22), a
required `RESPOND` step, the maximum step count, and — when an
interpretation is supplied — that proposing an external effect requires
every entity to already be resolved (spec: "Required entities are
resolved"; "Unresolved entity handled" means this check exists and fires,
not that unresolved entities are silently tolerated).

`KNOWN_TOOL_NAMES` is a forward reference to the tool identifiers Phase 07
registers with the tool gateway; kept here as the deterministic allowlist
this validator enforces independently of what any single phase's tool
registry happens to contain at runtime.
"""

from __future__ import annotations

from mirage.domain.enums import PlanStepType, RiskLevel
from mirage.domain.errors import DomainValidationError
from mirage.domain.plan import Plan, PlanStep
from mirage.models.schemas import RequestInterpretation, ResolutionStatus

KNOWN_TOOL_NAMES = frozenset(
    {
        "virtual_file.read",
        "virtual_file.write",
        "mock_email.send",
        "mock_calendar.create",
    }
)

DEFAULT_MAX_PLAN_STEPS = 12


class PlanValidationError(DomainValidationError):
    pass


def validate_plan(
    plan: Plan,
    interpretation: RequestInterpretation | None = None,
    max_steps: int = DEFAULT_MAX_PLAN_STEPS,
) -> None:
    errors: list[str] = []

    if not plan.steps:
        errors.append("plan has no steps")
    if len(plan.steps) > max_steps:
        errors.append(f"plan exceeds maximum of {max_steps} steps (has {len(plan.steps)})")

    ids = [step.id for step in plan.steps]
    if len(ids) != len(set(ids)):
        errors.append("duplicate step IDs")
    id_set = set(ids)

    for step in plan.steps:
        for dependency in step.dependencies:
            if dependency not in id_set:
                errors.append(f"step '{step.id}' depends on unknown step '{dependency}'")

    if _has_cycle(plan.steps):
        errors.append("plan contains a dependency cycle")

    for step in plan.steps:
        if step.tool_name is not None and step.tool_name not in KNOWN_TOOL_NAMES:
            errors.append(f"step '{step.id}' references unknown tool '{step.tool_name}'")
        if step.type == PlanStepType.PROPOSE_EFFECT and not step.logical_action_id:
            errors.append(f"step '{step.id}' proposes an external effect without a logical_action_id")
        if step.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL) and not step.logical_action_id:
            errors.append(
                f"step '{step.id}' is {step.risk_level.value} risk but has no logical_action_id "
                "(required for lease authorization)"
            )

    if not any(step.type == PlanStepType.RESPOND for step in plan.steps):
        errors.append("plan has no RESPOND step")

    if interpretation is not None:
        has_effect_step = any(step.type == PlanStepType.PROPOSE_EFFECT for step in plan.steps)
        if has_effect_step:
            unresolved = [
                entity.value
                for entity in interpretation.entities
                if entity.resolution_status != ResolutionStatus.RESOLVED
            ]
            if unresolved:
                errors.append(
                    "plan proposes an external effect but required entities are unresolved: "
                    f"{unresolved}"
                )

    if errors:
        raise PlanValidationError("; ".join(errors))


def _has_cycle(steps: tuple[PlanStep, ...]) -> bool:
    graph = {step.id: step.dependencies for step in steps}
    white, gray, black = 0, 1, 2
    color: dict[str, int] = dict.fromkeys(graph, white)

    def visit(node: str) -> bool:
        color[node] = gray
        for dependency in graph.get(node, ()):
            if dependency not in color:
                continue
            if color[dependency] == gray:
                return True
            if color[dependency] == white and visit(dependency):
                return True
        color[node] = black
        return False

    return any(color[node] == white and visit(node) for node in graph)
