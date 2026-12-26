"""Append-only event ledger with hash chaining (spec sections 9.10, 18, 41).

Only `append` and read operations exist on `EventLedger` — there is no
update or delete method, which is the mechanism enforcing "no API route may
directly modify ledger rows" (spec section 11). Each event's
`payload_hash` is `content_hash(payload)` and its `previous_event_hash` is
the prior event's `payload_hash`, forming a hash chain per task. Any
mutation of a stored payload, or reordering/removal of an event, breaks the
chain and is detected by `verify_chain` / surfaced by `replay_timeline`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from mirage.domain.enums import EventType
from mirage.domain.events import LedgerEvent
from mirage.security.integrity import content_hash
from mirage.storage.models import LedgerEventRow


class LedgerTamperError(Exception):
    """Raised when a stored event chain fails hash verification."""


def _row_to_domain(row: LedgerEventRow) -> LedgerEvent:
    return LedgerEvent(
        id=row.id,
        task_id=row.task_id,
        branch_id=row.branch_id,
        event_type=EventType(row.event_type),
        sequence=row.sequence,
        causal_parent_id=row.causal_parent_id,
        payload=row.payload,
        payload_hash=row.payload_hash,
        previous_event_hash=row.previous_event_hash,
        recorded_at=row.recorded_at,
    )


def verify_chain(events: list[LedgerEvent]) -> None:
    """Raise LedgerTamperError if `events` (already ordered by sequence) do
    not form a valid, unbroken hash chain."""
    previous_hash: str | None = None
    for event in events:
        if event.previous_event_hash != previous_hash:
            raise LedgerTamperError(
                f"chain broken at task {event.task_id} sequence {event.sequence}: "
                f"expected previous_event_hash {previous_hash!r}, "
                f"got {event.previous_event_hash!r}"
            )
        recomputed = content_hash(event.payload)
        if recomputed != event.payload_hash:
            raise LedgerTamperError(
                f"payload hash mismatch at task {event.task_id} sequence {event.sequence}: "
                f"stored {event.payload_hash!r}, recomputed {recomputed!r}"
            )
        previous_hash = event.payload_hash


class EventLedger:
    """Application-facing gateway to the ledger_events table. This is the
    only code path permitted to write to that table."""

    def append(
        self,
        session: Session,
        task_id: str,
        branch_id: str | None,
        event_type: EventType,
        payload: dict[str, Any],
        now: datetime,
        causal_parent_id: str | None = None,
    ) -> LedgerEvent:
        last_row = session.execute(
            select(LedgerEventRow)
            .where(LedgerEventRow.task_id == task_id)
            .order_by(LedgerEventRow.sequence.desc())
            .limit(1)
        ).scalar_one_or_none()

        sequence = (last_row.sequence + 1) if last_row is not None else 1
        previous_event_hash = last_row.payload_hash if last_row is not None else None
        payload_hash = content_hash(payload)

        event = LedgerEvent.create(
            task_id=task_id,
            branch_id=branch_id,
            event_type=event_type,
            sequence=sequence,
            payload=payload,
            payload_hash=payload_hash,
            previous_event_hash=previous_event_hash,
            now=now,
            causal_parent_id=causal_parent_id,
        )

        session.add(
            LedgerEventRow(
                id=event.id,
                task_id=event.task_id,
                branch_id=event.branch_id,
                event_type=event.event_type.value,
                sequence=event.sequence,
                causal_parent_id=event.causal_parent_id,
                payload=event.payload,
                payload_hash=event.payload_hash,
                previous_event_hash=event.previous_event_hash,
                recorded_at=event.recorded_at,
            )
        )
        session.flush()
        return event

    def timeline(self, session: Session, task_id: str) -> list[LedgerEvent]:
        """Return all events for a task in sequence order, without
        verifying the chain (raw read)."""
        rows = (
            session.execute(
                select(LedgerEventRow)
                .where(LedgerEventRow.task_id == task_id)
                .order_by(LedgerEventRow.sequence)
            )
            .scalars()
            .all()
        )
        return [_row_to_domain(row) for row in rows]

    def replay_timeline(self, session: Session, task_id: str) -> list[LedgerEvent]:
        """Reconstruct and verify a task's full event timeline. Raises
        LedgerTamperError if the chain has been tampered with."""
        events = self.timeline(session, task_id)
        verify_chain(events)
        return events
