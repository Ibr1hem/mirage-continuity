"""ModelInvocation and ToolInvocation records.

Spec section 11 requires `model_invocations` and `tool_invocations` tables
but section 9 does not define entity field lists for them (they are not
part of the five invention components). They are typed here rather than
left as untyped storage rows, per CLAUDE.md rule 12: append-only
observability records, no state machine, matching the structured-logging
fields spec section 41 requires (request/task/branch/model/effect
correlation) without carrying full prompts (redaction stays a logging
concern, not a storage one — these summaries are intentionally short).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from mirage.domain.value_objects import new_id


class ModelInvocation(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    task_id: str
    branch_id: str | None
    model_id: str
    purpose: str
    latency_ms: int
    success: bool
    error_code: str | None = None
    created_at: datetime

    @classmethod
    def create(
        cls,
        task_id: str,
        branch_id: str | None,
        model_id: str,
        purpose: str,
        latency_ms: int,
        success: bool,
        now: datetime,
        error_code: str | None = None,
    ) -> ModelInvocation:
        return cls(
            id=new_id(),
            task_id=task_id,
            branch_id=branch_id,
            model_id=model_id,
            purpose=purpose,
            latency_ms=latency_ms,
            success=success,
            error_code=error_code,
            created_at=now,
        )


class ToolInvocation(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    task_id: str
    branch_id: str | None
    effect_id: str | None
    tool_name: str
    attempt_id: str | None
    latency_ms: int
    success: bool
    error_code: str | None = None
    created_at: datetime

    @classmethod
    def create(
        cls,
        task_id: str,
        branch_id: str | None,
        effect_id: str | None,
        tool_name: str,
        attempt_id: str | None,
        latency_ms: int,
        success: bool,
        now: datetime,
        error_code: str | None = None,
    ) -> ToolInvocation:
        return cls(
            id=new_id(),
            task_id=task_id,
            branch_id=branch_id,
            effect_id=effect_id,
            tool_name=tool_name,
            attempt_id=attempt_id,
            latency_ms=latency_ms,
            success=success,
            error_code=error_code,
            created_at=now,
        )
