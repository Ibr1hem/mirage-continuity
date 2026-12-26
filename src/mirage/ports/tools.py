"""Tool port (spec section 24). Pure interface — no tool implementation
details here, only the shape every simulated tool conforms to so
`mirage.execution.tool_gateway` can dispatch on `tool_name` uniformly.

`ToolResult.outcome` reuses `mirage.domain.enums.EffectAttemptStatus`
(SUCCEEDED/COMMIT_UNKNOWN/FAILED) rather than a parallel enum — a tool
result and an effect attempt's terminal status are the same concept.
"""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel, Field

from mirage.domain.enums import EffectAttemptStatus, FailureMode


class ToolResult(BaseModel):
    outcome: EffectAttemptStatus
    provider_reference: str | None = None
    receipt_payload: dict[str, Any] = Field(default_factory=dict)
    error_code: str | None = None


class Tool(Protocol):
    name: str

    def invoke(
        self,
        target: dict[str, Any],
        payload: dict[str, Any],
        idempotency_key: str,
        failure_mode: FailureMode = FailureMode.NONE,
    ) -> ToolResult: ...

    def query(self, idempotency_key: str) -> ToolResult | None: ...
