import pytest
from pydantic import ValidationError

from mirage.domain.enums import EffectAttemptStatus, FailureMode
from mirage.simulation.failure_injector import FailureInjector
from mirage.tools.mock_calendar import MockCalendarTool


def _tool() -> MockCalendarTool:
    return MockCalendarTool(FailureInjector(seed=7))


def _target() -> dict:
    return {"attendees": ["ahmed@example.test"], "start_time": "2026-01-01T10:00:00+00:00"}


def _payload() -> dict:
    return {"title": "kickoff meeting", "purpose": "schedule_kickoff"}


def test_create_event_succeeds() -> None:
    tool = _tool()
    result = tool.invoke(_target(), _payload(), "key_1")
    assert result.outcome == EffectAttemptStatus.SUCCEEDED
    assert result.provider_reference is not None


def test_duplicate_creation_with_different_idempotency_key_returns_existing_event() -> None:
    """Spec section 25.3: "Simulate duplicate creation" — same logical
    event proposed under a different idempotency key must not create a
    second calendar entry."""
    tool = _tool()
    first = tool.invoke(_target(), _payload(), "key_1")
    second = tool.invoke(_target(), _payload(), "key_2_different_attempt")
    assert second.provider_reference == first.provider_reference


def test_query_by_fingerprint_finds_created_event() -> None:
    tool = _tool()
    created = tool.invoke(_target(), _payload(), "key_1")
    found = tool.query_by_fingerprint(
        ["ahmed@example.test"], "2026-01-01T10:00:00+00:00", "kickoff meeting"
    )
    assert found is not None
    assert found.provider_reference == created.provider_reference


def test_query_by_fingerprint_returns_none_for_unknown_event() -> None:
    tool = _tool()
    assert tool.query_by_fingerprint(["nobody@example.test"], "2026-01-01T10:00:00+00:00", "x") is None


def test_fail_before_commit_leaves_no_record() -> None:
    tool = _tool()
    result = tool.invoke(_target(), _payload(), "key_1", FailureMode.FAIL_BEFORE_COMMIT)
    assert result.outcome == EffectAttemptStatus.FAILED
    assert tool.query("key_1") is None


def test_commit_then_timeout_provider_shows_committed() -> None:
    tool = _tool()
    result = tool.invoke(_target(), _payload(), "key_1", FailureMode.COMMIT_THEN_TIMEOUT)
    assert result.outcome == EffectAttemptStatus.COMMIT_UNKNOWN
    authoritative = tool.query("key_1")
    assert authoritative is not None
    assert authoritative.outcome == EffectAttemptStatus.SUCCEEDED


def test_malformed_target_rejected_by_schema() -> None:
    tool = _tool()
    with pytest.raises(ValidationError):
        tool.invoke({"attendees": "not-a-list", "start_time": "x"}, _payload(), "key_1")
