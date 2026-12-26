import pytest
from pydantic import ValidationError

from mirage.domain.enums import EffectAttemptStatus, FailureMode
from mirage.simulation.failure_injector import FailureInjector
from mirage.tools.mock_email import MockEmailTool


def _tool() -> MockEmailTool:
    return MockEmailTool(FailureInjector(seed=42))


def _target() -> dict:
    return {"recipients": ["ahmed@example.test"]}


def _payload() -> dict:
    return {"subject": "final report", "purpose": "deliver_summary", "attachment_hashes": []}


def test_successful_send_returns_committed_with_receipt() -> None:
    tool = _tool()
    result = tool.invoke(_target(), _payload(), "key_1")
    assert result.outcome == EffectAttemptStatus.SUCCEEDED
    assert result.provider_reference is not None
    assert result.receipt_payload["recipients"] == ["ahmed@example.test"]


def test_fail_before_commit_leaves_no_queryable_record() -> None:
    tool = _tool()
    result = tool.invoke(_target(), _payload(), "key_1", FailureMode.FAIL_BEFORE_COMMIT)
    assert result.outcome == EffectAttemptStatus.FAILED
    assert tool.query("key_1") is None


def test_commit_then_timeout_returns_commit_unknown_but_provider_shows_committed() -> None:
    """The core of the primary demo scenario: the send really happened
    server-side, but the caller only learns COMMIT_UNKNOWN."""
    tool = _tool()
    result = tool.invoke(_target(), _payload(), "key_1", FailureMode.COMMIT_THEN_TIMEOUT)
    assert result.outcome == EffectAttemptStatus.COMMIT_UNKNOWN

    authoritative = tool.query("key_1")
    assert authoritative is not None
    assert authoritative.outcome == EffectAttemptStatus.SUCCEEDED


def test_corrupted_receipt_still_commits_but_flags_corruption() -> None:
    tool = _tool()
    result = tool.invoke(_target(), _payload(), "key_1", FailureMode.CORRUPTED_RECEIPT)
    assert result.outcome == EffectAttemptStatus.SUCCEEDED
    assert result.receipt_payload["corrupted"] is True


def test_duplicate_idempotency_key_does_not_resend() -> None:
    tool = _tool()
    first = tool.invoke(_target(), _payload(), "key_1")
    second = tool.invoke(_target(), {"subject": "different subject", "purpose": "x"}, "key_1")
    assert second == first


def test_different_idempotency_keys_produce_different_provider_references() -> None:
    tool = _tool()
    first = tool.invoke(_target(), _payload(), "key_1")
    second = tool.invoke(_target(), _payload(), "key_2")
    assert first.provider_reference != second.provider_reference


def test_malformed_target_rejected_by_schema() -> None:
    tool = _tool()
    with pytest.raises(ValidationError):
        tool.invoke({"recipients": "not-a-list"}, _payload(), "key_1")


def test_malformed_payload_rejected_by_schema() -> None:
    tool = _tool()
    with pytest.raises(ValidationError):
        tool.invoke(_target(), {"purpose": "missing subject field"}, "key_1")


def test_query_unknown_key_returns_none() -> None:
    tool = _tool()
    assert tool.query("never_sent") is None
