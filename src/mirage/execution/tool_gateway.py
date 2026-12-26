"""Tool gateway (spec section 24) — the only path from a proposed effect to
an actual (simulated) external effect. Models never call tools directly
(invariant 4); this is the gateway that enforces every other tool-related
invariant along the way:

    Model tool proposal          (upstream: Phase 04 interpreter/planner)
      v
    Pydantic validation          (upstream: response_model validation)
      v
    Plan-step validation         (upstream: mirage.execution.plan_validator)
      v
    Lease validation              <- this module
    Effect normalization          (upstream: mirage.execution.effect_normalizer)
    Effect lookup / duplicate decision  (upstream: mirage.execution.effect_registry)
    Attempt creation               <- this module
    Tool execution                 <- this module
    Receipt verification           <- this module (mirage.execution.result_verifier for COMMIT_UNKNOWN)
    Ledger event                   (left to the caller with ledger access)

`execute` refuses to run at all if the effect is already `COMMITTED` or
`COMMIT_UNKNOWN` — invariant 6 (no blind retry after uncertainty) is
therefore structurally impossible to violate through this gateway, not
just discouraged by convention.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from mirage.domain.effect import CanonicalEffect, EffectAttempt, EffectReceipt
from mirage.domain.enums import ActionClass, EffectAttemptStatus, EffectState, FailureMode
from mirage.domain.lease import ExecutionLease
from mirage.execution.lease_authority import LeaseValidationContext, validate_lease_for_action
from mirage.ports.tools import Tool, ToolResult
from mirage.security.integrity import content_hash

_FINAL_STATE_FOR_OUTCOME: dict[EffectAttemptStatus, EffectState] = {
    EffectAttemptStatus.SUCCEEDED: EffectState.COMMITTED,
    EffectAttemptStatus.COMMIT_UNKNOWN: EffectState.COMMIT_UNKNOWN,
    EffectAttemptStatus.FAILED: EffectState.FAILED,
}


class ToolNotFoundError(Exception):
    pass


class BlindRetryError(Exception):
    """Invariant 6: no blind retry after COMMIT_UNKNOWN. Also raised for an
    already-COMMITTED effect — invariant 11 (a committed effect cannot
    transition back)."""


def idempotency_key_for(effect_id: str, attempt_number: int) -> str:
    return f"{effect_id}:{attempt_number}"


@dataclass(frozen=True)
class ToolExecutionResult:
    effect: CanonicalEffect
    attempt: EffectAttempt
    receipt: EffectReceipt | None


class ToolGateway:
    def __init__(self, tools: dict[str, Tool]) -> None:
        self._tools = tools

    def execute(
        self,
        effect: CanonicalEffect,
        lease: ExecutionLease,
        action_class: ActionClass,
        tool_name: str,
        branch_id: str,
        tool_target: dict[str, Any],
        tool_payload: dict[str, Any],
        attempt_number: int,
        now: datetime,
        failure_mode: FailureMode = FailureMode.NONE,
    ) -> ToolExecutionResult:
        if effect.state in (EffectState.COMMIT_UNKNOWN, EffectState.COMMITTED):
            raise BlindRetryError(
                f"effect {effect.id} is {effect.state.value}; refusing to attempt again — "
                "verify via mirage.execution.result_verifier first (invariant 6/11)"
            )

        if tool_name not in self._tools:
            raise ToolNotFoundError(f"no tool registered for '{tool_name}'")
        tool = self._tools[tool_name]

        validate_lease_for_action(
            lease,
            LeaseValidationContext(
                task_id=effect.task_id,
                branch_id=branch_id,
                execution_epoch=lease.execution_epoch,
                checkpoint_hash=lease.checkpoint_hash,
                action_class=action_class,
                tool_name=tool_name,
                now=now,
            ),
        )

        working_effect = effect
        for target_state in (EffectState.NORMALIZED, EffectState.AUTHORIZED, EffectState.COMMITTING):
            if working_effect.state != target_state:
                working_effect = working_effect.transition_to(target_state, now)

        idempotency_key = idempotency_key_for(working_effect.id, attempt_number)
        request_payload = {**tool_target, **tool_payload}
        attempt = EffectAttempt.create(
            effect_id=working_effect.id,
            branch_id=branch_id,
            lease_id=lease.id,
            attempt_number=attempt_number,
            request_payload=request_payload,
            request_hash=content_hash({**request_payload, "idempotency_key": idempotency_key}),
            now=now,
        )

        tool_result = tool.invoke(tool_target, tool_payload, idempotency_key, failure_mode)

        completed_attempt = attempt.complete(
            status=tool_result.outcome,
            now=now,
            provider_request_id=tool_result.provider_reference,
            error_code=tool_result.error_code,
        )

        final_state = _FINAL_STATE_FOR_OUTCOME[tool_result.outcome]
        working_effect = working_effect.transition_to(final_state, now)

        receipt = self._build_receipt(working_effect, completed_attempt, tool_result, final_state, now)
        return ToolExecutionResult(effect=working_effect, attempt=completed_attempt, receipt=receipt)

    @staticmethod
    def _build_receipt(
        effect: CanonicalEffect,
        attempt: EffectAttempt,
        tool_result: ToolResult,
        final_state: EffectState,
        now: datetime,
    ) -> EffectReceipt | None:
        if not tool_result.receipt_payload and tool_result.provider_reference is None:
            return None
        receipt = EffectReceipt.create(
            effect_id=effect.id,
            attempt_id=attempt.id,
            receipt_payload=tool_result.receipt_payload,
            now=now,
            provider_reference=tool_result.provider_reference,
        )
        if final_state == EffectState.COMMITTED:
            receipt = receipt.mark_verified(now)
        return receipt
