"""Mock email provider (spec section 25.1).

Maintains an authoritative, queryable provider-side record separate from
what `invoke()` returns synchronously — this is what makes
`COMMIT_THEN_TIMEOUT` meaningful: the message really is recorded as sent
(queryable later via `query`), but the caller's immediate result is
`COMMIT_UNKNOWN`, simulating an acknowledgement lost in transit after a
real server-side commit. `mirage.execution.result_verifier` resolves that
uncertainty by calling `query` against this same authoritative record.

Idempotency: a second `invoke()` call with the same `idempotency_key`
returns the stored record unchanged rather than sending again — this is
"duplicate requests detectable" (spec section 25.1) as a direct behavior
of the mock provider, not a separate failure mode to configure. It is a
provider-level safety net distinct from (and in addition to) the
task-level semantic deduplication `mirage.execution.effect_registry`
already performs before a tool is ever called.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from mirage.domain.enums import EffectAttemptStatus, FailureMode
from mirage.ports.tools import ToolResult
from mirage.simulation.failure_injector import FailureInjector


class EmailTarget(BaseModel):
    recipients: list[str]


class EmailPayload(BaseModel):
    subject: str
    purpose: str
    attachment_hashes: list[str] = []


class MockEmailTool:
    name = "mock_email.send"

    def __init__(self, injector: FailureInjector) -> None:
        self._injector = injector
        self._provider_records: dict[str, ToolResult] = {}

    def invoke(
        self,
        target: dict[str, Any],
        payload: dict[str, Any],
        idempotency_key: str,
        failure_mode: FailureMode = FailureMode.NONE,
    ) -> ToolResult:
        if idempotency_key in self._provider_records:
            return self._provider_records[idempotency_key]

        email_target = EmailTarget.model_validate(target)
        email_payload = EmailPayload.model_validate(payload)

        if failure_mode == FailureMode.FAIL_BEFORE_COMMIT:
            # Nothing committed server-side - there is no authoritative
            # record to store; a real failed-before-commit send leaves no trace.
            return ToolResult(outcome=EffectAttemptStatus.FAILED, error_code="FAIL_BEFORE_COMMIT")

        provider_reference = self._injector.next_id("msg")
        receipt_payload: dict[str, Any] = {
            "provider_message_id": provider_reference,
            "recipients": email_target.recipients,
            "subject": email_payload.subject,
        }
        if failure_mode == FailureMode.CORRUPTED_RECEIPT:
            receipt_payload = {**receipt_payload, "checksum": "0000invalid", "corrupted": True}

        authoritative = ToolResult(
            outcome=EffectAttemptStatus.SUCCEEDED,
            provider_reference=provider_reference,
            receipt_payload=receipt_payload,
        )
        self._provider_records[idempotency_key] = authoritative

        if failure_mode == FailureMode.COMMIT_THEN_TIMEOUT:
            return ToolResult(
                outcome=EffectAttemptStatus.COMMIT_UNKNOWN, provider_reference=provider_reference
            )

        return authoritative

    def query(self, idempotency_key: str) -> ToolResult | None:
        return self._provider_records.get(idempotency_key)
