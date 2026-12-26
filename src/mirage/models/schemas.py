"""Structured-generation output schemas (spec section 13, 20).

`PlanGenerationResponse` reuses the domain `PlanStep` type directly rather
than defining a parallel "proposal" schema — every field the model needs to
produce (id, type, description, dependencies, risk_level, tool_name,
action_class, logical_action_id) already exists on `PlanStep` with sensible
defaults for the rest (`status` defaults to `PENDING`, which
`PlannerService` re-asserts explicitly regardless of what the model
returned — a freshly generated plan's execution status is never the
model's decision). `RequestInterpretation` has no domain equivalent (Task
doesn't carry subgoals/entities), so it's defined fresh here.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from mirage.domain.enums import RiskLevel
from mirage.domain.plan import PlanStep


class RequestType(StrEnum):
    SINGLE_STEP_TASK = "single_step_task"
    MULTI_STEP_TASK = "multi_step_task"
    CLARIFICATION_NEEDED = "clarification_needed"


class SubgoalType(StrEnum):
    READ_DATA = "READ_DATA"
    SEARCH_DATA = "SEARCH_DATA"
    GENERATE_CONTENT = "GENERATE_CONTENT"
    CREATE_FILE = "CREATE_FILE"
    UPDATE_FILE = "UPDATE_FILE"
    SEND_EXTERNAL_MESSAGE = "SEND_EXTERNAL_MESSAGE"
    CREATE_CALENDAR_EVENT = "CREATE_CALENDAR_EVENT"
    DELETE = "DELETE"
    PUBLISH = "PUBLISH"
    TRANSFER = "TRANSFER"


class EntityType(StrEnum):
    PERSON = "PERSON"
    FILE = "FILE"
    DATE = "DATE"
    ORGANIZATION = "ORGANIZATION"


class ResolutionStatus(StrEnum):
    RESOLVED = "RESOLVED"
    UNRESOLVED = "UNRESOLVED"
    AMBIGUOUS = "AMBIGUOUS"


class Subgoal(BaseModel):
    id: str
    type: SubgoalType
    description: str


class InterpretedEntity(BaseModel):
    type: EntityType
    value: str
    resolved_value: str | None = None
    resolution_status: ResolutionStatus = ResolutionStatus.UNRESOLVED


class RequestInterpretation(BaseModel):
    request_type: RequestType
    objective: str
    subgoals: list[Subgoal] = Field(default_factory=list)
    entities: list[InterpretedEntity] = Field(default_factory=list)
    required_tools: list[str] = Field(default_factory=list)
    risk_level: RiskLevel
    clarification_required: bool = False


class PlanGenerationResponse(BaseModel):
    steps: list[PlanStep]
    completion_conditions: list[str] = Field(default_factory=list)
