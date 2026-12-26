"""SQLAlchemy 2.0 ORM models for every table in spec section 11.

These are storage-layer rows, not domain entities — `mirage.storage.repositories`
translates between them and the immutable Pydantic models in `mirage.domain`.
JSON-shaped columns use `CanonicalJSON`, which serializes through
`mirage.security.integrity.canonical_json_dumps` (sorted keys, compact
separators) so that "all JSON must be stored as canonical JSON text" (spec
section 11) holds for every row, not just effect identity fingerprints.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, TypeDecorator
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from mirage.security.integrity import canonical_json_dumps


class CanonicalJSON(TypeDecorator[Any]):
    """Stores arbitrary JSON-serializable Python values as canonical JSON text."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> str | None:
        if value is None:
            return None
        return canonical_json_dumps(value)

    def process_result_value(self, value: Any, dialect: Any) -> Any:
        if value is None:
            return None
        return json.loads(value)


class UTCDateTime(TypeDecorator[datetime]):
    """SQLite's DATETIME storage does not preserve tzinfo on read-back
    (the sqlite3 driver returns naive datetimes), which would silently turn
    every round-tripped timestamp naive and break equality against the
    original timezone-aware domain entity. This type normalizes to naive
    UTC on write and re-attaches `tzinfo=UTC` on read."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is not None:
            value = value.astimezone(UTC).replace(tzinfo=None)
        return value

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    pass


class TaskRow(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    original_user_message: Mapped[str] = mapped_column(Text)
    normalized_user_message: Mapped[str] = mapped_column(Text)
    objective: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    active_branch_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    active_plan_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


class PlanRow(Base):
    __tablename__ = "plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id"), index=True, nullable=False
    )
    version: Mapped[int] = mapped_column(Integer)
    completion_conditions: Mapped[list[str]] = mapped_column(CanonicalJSON)
    created_by_model: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)


class PlanStepRow(Base):
    __tablename__ = "plan_steps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("plans.id"), index=True, nullable=False
    )
    task_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    position: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(32))
    description: Mapped[str] = mapped_column(Text)
    dependencies: Mapped[list[str]] = mapped_column(CanonicalJSON)
    status: Mapped[str] = mapped_column(String(32))
    tool_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    risk_level: Mapped[str] = mapped_column(String(32))
    action_class: Mapped[str | None] = mapped_column(String(32), nullable=True)
    logical_action_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    result_reference: Mapped[str | None] = mapped_column(String(256), nullable=True)


class BranchRow(Base):
    __tablename__ = "branches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id"), index=True, nullable=False
    )
    branch_type: Mapped[str] = mapped_column(String(32))
    parent_branch_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("branches.id"), nullable=True
    )
    model_id: Mapped[str] = mapped_column(String(128))
    execution_epoch: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


class CheckpointRow(Base):
    __tablename__ = "checkpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id"), index=True, nullable=False
    )
    branch_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("branches.id"), index=True, nullable=False
    )
    sequence: Mapped[int] = mapped_column(Integer)
    plan_version: Mapped[int] = mapped_column(Integer)
    completed_step_ids: Mapped[list[str]] = mapped_column(CanonicalJSON)
    active_step_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    verified_facts: Mapped[list[str]] = mapped_column(CanonicalJSON)
    assumptions: Mapped[list[str]] = mapped_column(CanonicalJSON)
    pending_actions: Mapped[list[str]] = mapped_column(CanonicalJSON)
    uncertain_effect_ids: Mapped[list[str]] = mapped_column(CanonicalJSON)
    state_hash: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)


class CapsuleRow(Base):
    __tablename__ = "capsules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(16))
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id"), index=True, nullable=False
    )
    source_branch_id: Mapped[str] = mapped_column(String(36), ForeignKey("branches.id"))
    execution_epoch: Mapped[int] = mapped_column(Integer)
    objective: Mapped[str] = mapped_column(Text)
    constraints: Mapped[list[str]] = mapped_column(CanonicalJSON)
    plan_snapshot: Mapped[dict[str, Any]] = mapped_column(CanonicalJSON)
    completed_steps: Mapped[list[str]] = mapped_column(CanonicalJSON)
    active_step: Mapped[str | None] = mapped_column(String(36), nullable=True)
    verified_facts: Mapped[list[str]] = mapped_column(CanonicalJSON)
    assumptions: Mapped[list[str]] = mapped_column(CanonicalJSON)
    evidence_references: Mapped[list[str]] = mapped_column(CanonicalJSON)
    committed_effects: Mapped[list[str]] = mapped_column(CanonicalJSON)
    uncertain_effects: Mapped[list[str]] = mapped_column(CanonicalJSON)
    pending_actions: Mapped[list[str]] = mapped_column(CanonicalJSON)
    allowed_action_classes: Mapped[list[str]] = mapped_column(CanonicalJSON)
    prohibited_action_classes: Mapped[list[str]] = mapped_column(CanonicalJSON)
    checkpoint_hash: Mapped[str] = mapped_column(String(128))
    parent_capsule_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    capsule_hash: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)


class LeaseRow(Base):
    __tablename__ = "leases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id"), index=True, nullable=False
    )
    branch_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("branches.id"), index=True, nullable=False
    )
    execution_epoch: Mapped[int] = mapped_column(Integer)
    checkpoint_hash: Mapped[str] = mapped_column(String(128))
    allowed_action_classes: Mapped[list[str]] = mapped_column(CanonicalJSON)
    prohibited_action_classes: Mapped[list[str]] = mapped_column(CanonicalJSON)
    allowed_tool_names: Mapped[list[str]] = mapped_column(CanonicalJSON)
    max_tool_calls: Mapped[int] = mapped_column(Integer)
    max_external_effects: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime())
    nonce: Mapped[str] = mapped_column(String(36))
    status: Mapped[str] = mapped_column(String(32), index=True)
    integrity_hash: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


class CanonicalEffectRow(Base):
    __tablename__ = "canonical_effects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id"), index=True, nullable=False
    )
    logical_action_id: Mapped[str] = mapped_column(String(128), index=True)
    effect_type: Mapped[str] = mapped_column(String(32))
    canonical_target: Mapped[dict[str, Any]] = mapped_column(CanonicalJSON)
    canonical_payload: Mapped[dict[str, Any]] = mapped_column(CanonicalJSON)
    semantic_fingerprint: Mapped[str] = mapped_column(String(128), index=True)
    checkpoint_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    execution_epoch: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(32), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())


class EffectAttemptRow(Base):
    __tablename__ = "effect_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    effect_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_effects.id"), index=True, nullable=False
    )
    branch_id: Mapped[str] = mapped_column(String(36), ForeignKey("branches.id"))
    lease_id: Mapped[str] = mapped_column(String(36), ForeignKey("leases.id"))
    attempt_number: Mapped[int] = mapped_column(Integer)
    request_payload: Mapped[dict[str, Any]] = mapped_column(CanonicalJSON)
    request_hash: Mapped[str] = mapped_column(String(128))
    provider_request_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32))
    started_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)


class EffectReceiptRow(Base):
    __tablename__ = "effect_receipts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    effect_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("canonical_effects.id"), index=True, nullable=False
    )
    attempt_id: Mapped[str] = mapped_column(String(36), ForeignKey("effect_attempts.id"))
    provider_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    receipt_payload: Mapped[dict[str, Any]] = mapped_column(CanonicalJSON)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)


class LedgerEventRow(Base):
    __tablename__ = "ledger_events"
    __table_args__ = (Index("ix_ledger_events_task_sequence", "task_id", "sequence", unique=True),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id"), index=True, nullable=False
    )
    branch_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("branches.id"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    causal_parent_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(CanonicalJSON)
    payload_hash: Mapped[str] = mapped_column(String(128))
    previous_event_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)


class ReconciliationRunRow(Base):
    __tablename__ = "reconciliation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id"), index=True, nullable=False
    )
    cloud_branch_id: Mapped[str] = mapped_column(String(36), ForeignKey("branches.id"))
    local_branch_id: Mapped[str] = mapped_column(String(36), ForeignKey("branches.id"))
    status: Mapped[str] = mapped_column(String(32), index=True)
    conflicts: Mapped[list[dict[str, Any]]] = mapped_column(CanonicalJSON)
    resolution: Mapped[str | None] = mapped_column(Text, nullable=True)
    canonical_branch_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("branches.id"), nullable=True
    )
    started_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


class ExperimentRunRow(Base):
    __tablename__ = "experiment_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    scenario_name: Mapped[str] = mapped_column(String(128), index=True)
    baseline_name: Mapped[str] = mapped_column(String(64))
    configuration: Mapped[dict[str, Any]] = mapped_column(CanonicalJSON)
    status: Mapped[str] = mapped_column(String(32), index=True)
    metrics: Mapped[dict[str, float]] = mapped_column(CanonicalJSON)
    result: Mapped[dict[str, Any]] = mapped_column(CanonicalJSON)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


class ModelInvocationRow(Base):
    __tablename__ = "model_invocations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id"), index=True, nullable=False
    )
    branch_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    model_id: Mapped[str] = mapped_column(String(128))
    purpose: Mapped[str] = mapped_column(String(64))
    latency_ms: Mapped[int] = mapped_column(Integer)
    success: Mapped[bool] = mapped_column(Boolean)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)


class ToolInvocationRow(Base):
    __tablename__ = "tool_invocations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id"), index=True, nullable=False
    )
    branch_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    effect_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    tool_name: Mapped[str] = mapped_column(String(64))
    attempt_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer)
    success: Mapped[bool] = mapped_column(Boolean)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
