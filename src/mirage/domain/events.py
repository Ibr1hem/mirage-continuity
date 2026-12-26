"""LedgerEvent entity (spec sections 9.10, 18).

The event ledger is append-only: no method here mutates an existing event.
Hash chaining (`payload_hash`, `previous_event_hash`) is computed by
`mirage.storage.event_ledger` (Phase 02); this module only defines the
typed shape those hashes attach to.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from mirage.domain.enums import EventType
from mirage.domain.value_objects import new_id


class LedgerEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    task_id: str
    branch_id: str | None
    event_type: EventType
    sequence: int
    causal_parent_id: str | None
    payload: dict[str, Any] = Field(default_factory=dict)
    payload_hash: str
    previous_event_hash: str | None
    recorded_at: datetime

    @classmethod
    def create(
        cls,
        task_id: str,
        branch_id: str | None,
        event_type: EventType,
        sequence: int,
        payload: dict[str, Any],
        payload_hash: str,
        previous_event_hash: str | None,
        now: datetime,
        causal_parent_id: str | None = None,
    ) -> LedgerEvent:
        return cls(
            id=new_id(),
            task_id=task_id,
            branch_id=branch_id,
            event_type=event_type,
            sequence=sequence,
            causal_parent_id=causal_parent_id,
            payload=payload,
            payload_hash=payload_hash,
            previous_event_hash=previous_event_hash,
            recorded_at=now,
        )
