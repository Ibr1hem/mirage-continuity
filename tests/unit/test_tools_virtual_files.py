import pytest
from pydantic import ValidationError

from mirage.domain.enums import EffectAttemptStatus, FailureMode
from mirage.tools.virtual_files import VirtualFileReadTool, VirtualFileWriteTool


def test_read_existing_fixture_returns_content_and_hash() -> None:
    tool = VirtualFileReadTool()
    result = tool.invoke({"path": "contact_directory.json"}, {}, "key_1")
    assert result.outcome == EffectAttemptStatus.SUCCEEDED
    assert "content" in result.receipt_payload
    assert result.receipt_payload["content_hash"].startswith("sha256:")


def test_read_missing_file_returns_not_found() -> None:
    tool = VirtualFileReadTool()
    result = tool.invoke({"path": "does_not_exist.txt"}, {}, "key_1")
    assert result.outcome == EffectAttemptStatus.FAILED
    assert result.error_code == "NOT_FOUND"


def test_read_rejects_path_traversal() -> None:
    tool = VirtualFileReadTool()
    result = tool.invoke({"path": "../../pyproject.toml"}, {}, "key_1")
    assert result.outcome == EffectAttemptStatus.FAILED
    assert result.error_code == "PATH_TRAVERSAL_REJECTED"


def test_write_create_then_update_increments_version() -> None:
    tool = VirtualFileWriteTool()
    first = tool.invoke({"path": "summary.txt"}, {"content": "v1"}, "key_1")
    assert first.outcome == EffectAttemptStatus.SUCCEEDED
    assert first.receipt_payload["version"] == 1

    second = tool.invoke({"path": "summary.txt"}, {"content": "v2", "expected_version": 1}, "key_2")
    assert second.outcome == EffectAttemptStatus.SUCCEEDED
    assert second.receipt_payload["version"] == 2
    stored = tool.read_generated("summary.txt")
    assert stored is not None
    assert stored.content == "v2"


def test_write_version_conflict_rejected() -> None:
    tool = VirtualFileWriteTool()
    tool.invoke({"path": "summary.txt"}, {"content": "v1"}, "key_1")
    conflict = tool.invoke(
        {"path": "summary.txt"}, {"content": "v2", "expected_version": 99}, "key_2"
    )
    assert conflict.outcome == EffectAttemptStatus.FAILED
    assert conflict.error_code == "VERSION_CONFLICT"


def test_write_commit_then_timeout_provider_shows_committed() -> None:
    tool = VirtualFileWriteTool()
    result = tool.invoke(
        {"path": "summary.txt"}, {"content": "v1"}, "key_1", FailureMode.COMMIT_THEN_TIMEOUT
    )
    assert result.outcome == EffectAttemptStatus.COMMIT_UNKNOWN
    authoritative = tool.query("key_1")
    assert authoritative is not None
    assert authoritative.outcome == EffectAttemptStatus.SUCCEEDED
    assert tool.read_generated("summary.txt") is not None


def test_write_duplicate_idempotency_key_does_not_rewrite() -> None:
    tool = VirtualFileWriteTool()
    first = tool.invoke({"path": "summary.txt"}, {"content": "v1"}, "key_1")
    second = tool.invoke({"path": "summary.txt"}, {"content": "different"}, "key_1")
    assert second == first
    stored = tool.read_generated("summary.txt")
    assert stored is not None
    assert stored.content == "v1"


def test_write_malformed_payload_rejected_by_schema() -> None:
    tool = VirtualFileWriteTool()
    with pytest.raises(ValidationError):
        tool.invoke({"path": "x.txt"}, {"no_content_field": True}, "key_1")
