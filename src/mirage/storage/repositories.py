"""SQLAlchemy-backed implementations of the repository ports
(`mirage.ports.repositories`). Each repository is constructed with a
`Session` for the duration of one unit of work (see
`mirage.storage.database.session_scope`)."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from mirage.domain.branch import ExecutionBranch
from mirage.domain.capsule import ContinuityCapsule
from mirage.domain.checkpoint import Checkpoint
from mirage.domain.effect import CanonicalEffect, EffectAttempt, EffectReceipt
from mirage.domain.enums import (
    ActionClass,
    BranchStatus,
    BranchType,
    EffectAttemptStatus,
    EffectState,
    EffectType,
    ExperimentStatus,
    LeaseStatus,
    PlanStepStatus,
    PlanStepType,
    ReconciliationStatus,
    RiskLevel,
    TaskStatus,
)
from mirage.domain.experiment import ExperimentRun
from mirage.domain.lease import ExecutionLease
from mirage.domain.plan import Plan, PlanStep
from mirage.domain.reconciliation import ReconciliationConflict, ReconciliationRun
from mirage.domain.task import Task
from mirage.domain.telemetry import ModelInvocation, ToolInvocation
from mirage.storage.models import (
    BranchRow,
    CanonicalEffectRow,
    CapsuleRow,
    CheckpointRow,
    EffectAttemptRow,
    EffectReceiptRow,
    ExperimentRunRow,
    LeaseRow,
    ModelInvocationRow,
    PlanRow,
    PlanStepRow,
    ReconciliationRunRow,
    TaskRow,
    ToolInvocationRow,
)


class SqlTaskRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save(self, task: Task) -> None:
        row = self.session.get(TaskRow, task.id) or TaskRow(id=task.id)
        row.original_user_message = task.original_user_message
        row.normalized_user_message = task.normalized_user_message
        row.objective = task.objective
        row.status = task.status.value
        row.active_branch_id = task.active_branch_id
        row.active_plan_version = task.active_plan_version
        row.created_at = task.created_at
        row.updated_at = task.updated_at
        row.completed_at = task.completed_at
        self.session.add(row)
        self.session.flush()

    def get(self, task_id: str) -> Task | None:
        row = self.session.get(TaskRow, task_id)
        return self._to_domain(row) if row else None

    def list_all(self) -> list[Task]:
        rows = self.session.execute(select(TaskRow).order_by(TaskRow.created_at)).scalars().all()
        return [self._to_domain(row) for row in rows]

    @staticmethod
    def _to_domain(row: TaskRow) -> Task:
        return Task(
            id=row.id,
            original_user_message=row.original_user_message,
            normalized_user_message=row.normalized_user_message,
            objective=row.objective,
            status=TaskStatus(row.status),
            active_branch_id=row.active_branch_id,
            active_plan_version=row.active_plan_version,
            created_at=row.created_at,
            updated_at=row.updated_at,
            completed_at=row.completed_at,
        )


class SqlPlanRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save(self, plan: Plan) -> None:
        row = self.session.get(PlanRow, plan.id) or PlanRow(id=plan.id)
        row.task_id = plan.task_id
        row.version = plan.version
        row.completion_conditions = list(plan.completion_conditions)
        row.created_by_model = plan.created_by_model
        row.created_at = plan.created_at
        self.session.add(row)
        self.session.flush()

        self.session.execute(delete(PlanStepRow).where(PlanStepRow.plan_id == plan.id))
        for position, step in enumerate(plan.steps):
            self.session.add(
                PlanStepRow(
                    id=step.id,
                    plan_id=plan.id,
                    task_id=plan.task_id,
                    position=position,
                    type=step.type.value,
                    description=step.description,
                    dependencies=list(step.dependencies),
                    status=step.status.value,
                    tool_name=step.tool_name,
                    risk_level=step.risk_level.value,
                    action_class=step.action_class.value if step.action_class else None,
                    logical_action_id=step.logical_action_id,
                    result_reference=step.result_reference,
                )
            )
        self.session.flush()

    def get(self, plan_id: str) -> Plan | None:
        row = self.session.get(PlanRow, plan_id)
        return self._to_domain(row) if row else None

    def get_latest_for_task(self, task_id: str) -> Plan | None:
        row = self.session.execute(
            select(PlanRow).where(PlanRow.task_id == task_id).order_by(PlanRow.version.desc()).limit(1)
        ).scalar_one_or_none()
        return self._to_domain(row) if row else None

    def list_for_task(self, task_id: str) -> list[Plan]:
        rows = self.session.execute(
            select(PlanRow).where(PlanRow.task_id == task_id).order_by(PlanRow.version)
        ).scalars().all()
        return [self._to_domain(row) for row in rows]

    def _to_domain(self, row: PlanRow) -> Plan:
        step_rows = self.session.execute(
            select(PlanStepRow).where(PlanStepRow.plan_id == row.id).order_by(PlanStepRow.position)
        ).scalars().all()
        steps = tuple(
            PlanStep(
                id=sr.id,
                type=PlanStepType(sr.type),
                description=sr.description,
                dependencies=tuple(sr.dependencies),
                status=PlanStepStatus(sr.status),
                tool_name=sr.tool_name,
                risk_level=RiskLevel(sr.risk_level),
                action_class=ActionClass(sr.action_class) if sr.action_class else None,
                logical_action_id=sr.logical_action_id,
                result_reference=sr.result_reference,
            )
            for sr in step_rows
        )
        return Plan(
            id=row.id,
            task_id=row.task_id,
            version=row.version,
            steps=steps,
            completion_conditions=tuple(row.completion_conditions),
            created_by_model=row.created_by_model,
            created_at=row.created_at,
        )


class SqlBranchRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save(self, branch: ExecutionBranch) -> None:
        row = self.session.get(BranchRow, branch.id) or BranchRow(id=branch.id)
        row.task_id = branch.task_id
        row.branch_type = branch.branch_type.value
        row.parent_branch_id = branch.parent_branch_id
        row.model_id = branch.model_id
        row.execution_epoch = branch.execution_epoch
        row.status = branch.status.value
        row.created_at = branch.created_at
        row.closed_at = branch.closed_at
        self.session.add(row)
        self.session.flush()

    def get(self, branch_id: str) -> ExecutionBranch | None:
        row = self.session.get(BranchRow, branch_id)
        return self._to_domain(row) if row else None

    def list_for_task(self, task_id: str) -> list[ExecutionBranch]:
        rows = self.session.execute(
            select(BranchRow).where(BranchRow.task_id == task_id).order_by(BranchRow.created_at)
        ).scalars().all()
        return [self._to_domain(row) for row in rows]

    @staticmethod
    def _to_domain(row: BranchRow) -> ExecutionBranch:
        return ExecutionBranch(
            id=row.id,
            task_id=row.task_id,
            branch_type=BranchType(row.branch_type),
            parent_branch_id=row.parent_branch_id,
            model_id=row.model_id,
            execution_epoch=row.execution_epoch,
            status=BranchStatus(row.status),
            created_at=row.created_at,
            closed_at=row.closed_at,
        )


class SqlCheckpointRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save(self, checkpoint: Checkpoint) -> None:
        row = self.session.get(CheckpointRow, checkpoint.id) or CheckpointRow(id=checkpoint.id)
        row.task_id = checkpoint.task_id
        row.branch_id = checkpoint.branch_id
        row.sequence = checkpoint.sequence
        row.plan_version = checkpoint.plan_version
        row.completed_step_ids = list(checkpoint.completed_step_ids)
        row.active_step_id = checkpoint.active_step_id
        row.verified_facts = list(checkpoint.verified_facts)
        row.assumptions = list(checkpoint.assumptions)
        row.pending_actions = list(checkpoint.pending_actions)
        row.uncertain_effect_ids = list(checkpoint.uncertain_effect_ids)
        row.state_hash = checkpoint.state_hash
        row.created_at = checkpoint.created_at
        self.session.add(row)
        self.session.flush()

    def get(self, checkpoint_id: str) -> Checkpoint | None:
        row = self.session.get(CheckpointRow, checkpoint_id)
        return self._to_domain(row) if row else None

    def latest_for_branch(self, branch_id: str) -> Checkpoint | None:
        row = self.session.execute(
            select(CheckpointRow)
            .where(CheckpointRow.branch_id == branch_id)
            .order_by(CheckpointRow.sequence.desc())
            .limit(1)
        ).scalar_one_or_none()
        return self._to_domain(row) if row else None

    def list_for_task(self, task_id: str) -> list[Checkpoint]:
        rows = self.session.execute(
            select(CheckpointRow).where(CheckpointRow.task_id == task_id).order_by(CheckpointRow.sequence)
        ).scalars().all()
        return [self._to_domain(row) for row in rows]

    @staticmethod
    def _to_domain(row: CheckpointRow) -> Checkpoint:
        return Checkpoint(
            id=row.id,
            task_id=row.task_id,
            branch_id=row.branch_id,
            sequence=row.sequence,
            plan_version=row.plan_version,
            completed_step_ids=tuple(row.completed_step_ids),
            active_step_id=row.active_step_id,
            verified_facts=tuple(row.verified_facts),
            assumptions=tuple(row.assumptions),
            pending_actions=tuple(row.pending_actions),
            uncertain_effect_ids=tuple(row.uncertain_effect_ids),
            state_hash=row.state_hash,
            created_at=row.created_at,
        )


class SqlCapsuleRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save(self, capsule: ContinuityCapsule) -> None:
        row = self.session.get(CapsuleRow, capsule.id) or CapsuleRow(id=capsule.id)
        row.schema_version = capsule.schema_version
        row.task_id = capsule.task_id
        row.source_branch_id = capsule.source_branch_id
        row.execution_epoch = capsule.execution_epoch
        row.objective = capsule.objective
        row.constraints = list(capsule.constraints)
        row.plan_snapshot = capsule.plan_snapshot.model_dump(mode="json")
        row.completed_steps = list(capsule.completed_steps)
        row.active_step = capsule.active_step
        row.verified_facts = list(capsule.verified_facts)
        row.assumptions = list(capsule.assumptions)
        row.evidence_references = list(capsule.evidence_references)
        row.committed_effects = list(capsule.committed_effects)
        row.uncertain_effects = list(capsule.uncertain_effects)
        row.pending_actions = list(capsule.pending_actions)
        row.allowed_action_classes = [a.value for a in capsule.allowed_action_classes]
        row.prohibited_action_classes = [a.value for a in capsule.prohibited_action_classes]
        row.checkpoint_hash = capsule.checkpoint_hash
        row.parent_capsule_hash = capsule.parent_capsule_hash
        row.capsule_hash = capsule.capsule_hash
        row.created_at = capsule.created_at
        self.session.add(row)
        self.session.flush()

    def get(self, capsule_id: str) -> ContinuityCapsule | None:
        row = self.session.get(CapsuleRow, capsule_id)
        return self._to_domain(row) if row else None

    def latest_for_task(self, task_id: str) -> ContinuityCapsule | None:
        row = self.session.execute(
            select(CapsuleRow)
            .where(CapsuleRow.task_id == task_id)
            .order_by(CapsuleRow.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        return self._to_domain(row) if row else None

    @staticmethod
    def _to_domain(row: CapsuleRow) -> ContinuityCapsule:
        plan = Plan.model_validate(row.plan_snapshot)
        return ContinuityCapsule(
            id=row.id,
            schema_version=row.schema_version,
            task_id=row.task_id,
            source_branch_id=row.source_branch_id,
            execution_epoch=row.execution_epoch,
            objective=row.objective,
            constraints=tuple(row.constraints),
            plan_snapshot=plan,
            completed_steps=tuple(row.completed_steps),
            active_step=row.active_step,
            verified_facts=tuple(row.verified_facts),
            assumptions=tuple(row.assumptions),
            evidence_references=tuple(row.evidence_references),
            committed_effects=tuple(row.committed_effects),
            uncertain_effects=tuple(row.uncertain_effects),
            pending_actions=tuple(row.pending_actions),
            allowed_action_classes=tuple(ActionClass(a) for a in row.allowed_action_classes),
            prohibited_action_classes=tuple(ActionClass(a) for a in row.prohibited_action_classes),
            checkpoint_hash=row.checkpoint_hash,
            parent_capsule_hash=row.parent_capsule_hash,
            capsule_hash=row.capsule_hash,
            created_at=row.created_at,
        )


class SqlLeaseRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save(self, lease: ExecutionLease) -> None:
        row = self.session.get(LeaseRow, lease.id) or LeaseRow(id=lease.id)
        row.task_id = lease.task_id
        row.branch_id = lease.branch_id
        row.execution_epoch = lease.execution_epoch
        row.checkpoint_hash = lease.checkpoint_hash
        row.allowed_action_classes = [a.value for a in lease.allowed_action_classes]
        row.prohibited_action_classes = [a.value for a in lease.prohibited_action_classes]
        row.allowed_tool_names = list(lease.allowed_tool_names)
        row.max_tool_calls = lease.max_tool_calls
        row.max_external_effects = lease.max_external_effects
        row.expires_at = lease.expires_at
        row.nonce = lease.nonce
        row.status = lease.status.value
        row.integrity_hash = lease.integrity_hash
        row.created_at = lease.created_at
        row.revoked_at = lease.revoked_at
        self.session.add(row)
        self.session.flush()

    def get(self, lease_id: str) -> ExecutionLease | None:
        row = self.session.get(LeaseRow, lease_id)
        return self._to_domain(row) if row else None

    def list_for_branch(self, branch_id: str) -> list[ExecutionLease]:
        rows = self.session.execute(
            select(LeaseRow).where(LeaseRow.branch_id == branch_id).order_by(LeaseRow.created_at)
        ).scalars().all()
        return [self._to_domain(row) for row in rows]

    @staticmethod
    def _to_domain(row: LeaseRow) -> ExecutionLease:
        return ExecutionLease(
            id=row.id,
            task_id=row.task_id,
            branch_id=row.branch_id,
            execution_epoch=row.execution_epoch,
            checkpoint_hash=row.checkpoint_hash,
            allowed_action_classes=tuple(ActionClass(a) for a in row.allowed_action_classes),
            prohibited_action_classes=tuple(ActionClass(a) for a in row.prohibited_action_classes),
            allowed_tool_names=tuple(row.allowed_tool_names),
            max_tool_calls=row.max_tool_calls,
            max_external_effects=row.max_external_effects,
            expires_at=row.expires_at,
            nonce=row.nonce,
            status=LeaseStatus(row.status),
            integrity_hash=row.integrity_hash,
            created_at=row.created_at,
            revoked_at=row.revoked_at,
        )


class SqlEffectRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save_effect(self, effect: CanonicalEffect) -> None:
        row = self.session.get(CanonicalEffectRow, effect.id) or CanonicalEffectRow(id=effect.id)
        row.task_id = effect.task_id
        row.logical_action_id = effect.logical_action_id
        row.effect_type = effect.effect_type.value
        row.canonical_target = effect.canonical_target
        row.canonical_payload = effect.canonical_payload
        row.semantic_fingerprint = effect.semantic_fingerprint
        row.checkpoint_hash = effect.checkpoint_hash
        row.execution_epoch = effect.execution_epoch
        row.state = effect.state.value
        row.created_at = effect.created_at
        row.updated_at = effect.updated_at
        self.session.add(row)
        self.session.flush()

    def get_effect(self, effect_id: str) -> CanonicalEffect | None:
        row = self.session.get(CanonicalEffectRow, effect_id)
        return self._effect_to_domain(row) if row else None

    def find_by_fingerprint(self, task_id: str, fingerprint: str) -> CanonicalEffect | None:
        row = self.session.execute(
            select(CanonicalEffectRow).where(
                CanonicalEffectRow.task_id == task_id,
                CanonicalEffectRow.semantic_fingerprint == fingerprint,
            )
        ).scalar_one_or_none()
        return self._effect_to_domain(row) if row else None

    def list_for_task(self, task_id: str) -> list[CanonicalEffect]:
        rows = self.session.execute(
            select(CanonicalEffectRow)
            .where(CanonicalEffectRow.task_id == task_id)
            .order_by(CanonicalEffectRow.created_at)
        ).scalars().all()
        return [self._effect_to_domain(row) for row in rows]

    def save_attempt(self, attempt: EffectAttempt) -> None:
        row = self.session.get(EffectAttemptRow, attempt.id) or EffectAttemptRow(id=attempt.id)
        row.effect_id = attempt.effect_id
        row.branch_id = attempt.branch_id
        row.lease_id = attempt.lease_id
        row.attempt_number = attempt.attempt_number
        row.request_payload = attempt.request_payload
        row.request_hash = attempt.request_hash
        row.provider_request_id = attempt.provider_request_id
        row.status = attempt.status.value
        row.started_at = attempt.started_at
        row.completed_at = attempt.completed_at
        row.error_code = attempt.error_code
        self.session.add(row)
        self.session.flush()

    def list_attempts(self, effect_id: str) -> list[EffectAttempt]:
        rows = self.session.execute(
            select(EffectAttemptRow)
            .where(EffectAttemptRow.effect_id == effect_id)
            .order_by(EffectAttemptRow.attempt_number)
        ).scalars().all()
        return [self._attempt_to_domain(row) for row in rows]

    def save_receipt(self, receipt: EffectReceipt) -> None:
        row = self.session.get(EffectReceiptRow, receipt.id) or EffectReceiptRow(id=receipt.id)
        row.effect_id = receipt.effect_id
        row.attempt_id = receipt.attempt_id
        row.provider_reference = receipt.provider_reference
        row.receipt_payload = receipt.receipt_payload
        row.verified = receipt.verified
        row.verified_at = receipt.verified_at
        row.created_at = receipt.created_at
        self.session.add(row)
        self.session.flush()

    def list_receipts(self, effect_id: str) -> list[EffectReceipt]:
        rows = self.session.execute(
            select(EffectReceiptRow)
            .where(EffectReceiptRow.effect_id == effect_id)
            .order_by(EffectReceiptRow.created_at)
        ).scalars().all()
        return [self._receipt_to_domain(row) for row in rows]

    @staticmethod
    def _effect_to_domain(row: CanonicalEffectRow) -> CanonicalEffect:
        return CanonicalEffect(
            id=row.id,
            task_id=row.task_id,
            logical_action_id=row.logical_action_id,
            effect_type=EffectType(row.effect_type),
            canonical_target=row.canonical_target,
            canonical_payload=row.canonical_payload,
            semantic_fingerprint=row.semantic_fingerprint,
            checkpoint_hash=row.checkpoint_hash,
            execution_epoch=row.execution_epoch,
            state=EffectState(row.state),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    @staticmethod
    def _attempt_to_domain(row: EffectAttemptRow) -> EffectAttempt:
        return EffectAttempt(
            id=row.id,
            effect_id=row.effect_id,
            branch_id=row.branch_id,
            lease_id=row.lease_id,
            attempt_number=row.attempt_number,
            request_payload=row.request_payload,
            request_hash=row.request_hash,
            provider_request_id=row.provider_request_id,
            status=EffectAttemptStatus(row.status),
            started_at=row.started_at,
            completed_at=row.completed_at,
            error_code=row.error_code,
        )

    @staticmethod
    def _receipt_to_domain(row: EffectReceiptRow) -> EffectReceipt:
        return EffectReceipt(
            id=row.id,
            effect_id=row.effect_id,
            attempt_id=row.attempt_id,
            provider_reference=row.provider_reference,
            receipt_payload=row.receipt_payload,
            verified=row.verified,
            verified_at=row.verified_at,
            created_at=row.created_at,
        )


class SqlReconciliationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save(self, run: ReconciliationRun) -> None:
        row = self.session.get(ReconciliationRunRow, run.id) or ReconciliationRunRow(id=run.id)
        row.task_id = run.task_id
        row.cloud_branch_id = run.cloud_branch_id
        row.local_branch_id = run.local_branch_id
        row.status = run.status.value
        row.conflicts = [c.model_dump(mode="json") for c in run.conflicts]
        row.resolution = run.resolution
        row.canonical_branch_id = run.canonical_branch_id
        row.started_at = run.started_at
        row.completed_at = run.completed_at
        self.session.add(row)
        self.session.flush()

    def get(self, run_id: str) -> ReconciliationRun | None:
        row = self.session.get(ReconciliationRunRow, run_id)
        return self._to_domain(row) if row else None

    def list_for_task(self, task_id: str) -> list[ReconciliationRun]:
        rows = self.session.execute(
            select(ReconciliationRunRow)
            .where(ReconciliationRunRow.task_id == task_id)
            .order_by(ReconciliationRunRow.started_at)
        ).scalars().all()
        return [self._to_domain(row) for row in rows]

    @staticmethod
    def _to_domain(row: ReconciliationRunRow) -> ReconciliationRun:
        conflicts = tuple(ReconciliationConflict.model_validate(c) for c in row.conflicts)
        return ReconciliationRun(
            id=row.id,
            task_id=row.task_id,
            cloud_branch_id=row.cloud_branch_id,
            local_branch_id=row.local_branch_id,
            status=ReconciliationStatus(row.status),
            conflicts=conflicts,
            resolution=row.resolution,
            canonical_branch_id=row.canonical_branch_id,
            started_at=row.started_at,
            completed_at=row.completed_at,
        )


class SqlExperimentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save(self, run: ExperimentRun) -> None:
        row = self.session.get(ExperimentRunRow, run.id) or ExperimentRunRow(id=run.id)
        row.scenario_name = run.scenario_name
        row.baseline_name = run.baseline_name
        row.configuration = run.configuration
        row.status = run.status.value
        row.metrics = run.metrics
        row.result = run.result
        row.started_at = run.started_at
        row.completed_at = run.completed_at
        self.session.add(row)
        self.session.flush()

    def get(self, run_id: str) -> ExperimentRun | None:
        row = self.session.get(ExperimentRunRow, run_id)
        return self._to_domain(row) if row else None

    def list_all(self) -> list[ExperimentRun]:
        rows = self.session.execute(
            select(ExperimentRunRow).order_by(ExperimentRunRow.started_at)
        ).scalars().all()
        return [self._to_domain(row) for row in rows]

    @staticmethod
    def _to_domain(row: ExperimentRunRow) -> ExperimentRun:
        return ExperimentRun(
            id=row.id,
            scenario_name=row.scenario_name,
            baseline_name=row.baseline_name,
            configuration=row.configuration,
            status=ExperimentStatus(row.status),
            metrics=row.metrics,
            result=row.result,
            started_at=row.started_at,
            completed_at=row.completed_at,
        )


class SqlTelemetryRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save_model_invocation(self, record: ModelInvocation) -> None:
        self.session.add(
            ModelInvocationRow(
                id=record.id,
                task_id=record.task_id,
                branch_id=record.branch_id,
                model_id=record.model_id,
                purpose=record.purpose,
                latency_ms=record.latency_ms,
                success=record.success,
                error_code=record.error_code,
                created_at=record.created_at,
            )
        )
        self.session.flush()

    def save_tool_invocation(self, record: ToolInvocation) -> None:
        self.session.add(
            ToolInvocationRow(
                id=record.id,
                task_id=record.task_id,
                branch_id=record.branch_id,
                effect_id=record.effect_id,
                tool_name=record.tool_name,
                attempt_id=record.attempt_id,
                latency_ms=record.latency_ms,
                success=record.success,
                error_code=record.error_code,
                created_at=record.created_at,
            )
        )
        self.session.flush()
