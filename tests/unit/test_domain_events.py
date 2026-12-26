from datetime import UTC, datetime

from mirage.domain.enums import EventType
from mirage.domain.events import LedgerEvent

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_ledger_event_create_and_round_trip() -> None:
    first = LedgerEvent.create(
        task_id="task_1",
        branch_id="branch_cloud",
        event_type=EventType.TASK_CREATED,
        sequence=1,
        payload={"objective": "send report"},
        payload_hash="sha256:payload1",
        previous_event_hash=None,
        now=NOW,
    )
    second = LedgerEvent.create(
        task_id="task_1",
        branch_id="branch_cloud",
        event_type=EventType.TASK_INTERPRETED,
        sequence=2,
        payload={},
        payload_hash="sha256:payload2",
        previous_event_hash=first.payload_hash,
        now=NOW,
        causal_parent_id=first.id,
    )
    assert second.previous_event_hash == first.payload_hash
    assert second.causal_parent_id == first.id
    dumped = second.model_dump_json()
    assert LedgerEvent.model_validate_json(dumped) == second
