from datetime import UTC, datetime

from mirage.domain.telemetry import ModelInvocation, ToolInvocation

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_model_invocation_create_and_round_trip() -> None:
    record = ModelInvocation.create(
        task_id="task_1",
        branch_id="branch_1",
        model_id="mock:cloud",
        purpose="interpretation",
        latency_ms=120,
        success=True,
        now=NOW,
    )
    assert record.error_code is None
    dumped = record.model_dump_json()
    assert ModelInvocation.model_validate_json(dumped) == record


def test_model_invocation_failure_records_error_code() -> None:
    record = ModelInvocation.create(
        task_id="task_1",
        branch_id=None,
        model_id="mock:local",
        purpose="draft",
        latency_ms=50,
        success=False,
        now=NOW,
        error_code="TIMEOUT",
    )
    assert record.success is False
    assert record.error_code == "TIMEOUT"


def test_tool_invocation_create_and_round_trip() -> None:
    record = ToolInvocation.create(
        task_id="task_1",
        branch_id="branch_1",
        effect_id="effect_1",
        tool_name="mock_email.send",
        attempt_id="attempt_1",
        latency_ms=80,
        success=True,
        now=NOW,
    )
    dumped = record.model_dump_json()
    assert ToolInvocation.model_validate_json(dumped) == record
