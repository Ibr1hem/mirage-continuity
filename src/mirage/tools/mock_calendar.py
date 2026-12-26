"""Mock calendar provider (spec section 25.3).

"Simulate duplicate creation": events are also indexed by a content
fingerprint (attendees + start_time + title). If a create request with a
new idempotency key nonetheless describes an event that already exists
under a different key, the existing event is returned rather than a
second one being created — this is `query_by_fingerprint` used
proactively inside `invoke`, not just as a read API.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from mirage.domain.enums import EffectAttemptStatus, FailureMode
from mirage.ports.tools import ToolResult
from mirage.security.integrity import content_hash
from mirage.simulation.failure_injector import FailureInjector


class CalendarTarget(BaseModel):
    attendees: list[str]
    start_time: str


class CalendarPayload(BaseModel):
    title: str
    purpose: str


def _fingerprint(attendees: list[str], start_time: str, title: str) -> str:
    return content_hash({"attendees": sorted(attendees), "start_time": start_time, "title": title})


class MockCalendarTool:
    name = "mock_calendar.create"

    def __init__(self, injector: FailureInjector) -> None:
        self._injector = injector
        self._provider_records: dict[str, ToolResult] = {}
        self._key_by_fingerprint: dict[str, str] = {}

    def invoke(
        self,
        target: dict[str, Any],
        payload: dict[str, Any],
        idempotency_key: str,
        failure_mode: FailureMode = FailureMode.NONE,
    ) -> ToolResult:
        if idempotency_key in self._provider_records:
            return self._provider_records[idempotency_key]

        calendar_target = CalendarTarget.model_validate(target)
        calendar_payload = CalendarPayload.model_validate(payload)
        fingerprint = _fingerprint(
            calendar_target.attendees, calendar_target.start_time, calendar_payload.title
        )

        existing_key = self._key_by_fingerprint.get(fingerprint)
        if existing_key is not None:
            return self._provider_records[existing_key]

        if failure_mode == FailureMode.FAIL_BEFORE_COMMIT:
            return ToolResult(outcome=EffectAttemptStatus.FAILED, error_code="FAIL_BEFORE_COMMIT")

        event_id = self._injector.next_id("evt")
        receipt_payload = {
            "event_id": event_id,
            "attendees": calendar_target.attendees,
            "start_time": calendar_target.start_time,
            "title": calendar_payload.title,
        }
        authoritative = ToolResult(
            outcome=EffectAttemptStatus.SUCCEEDED,
            provider_reference=event_id,
            receipt_payload=receipt_payload,
        )
        self._provider_records[idempotency_key] = authoritative
        self._key_by_fingerprint[fingerprint] = idempotency_key

        if failure_mode == FailureMode.COMMIT_THEN_TIMEOUT:
            return ToolResult(outcome=EffectAttemptStatus.COMMIT_UNKNOWN, provider_reference=event_id)

        return authoritative

    def query(self, idempotency_key: str) -> ToolResult | None:
        return self._provider_records.get(idempotency_key)

    def query_by_fingerprint(
        self, attendees: list[str], start_time: str, title: str
    ) -> ToolResult | None:
        fingerprint = _fingerprint(attendees, start_time, title)
        key = self._key_by_fingerprint.get(fingerprint)
        return self._provider_records.get(key) if key else None
