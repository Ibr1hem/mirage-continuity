"""Event ledger: hash chaining, tamper detection, and replay
(spec sections 9.10, 18; Phase 02 acceptance: "Event chain verifies",
"Tampering is detected", "Replay reconstructs task timeline")."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from mirage.domain.enums import EventType
from mirage.domain.task import Task
from mirage.storage.event_ledger import EventLedger, LedgerTamperError, verify_chain
from mirage.storage.models import LedgerEventRow
from mirage.storage.repositories import SqlTaskRepository

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _make_task(session, task_id: str) -> Task:
    repo = SqlTaskRepository(session)
    task = Task.create("send report", "send report", NOW).model_copy(update={"id": task_id})
    repo.save(task)
    return task


def test_append_assigns_increasing_sequence_and_links_hashes(db_session) -> None:
    _make_task(db_session, "task_1")
    ledger = EventLedger()
    first = ledger.append(
        db_session, "task_1", None, EventType.TASK_CREATED, {"objective": "x"}, NOW
    )
    second = ledger.append(
        db_session,
        "task_1",
        None,
        EventType.TASK_INTERPRETED,
        {},
        NOW + timedelta(seconds=1),
        causal_parent_id=first.id,
    )
    assert first.sequence == 1
    assert second.sequence == 2
    assert first.previous_event_hash is None
    assert second.previous_event_hash == first.payload_hash


def test_sequence_numbering_is_independent_per_task(db_session) -> None:
    _make_task(db_session, "task_1")
    _make_task(db_session, "task_2")
    ledger = EventLedger()
    ledger.append(db_session, "task_1", None, EventType.TASK_CREATED, {}, NOW)
    other_first = ledger.append(db_session, "task_2", None, EventType.TASK_CREATED, {}, NOW)
    assert other_first.sequence == 1


def test_replay_timeline_returns_events_in_order(db_session) -> None:
    _make_task(db_session, "task_1")
    ledger = EventLedger()
    ledger.append(db_session, "task_1", None, EventType.TASK_CREATED, {"n": 1}, NOW)
    ledger.append(
        db_session, "task_1", None, EventType.TASK_INTERPRETED, {"n": 2}, NOW + timedelta(seconds=1)
    )
    ledger.append(
        db_session, "task_1", None, EventType.PLAN_CREATED, {"n": 3}, NOW + timedelta(seconds=2)
    )
    db_session.commit()

    timeline = ledger.replay_timeline(db_session, "task_1")
    assert [e.event_type for e in timeline] == [
        EventType.TASK_CREATED,
        EventType.TASK_INTERPRETED,
        EventType.PLAN_CREATED,
    ]
    assert [e.sequence for e in timeline] == [1, 2, 3]


def test_replay_detects_payload_tampering(db_session) -> None:
    _make_task(db_session, "task_1")
    ledger = EventLedger()
    ledger.append(db_session, "task_1", None, EventType.TASK_CREATED, {"n": 1}, NOW)
    ledger.append(
        db_session, "task_1", None, EventType.TASK_INTERPRETED, {"n": 2}, NOW + timedelta(seconds=1)
    )
    db_session.commit()

    # Simulate tampering: mutate a stored payload directly, bypassing the ledger.
    row = db_session.execute(
        select(LedgerEventRow).where(LedgerEventRow.task_id == "task_1", LedgerEventRow.sequence == 1)
    ).scalar_one()
    row.payload = {"n": 999}
    db_session.commit()

    with pytest.raises(LedgerTamperError):
        ledger.replay_timeline(db_session, "task_1")


def test_replay_detects_broken_chain_from_deleted_event(db_session) -> None:
    _make_task(db_session, "task_1")
    ledger = EventLedger()
    ledger.append(db_session, "task_1", None, EventType.TASK_CREATED, {"n": 1}, NOW)
    ledger.append(
        db_session, "task_1", None, EventType.TASK_INTERPRETED, {"n": 2}, NOW + timedelta(seconds=1)
    )
    ledger.append(
        db_session, "task_1", None, EventType.PLAN_CREATED, {"n": 3}, NOW + timedelta(seconds=2)
    )
    db_session.commit()

    # Simulate tampering: remove the middle event, breaking the hash chain
    # between the first and third events.
    middle = db_session.execute(
        select(LedgerEventRow).where(LedgerEventRow.task_id == "task_1", LedgerEventRow.sequence == 2)
    ).scalar_one()
    db_session.delete(middle)
    db_session.commit()

    with pytest.raises(LedgerTamperError):
        ledger.replay_timeline(db_session, "task_1")


def test_verify_chain_accepts_empty_timeline() -> None:
    verify_chain([])
