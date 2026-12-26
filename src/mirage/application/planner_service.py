"""Plan generation (spec section 20).

Converts a validated `RequestInterpretation` into a typed `Plan`. A freshly
generated plan step is always `PENDING` regardless of what the model
returned — execution status is not the model's decision. If the model
didn't classify a step's `action_class`, the deterministic
`AliasResolver` (spec section 17) is tried as a fallback before leaving it
unset; nothing here treats the model as more authoritative than the
config-driven alias table for that classification.

Step IDs are re-namespaced to be globally unique before a `Plan` is built.
`PlanGenerationResponse` reuses the domain `PlanStep` type directly (see
`mirage.models.schemas`'s docstring), which means the *model* supplies each
step's `id` — and the planning prompt only asks for an id "unique" within
the one plan being generated, matching what `mirage.execution.plan_validator`
actually checks (duplicate IDs *within* a plan). But `PlanStepRow.id` is a
global primary key across every plan ever persisted, so two different
tasks whose plans both use the obvious "step_1"/"step_2"/... naming a model
left to its own devices will very plausibly choose independently collide
in storage. Running the full stack in Phase 13 (not just per-test isolated
databases) surfaced exactly this. `_namespace_steps` remaps every id (and
every dependency reference to it, consistently) under a fresh per-call
prefix, preserving the model's intended step graph while guaranteeing
global uniqueness structurally rather than by convention.
"""

from __future__ import annotations

from datetime import datetime

from mirage.application.alias_resolver import AliasResolver
from mirage.domain.enums import PlanStepStatus
from mirage.domain.plan import Plan, PlanStep
from mirage.domain.value_objects import new_id
from mirage.models.schemas import PlanGenerationResponse, RequestInterpretation
from mirage.ports.model import (
    ModelAdapter,
    StructuredGenerationRequest,
    StructuredOutputInvalidError,
)

_PLANNING_INSTRUCTIONS = (
    "You are the MIRAGE task planner. Given the structured interpretation "
    "below, produce an ordered plan of typed steps (RETRIEVE, ANALYZE, "
    "GENERATE, CREATE_ARTIFACT, PROPOSE_EFFECT, VERIFY_EFFECT, RESPOND). "
    "Every step needs a unique id and a dependencies list referencing "
    "earlier step ids. Steps that propose an external effect (sending a "
    "message, creating a calendar event) must be type PROPOSE_EFFECT, have "
    "risk_level HIGH, and set logical_action_id to a short stable slug "
    "identifying the intended effect. The plan must end with a RESPOND "
    "step and must not exceed {max_steps} steps.\n\n"
    "Structured interpretation:\n{interpretation_json}"
)


class PlanningAbstainedError(Exception):
    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


class PlannerService:
    def __init__(self, model: ModelAdapter, alias_resolver: AliasResolver, max_plan_steps: int) -> None:
        self._model = model
        self._aliases = alias_resolver
        self._max_plan_steps = max_plan_steps

    async def generate_plan(
        self, task_id: str, interpretation: RequestInterpretation, now: datetime
    ) -> Plan:
        prompt = _PLANNING_INSTRUCTIONS.format(
            max_steps=self._max_plan_steps,
            interpretation_json=interpretation.model_dump_json(),
        )
        try:
            response = await self._model.generate_structured(
                StructuredGenerationRequest(
                    prompt=prompt,
                    response_model=PlanGenerationResponse,
                    temperature=0.0,
                    max_retries=2,
                )
            )
        except StructuredOutputInvalidError as exc:
            raise PlanningAbstainedError(
                "structured plan generation failed validation after retries"
            ) from exc

        namespaced = _namespace_steps(response.steps)
        steps = tuple(self._finalize_step(step) for step in namespaced)
        return Plan.create(
            task_id=task_id,
            steps=steps,
            created_by_model=self._model.model_id,
            now=now,
            completion_conditions=tuple(response.completion_conditions),
        )

    def _finalize_step(self, step: PlanStep) -> PlanStep:
        action_class = step.action_class
        if action_class is None:
            action_class = self._aliases.resolve_action_class(step.description)
        return step.model_copy(update={"status": PlanStepStatus.PENDING, "action_class": action_class})


def _namespace_steps(steps: list[PlanStep]) -> list[PlanStep]:
    """Remap every step's `id` (and dependency references to it) under one
    fresh prefix shared by this call's whole plan, so ids the model
    considered merely locally unique become globally unique - the
    dependency graph's shape is otherwise untouched."""
    prefix = new_id()
    id_map = {step.id: f"{prefix}:{step.id}" for step in steps}
    return [
        step.model_copy(
            update={
                "id": id_map[step.id],
                "dependencies": tuple(id_map.get(dep, dep) for dep in step.dependencies),
            }
        )
        for step in steps
    ]
