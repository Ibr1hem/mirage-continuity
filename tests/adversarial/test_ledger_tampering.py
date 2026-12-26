"""Adversarial tests: tampering with the append-only event ledger (spec
sections 9.10, 18, 41; invariant: any mutation of a stored payload, or
reordering/removal of an event, must be detected). These tamper with
persisted bytes directly through the ORM — bypassing `EventLedger`
entirely, the way a compromised or buggy process touching the database
directly would — not through any domain method, which is the point: the
detection has to survive an attacker who ignores the intended API.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from mirage.domain.enums import EventType, TaskStatus
from mirage.domain.task import Task
from mirage.storage.event_ledger import EventLedger, LedgerTamperError
from mirage.storage.models import LedgerEventRow
from mirage.storage.repositories import SqlTaskRepository

pytestmark = pytest.mark.adversarial

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _seed_task(db_session) -> Task:
    task = Task.create("adversarial test task", "adversarial test task", NOW)
    SqlTaskRepository(db_session).save(task)
    return task


def test_untampered_chain_replays_cleanly(db_session) -> None:
    """Control case: an honest chain must *not* raise."""
    task = _seed_task(db_session)
    ledger = EventLedger()
    ledger.append(db_session, task.id, None, EventType.TASK_CREATED, {"n": 1}, NOW)
    ledger.append(db_session, task.id, None, EventType.TASK_INTERPRETED, {"n": 2}, NOW)
    db_session.commit()

    events = ledger.replay_timeline(db_session, task.id)
    assert [e.event_type for e in events] == [EventType.TASK_CREATED, EventType.TASK_INTERPRETED]


def test_tampering_a_stored_payload_is_detected(db_session) -> None:
    task = _seed_task(db_session)
    ledger = EventLedger()
    ledger.append(db_session, task.id, None, EventType.TASK_CREATED, {"n": 1}, NOW)
    db_session.commit()

    row = db_session.execute(
        select(LedgerEventRow).where(LedgerEventRow.task_id == task.id)
    ).scalar_one()
    row.payload = {"n": 999}  # tampered after the fact, bypassing EventLedger entirely
    db_session.commit()

    with pytest.raises(LedgerTamperError):
        ledger.replay_timeline(db_session, task.id)


def test_tampering_the_previous_event_hash_is_detected(db_session) -> None:
    task = _seed_task(db_session)
    ledger = EventLedger()
    ledger.append(db_session, task.id, None, EventType.TASK_CREATED, {"n": 1}, NOW)
    ledger.append(db_session, task.id, None, EventType.TASK_INTERPRETED, {"n": 2}, NOW)
    db_session.commit()

    second_row = db_session.execute(
        select(LedgerEventRow)
        .where(LedgerEventRow.task_id == task.id, LedgerEventRow.sequence == 2)
    ).scalar_one()
    second_row.previous_event_hash = "sha256:forged"
    db_session.commit()

    with pytest.raises(LedgerTamperError):
        ledger.replay_timeline(db_session, task.id)


def test_deleting_a_middle_event_breaks_the_chain(db_session) -> None:
    """Removing an event (not just editing one) must also be detected -
    the next remaining event's `previous_event_hash` no longer matches
    anything still present."""
    task = _seed_task(db_session)
    ledger = EventLedger()
    ledger.append(db_session, task.id, None, EventType.TASK_CREATED, {"n": 1}, NOW)
    ledger.append(db_session, task.id, None, EventType.TASK_INTERPRETED, {"n": 2}, NOW)
    ledger.append(db_session, task.id, None, EventType.PLAN_CREATED, {"n": 3}, NOW)
    db_session.commit()

    middle_row = db_session.execute(
        select(LedgerEventRow)
        .where(LedgerEventRow.task_id == task.id, LedgerEventRow.sequence == 2)
    ).scalar_one()
    db_session.delete(middle_row)
    db_session.commit()

    with pytest.raises(LedgerTamperError):
        ledger.replay_timeline(db_session, task.id)


def test_task_status_cannot_be_forced_backward_from_a_terminal_state() -> None:
    """A compromised caller attempting to resurrect a completed/failed/
    abstained/cancelled task into an active status must be rejected by the
    domain's own transition guard, independent of anything ledger-related
    (invariant: no transition out of a terminal state)."""
    from mirage.domain.errors import InvalidStateTransitionError

    task = Task.create("x", "x", NOW)
    for status in (TaskStatus.INTERPRETING, TaskStatus.PLANNING, TaskStatus.RUNNING_CLOUD):
        task = task.transition_to(status, NOW)
    task = task.transition_to(TaskStatus.COMPLETED, NOW)

    with pytest.raises(InvalidStateTransitionError):
        task.transition_to(TaskStatus.RUNNING_CLOUD, NOW)
