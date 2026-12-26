"""Deterministic model routing (spec section 15).

    If connection available and task complexity is moderate/high:
        use cloud model
    If connection unavailable:
        use local model
    If task is marked LOCAL_ONLY:
        use local model
    If local model health fails:
        preserve state and abstain
    If execution requires prohibited local effect:
        draft or defer

"The model may recommend routing but may not decide it" (spec section 15;
invariant 15, spec section 3: models are not authorization authorities) —
`route_model` is a pure function of typed inputs. No model output is
consulted here; a model may only ever supply a *complexity estimate* that
becomes `task_complexity`, produced and validated elsewhere (Phase 04).

One branch is underspecified by the spec as written and is resolved here,
documented explicitly: connected + LOW complexity. The spec only mandates
cloud for moderate/high complexity while connected; it says nothing about
low complexity while connected. Routing that to the local model when it's
healthy (falling back to cloud otherwise) is what actually gives the local
model a reason to exist in the connected case — otherwise `task_complexity`
would have no effect whenever a connection is available, which would make
Ollama pure dead weight outside disconnection scenarios.
"""

from __future__ import annotations

from enum import StrEnum


class TaskComplexity(StrEnum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"


class RoutingTarget(StrEnum):
    CLOUD = "CLOUD"
    LOCAL = "LOCAL"
    ABSTAIN = "ABSTAIN"
    DEFER = "DEFER"


def route_model(
    *,
    connection_available: bool,
    task_complexity: TaskComplexity,
    local_only: bool,
    local_model_healthy: bool,
    requires_prohibited_local_effect: bool = False,
) -> RoutingTarget:
    if local_only:
        return RoutingTarget.LOCAL if local_model_healthy else RoutingTarget.ABSTAIN

    if connection_available:
        if task_complexity in (TaskComplexity.MODERATE, TaskComplexity.HIGH):
            return RoutingTarget.CLOUD
        return RoutingTarget.LOCAL if local_model_healthy else RoutingTarget.CLOUD

    if requires_prohibited_local_effect:
        return RoutingTarget.DEFER
    return RoutingTarget.LOCAL if local_model_healthy else RoutingTarget.ABSTAIN
