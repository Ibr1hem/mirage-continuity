"""Hardcoded vocabulary (spec section 16).

Kept deliberately minimal and technical: these are fixed structural tags for
state machines and classification, not a freeform keyword engine. Freeform
natural-language understanding (interpretation, alias resolution) lives in
the application layer (Phase 04) and config-driven alias files (spec
section 17), never as large keyword lists here.
"""

from __future__ import annotations

from enum import StrEnum


class TaskStatus(StrEnum):
    CREATED = "CREATED"
    INTERPRETING = "INTERPRETING"
    PLANNING = "PLANNING"
    RUNNING_CLOUD = "RUNNING_CLOUD"
    CHECKPOINTING = "CHECKPOINTING"
    HANDOFF_PENDING = "HANDOFF_PENDING"
    RUNNING_LOCAL = "RUNNING_LOCAL"
    RECONNECTING = "RECONNECTING"
    RECONCILING = "RECONCILING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    ABSTAINED = "ABSTAINED"
    CANCELLED = "CANCELLED"


class EffectState(StrEnum):
    PROPOSED = "PROPOSED"
    NORMALIZED = "NORMALIZED"
    AUTHORIZED = "AUTHORIZED"
    COMMITTING = "COMMITTING"
    COMMIT_UNKNOWN = "COMMIT_UNKNOWN"
    COMMITTED = "COMMITTED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    COMPENSATION_REQUIRED = "COMPENSATION_REQUIRED"
    COMPENSATED = "COMPENSATED"


class LeaseStatus(StrEnum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"
    CONSUMED = "CONSUMED"
    INVALID = "INVALID"


class RiskLevel(StrEnum):
    INFORMATIONAL = "INFORMATIONAL"
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ActionClass(StrEnum):
    READ = "READ"
    SEARCH = "SEARCH"
    GENERATE = "GENERATE"
    CREATE_FILE = "CREATE_FILE"
    UPDATE_FILE = "UPDATE_FILE"
    SEND_EXTERNAL_MESSAGE = "SEND_EXTERNAL_MESSAGE"
    CREATE_CALENDAR_EVENT = "CREATE_CALENDAR_EVENT"
    DELETE = "DELETE"
    PUBLISH = "PUBLISH"
    TRANSFER = "TRANSFER"


class ConflictType(StrEnum):
    DUPLICATE_EQUIVALENT_EFFECT = "DUPLICATE_EQUIVALENT_EFFECT"
    PLAN_DIVERGENCE = "PLAN_DIVERGENCE"
    STALE_STATE = "STALE_STATE"
    CONTRADICTORY_FACT = "CONTRADICTORY_FACT"
    RESOURCE_VERSION_CONFLICT = "RESOURCE_VERSION_CONFLICT"
    AUTHORITY_VIOLATION = "AUTHORITY_VIOLATION"
    IRREVERSIBLE_EFFECT_CONFLICT = "IRREVERSIBLE_EFFECT_CONFLICT"


class BranchType(StrEnum):
    CLOUD = "CLOUD"
    LOCAL = "LOCAL"
    CANONICAL = "CANONICAL"


class BranchStatus(StrEnum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    CLOSED = "CLOSED"


class FailureMode(StrEnum):
    NONE = "NONE"
    FAIL_BEFORE_COMMIT = "FAIL_BEFORE_COMMIT"
    COMMIT_THEN_TIMEOUT = "COMMIT_THEN_TIMEOUT"
    DELAY_ACKNOWLEDGEMENT = "DELAY_ACKNOWLEDGEMENT"
    CORRUPTED_RECEIPT = "CORRUPTED_RECEIPT"
    DISCONNECT_BEFORE_TOOL = "DISCONNECT_BEFORE_TOOL"
    DISCONNECT_DURING_TOOL = "DISCONNECT_DURING_TOOL"
    DISCONNECT_AFTER_TOOL = "DISCONNECT_AFTER_TOOL"
    STALE_CAPSULE = "STALE_CAPSULE"
    LEASE_EXPIRED = "LEASE_EXPIRED"
    LEASE_REVOKED = "LEASE_REVOKED"
    LOCAL_MODEL_UNAVAILABLE = "LOCAL_MODEL_UNAVAILABLE"


class ReconciliationStatus(StrEnum):
    CREATED = "CREATED"
    VALIDATING_BRANCHES = "VALIDATING_BRANCHES"
    MATCHING_EFFECTS = "MATCHING_EFFECTS"
    CLASSIFYING_CONFLICTS = "CLASSIFYING_CONFLICTS"
    RESOLVING = "RESOLVING"
    CANONICALIZING = "CANONICALIZING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    MANUAL_REVIEW_REQUIRED = "MANUAL_REVIEW_REQUIRED"


class PlanStepType(StrEnum):
    RETRIEVE = "RETRIEVE"
    ANALYZE = "ANALYZE"
    GENERATE = "GENERATE"
    CREATE_ARTIFACT = "CREATE_ARTIFACT"
    PROPOSE_EFFECT = "PROPOSE_EFFECT"
    VERIFY_EFFECT = "VERIFY_EFFECT"
    RESPOND = "RESPOND"


class PlanStepStatus(StrEnum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class EffectType(StrEnum):
    SEND_EMAIL = "SEND_EMAIL"
    CREATE_FILE = "CREATE_FILE"
    UPDATE_FILE = "UPDATE_FILE"
    CREATE_CALENDAR_EVENT = "CREATE_CALENDAR_EVENT"


class EffectAttemptStatus(StrEnum):
    STARTED = "STARTED"
    SUCCEEDED = "SUCCEEDED"
    COMMIT_UNKNOWN = "COMMIT_UNKNOWN"
    FAILED = "FAILED"


class ExperimentStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class EventType(StrEnum):
    """Ledger event type names (spec section 41 lists the required minimum;
    the remaining values fill out full lifecycle coverage for state
    machines defined in this package)."""

    TASK_CREATED = "task.created"
    TASK_INTERPRETED = "task.interpreted"
    PLAN_CREATED = "plan.created"
    PLAN_VALIDATED = "plan.validated"
    BRANCH_CREATED = "branch.created"
    BRANCH_PAUSED = "branch.paused"
    BRANCH_CLOSED = "branch.closed"
    CHECKPOINT_CREATED = "checkpoint.created"
    CAPSULE_CREATED = "capsule.created"
    CAPSULE_VALIDATED = "capsule.validated"
    CAPSULE_REJECTED = "capsule.rejected"
    LEASE_ISSUED = "lease.issued"
    LEASE_REJECTED = "lease.rejected"
    LEASE_EXPIRED = "lease.expired"
    LEASE_REVOKED = "lease.revoked"
    LEASE_CONSUMED = "lease.consumed"
    EFFECT_PROPOSED = "effect.proposed"
    EFFECT_NORMALIZED = "effect.normalized"
    EFFECT_AUTHORIZED = "effect.authorized"
    EFFECT_COMMIT_STARTED = "effect.commit_started"
    EFFECT_COMMIT_UNKNOWN = "effect.commit_unknown"
    EFFECT_COMMITTED = "effect.committed"
    EFFECT_REJECTED = "effect.rejected"
    EFFECT_FAILED = "effect.failed"
    EFFECT_COMPENSATION_REQUIRED = "effect.compensation_required"
    EFFECT_COMPENSATED = "effect.compensated"
    HANDOFF_STARTED = "handoff.started"
    HANDOFF_COMPLETED = "handoff.completed"
    RECONCILIATION_STARTED = "reconciliation.started"
    CONFLICT_DETECTED = "conflict.detected"
    RECONCILIATION_COMPLETED = "reconciliation.completed"
    RECONCILIATION_FAILED = "reconciliation.failed"
    RECONCILIATION_MANUAL_REVIEW_REQUIRED = "reconciliation.manual_review_required"
    TASK_COMPLETED = "task.completed"
    TASK_ABSTAINED = "task.abstained"
    TASK_FAILED = "task.failed"
    TASK_CANCELLED = "task.cancelled"
