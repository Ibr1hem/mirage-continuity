"""Task orchestration — the service the API layer (Phase 12) calls to
drive a task through its lifecycle. Wires together every application/
execution/continuity/reconciliation service built in Phases 04-10 behind
the four lifecycle operations spec section 36 exposes over HTTP:
`create_task` (`POST /tasks`), `start` (`POST /tasks/{id}/start`),
`disconnect` (`POST /tasks/{id}/disconnect`), `reconnect`
(`POST /tasks/{id}/reconnect`).

Two deliberate, documented scope boundaries for this phase:

1. `start()` executes bookkeeping plan steps (RETRIEVE/ANALYZE/GENERATE/
   CREATE_ARTIFACT/RESPOND) as immediately complete — no real content
   generation, since content quality isn't what this prototype's
   invention is about — and executes only the *first* `PROPOSE_EFFECT`
   step for real, through the actual tool gateway. That step is the one
   the whole continuity mechanism exists to protect; a plan with more
   than one external-effect step only has its first one executed.
2. Only `SEND_EXTERNAL_MESSAGE` effects are wired through to a real tool
   (`mock_email.send`) here. `EffectNormalizer`/`ToolGateway` already
   support file and calendar effects (Phases 05-07) but this orchestrator
   does not yet route `CREATE_FILE`/`UPDATE_FILE`/`CREATE_CALENDAR_EVENT`
   plan steps to them — `UnsupportedEffectActionError` is raised instead
   of silently no-oping.

`RequestInterpretation` (with its resolved recipient entities) has no
dedicated storage table — Phase 02 never built one, since nothing before
this phase needed interpretation to outlive a single request. It is kept
in an in-process cache (`_interpretations`) for the lifetime of a task so
`start()` can resolve recipients without re-invoking the model. This is a
prototype-appropriate simplification (a task's cloud-side lifecycle is
expected to run within one process), not a hidden persistence gap: it is
documented here and in `docs/implementation/PHASE_12_API.md`.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from mirage.application.alias_resolver import AliasResolver
from mirage.application.contact_directory import ContactDirectory
from mirage.application.interpreter_service import InterpretationAbstainedError, InterpreterService
from mirage.application.planner_service import PlannerService, PlanningAbstainedError
from mirage.application.reconciliation_service import ReconciliationService
from mirage.continuity.checkpoint_builder import build_checkpoint
from mirage.continuity.handoff_controller import HandoffAbstainedError, HandoffController
from mirage.domain.branch import ExecutionBranch
from mirage.domain.enums import (
    ActionClass,
    BranchType,
    EffectState,
    EffectType,
    FailureMode,
    PlanStepType,
    ReconciliationStatus,
    TaskStatus,
)
from mirage.domain.task import Task
from mirage.execution.effect_normalizer import EffectNormalizer
from mirage.execution.effect_registry import EffectRegistry
from mirage.execution.lease_authority import LeaseAuthority
from mirage.execution.plan_validator import PlanValidationError, validate_plan
from mirage.execution.tool_gateway import ToolGateway
from mirage.models.schemas import EntityType, RequestInterpretation, ResolutionStatus
from mirage.ports.model import ModelAdapter
from mirage.ports.tools import Tool
from mirage.storage.event_ledger import EventLedger
from mirage.storage.repositories import (
    SqlBranchRepository,
    SqlCapsuleRepository,
    SqlCheckpointRepository,
    SqlEffectRepository,
    SqlLeaseRepository,
    SqlPlanRepository,
    SqlTaskRepository,
)


class TaskNotFoundError(Exception):
    """No row exists for the given task/branch id."""


class InvalidTaskStateError(Exception):
    """The task exists but is not in a state this operation can act on."""


class UnsupportedEffectActionError(Exception):
    """The plan's effect step uses an action class this orchestrator does
    not yet route to a tool (see module docstring, scope boundary 2)."""


class TaskService:
    def __init__(
        self,
        model: ModelAdapter,
        contacts: ContactDirectory,
        aliases: AliasResolver,
        lease_authority: LeaseAuthority,
        tool_gateway: ToolGateway,
        tools: dict[str, Tool],
        max_plan_steps: int = 12,
    ) -> None:
        self._model = model
        self._contacts = contacts
        self._interpreter = InterpreterService(model, contacts)
        self._planner = PlannerService(model, aliases, max_plan_steps)
        self._lease_authority = lease_authority
        self._gateway = tool_gateway
        self._tools = tools
        self._normalizer = EffectNormalizer(contacts)
        self._max_plan_steps = max_plan_steps
        self._interpretations: dict[str, RequestInterpretation] = {}

    async def create_task(self, session: Session, message: str, now: datetime) -> Task:
        task_repo = SqlTaskRepository(session)
        branch_repo = SqlBranchRepository(session)

        task = Task.create(message, message, now)
        task_repo.save(task)

        branch = ExecutionBranch.create(task.id, BranchType.CLOUD, self._model.model_id, now)
        branch_repo.save(branch)
        task = task.model_copy(update={"active_branch_id": branch.id})
        task = task.transition_to(TaskStatus.INTERPRETING, now)
        task_repo.save(task)

        try:
            interpretation_result = await self._interpreter.interpret(message)
        except InterpretationAbstainedError:
            task = task.transition_to(TaskStatus.ABSTAINED, now)
            task_repo.save(task)
            return task

        self._interpretations[task.id] = interpretation_result.interpretation
        task = task.model_copy(
            update={
                "normalized_user_message": interpretation_result.normalized_message,
                "objective": interpretation_result.interpretation.objective,
            }
        )
        task = task.transition_to(TaskStatus.PLANNING, now)
        task_repo.save(task)

        try:
            plan = await self._planner.generate_plan(
                task.id, interpretation_result.interpretation, now
            )
            validate_plan(plan, interpretation_result.interpretation, max_steps=self._max_plan_steps)
        except (PlanningAbstainedError, PlanValidationError):
            task = task.transition_to(TaskStatus.ABSTAINED, now)
            task_repo.save(task)
            return task

        SqlPlanRepository(session).save(plan)
        task = task.model_copy(update={"active_plan_version": plan.version})
        task = task.transition_to(TaskStatus.RUNNING_CLOUD, now)
        task_repo.save(task)

        initial_checkpoint = build_checkpoint(
            task_id=task.id, branch_id=branch.id, sequence=0, plan_version=plan.version, now=now
        )
        SqlCheckpointRepository(session).save(initial_checkpoint)

        lease = self._lease_authority.issue(
            BranchType.CLOUD,
            task.id,
            branch.id,
            execution_epoch=1,
            checkpoint_hash=initial_checkpoint.state_hash,
            now=now,
        )
        SqlLeaseRepository(session).save(lease)

        return task

    async def start(
        self, session: Session, task_id: str, now: datetime, failure_mode: FailureMode = FailureMode.NONE
    ) -> Task:
        task = self._require_task(session, task_id)
        if task.status != TaskStatus.RUNNING_CLOUD:
            raise InvalidTaskStateError(f"task '{task_id}' is {task.status.value}, not RUNNING_CLOUD")
        if task.active_branch_id is None:
            raise InvalidTaskStateError(f"task '{task_id}' has no active branch")

        plan = SqlPlanRepository(session).get_latest_for_task(task_id)
        branch = SqlBranchRepository(session).get(task.active_branch_id)
        interpretation = self._interpretations.get(task_id)
        if plan is None or branch is None or interpretation is None:
            raise InvalidTaskStateError(f"task '{task_id}' has no plan/branch/interpretation to run")
        lease = SqlLeaseRepository(session).list_for_branch(branch.id)[-1]

        completed: list[str] = []
        propose_step = None
        for step in plan.steps:
            if step.type == PlanStepType.PROPOSE_EFFECT:
                propose_step = step
                break
            completed.append(step.id)

        if propose_step is None:
            task = task.transition_to(TaskStatus.CHECKPOINTING, now)
            task = task.transition_to(TaskStatus.COMPLETED, now)
            SqlTaskRepository(session).save(task)
            return task

        if propose_step.action_class != ActionClass.SEND_EXTERNAL_MESSAGE:
            raise UnsupportedEffectActionError(
                f"step '{propose_step.id}' has action_class "
                f"{propose_step.action_class.value if propose_step.action_class else None!r}; "
                "only SEND_EXTERNAL_MESSAGE is wired to a tool in this phase"
            )

        recipients = [
            entity.resolved_value
            for entity in interpretation.entities
            if entity.type == EntityType.PERSON
            and entity.resolution_status == ResolutionStatus.RESOLVED
            and entity.resolved_value is not None
        ]
        if not recipients:
            raise InvalidTaskStateError(
                f"step '{propose_step.id}' proposes SEND_EXTERNAL_MESSAGE but no PERSON entity "
                "resolved to an email address"
            )

        normalized = self._normalizer.normalize_email(
            recipients=recipients,
            subject=task.objective or task.normalized_user_message,
            purpose=propose_step.logical_action_id or propose_step.id,
        )
        effect, _ = EffectRegistry(SqlEffectRepository(session)).register_or_get(
            task.id, propose_step.logical_action_id or propose_step.id, normalized, execution_epoch=1, now=now
        )

        execution = self._gateway.execute(
            effect=effect,
            lease=lease,
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            tool_name=propose_step.tool_name or "mock_email.send",
            branch_id=branch.id,
            tool_target=normalized.canonical_target,
            tool_payload=normalized.canonical_payload,
            attempt_number=1,
            now=now,
            failure_mode=failure_mode,
        )
        effect_repo = SqlEffectRepository(session)
        effect_repo.save_effect(execution.effect)
        effect_repo.save_attempt(execution.attempt)
        if execution.receipt is not None:
            effect_repo.save_receipt(execution.receipt)

        checkpoint = build_checkpoint(
            task_id=task.id,
            branch_id=branch.id,
            sequence=1,
            plan_version=plan.version,
            now=now,
            completed_step_ids=tuple(completed),
            active_step_id=propose_step.id,
            uncertain_effect_ids=(execution.effect.id,) if execution.effect.state == EffectState.COMMIT_UNKNOWN else (),
        )
        SqlCheckpointRepository(session).save(checkpoint)

        task = task.transition_to(TaskStatus.CHECKPOINTING, now)
        if execution.effect.state == EffectState.COMMITTED:
            task = task.transition_to(TaskStatus.COMPLETED, now)
        elif execution.effect.state != EffectState.COMMIT_UNKNOWN:
            task = task.transition_to(TaskStatus.FAILED, now)
        SqlTaskRepository(session).save(task)
        return task

    async def disconnect(self, session: Session, task_id: str, now: datetime, local_model_id: str) -> Task:
        task = self._require_task(session, task_id)
        if task.status != TaskStatus.CHECKPOINTING or task.active_branch_id is None:
            raise InvalidTaskStateError(f"task '{task_id}' is not ready for handoff")

        cloud_branch = SqlBranchRepository(session).get(task.active_branch_id)
        plan = SqlPlanRepository(session).get_latest_for_task(task_id)
        checkpoint = SqlCheckpointRepository(session).latest_for_branch(task.active_branch_id)
        if cloud_branch is None or plan is None or checkpoint is None:
            raise InvalidTaskStateError(f"task '{task_id}' is missing branch/plan/checkpoint for handoff")

        task = task.transition_to(TaskStatus.HANDOFF_PENDING, now)
        SqlTaskRepository(session).save(task)

        controller = HandoffController(self._lease_authority)
        ledger = EventLedger()
        try:
            handoff = controller.handoff(
                session=session,
                ledger=ledger,
                task=task,
                cloud_branch=cloud_branch,
                checkpoint=checkpoint,
                plan=plan,
                objective=task.objective or task.normalized_user_message,
                local_model_id=local_model_id,
                now=now,
            )
        except HandoffAbstainedError:
            task = task.transition_to(TaskStatus.ABSTAINED, now)
            SqlTaskRepository(session).save(task)
            return task

        SqlCapsuleRepository(session).save(handoff.capsule)
        SqlLeaseRepository(session).save(handoff.local_lease)
        task = task.model_copy(update={"active_branch_id": handoff.local_branch.id})
        task = task.transition_to(TaskStatus.RUNNING_LOCAL, now)
        SqlTaskRepository(session).save(task)
        return task

    async def reconnect(self, session: Session, task_id: str, now: datetime) -> Task:
        task = self._require_task(session, task_id)
        if task.status != TaskStatus.RUNNING_LOCAL or task.active_branch_id is None:
            raise InvalidTaskStateError(f"task '{task_id}' is not running locally")

        local_branch = SqlBranchRepository(session).get(task.active_branch_id)
        if local_branch is None or local_branch.parent_branch_id is None:
            raise InvalidTaskStateError(f"task '{task_id}' has no local branch to reconcile")
        cloud_branch = SqlBranchRepository(session).get(local_branch.parent_branch_id)
        if cloud_branch is None:
            raise InvalidTaskStateError(f"cloud branch for task '{task_id}' not found")

        effect_repo = SqlEffectRepository(session)
        effects = effect_repo.list_for_task(task_id)
        attempts = [a for e in effects for a in effect_repo.list_attempts(e.id)]
        leases = SqlLeaseRepository(session).list_for_branch(
            cloud_branch.id
        ) + SqlLeaseRepository(session).list_for_branch(local_branch.id)

        checkpoint_repo = SqlCheckpointRepository(session)
        cloud_checkpoint = checkpoint_repo.latest_for_branch(cloud_branch.id)
        local_checkpoint = checkpoint_repo.latest_for_branch(local_branch.id)
        if local_checkpoint is None:
            local_checkpoint = build_checkpoint(
                task_id=task_id,
                branch_id=local_branch.id,
                sequence=1,
                plan_version=task.active_plan_version or 1,
                now=now,
            )
            checkpoint_repo.save(local_checkpoint)
        if cloud_checkpoint is None:
            raise InvalidTaskStateError(f"cloud branch for task '{task_id}' has no checkpoint")

        action_class_by_effect = {
            e.id: ActionClass.SEND_EXTERNAL_MESSAGE for e in effects if e.effect_type == EffectType.SEND_EMAIL
        }
        tool_name_by_effect = {
            e.id: "mock_email.send" for e in effects if e.effect_type == EffectType.SEND_EMAIL
        }

        task = task.transition_to(TaskStatus.RECONNECTING, now)
        task = task.transition_to(TaskStatus.RECONCILING, now)
        SqlTaskRepository(session).save(task)

        report = ReconciliationService().reconcile(
            session=session,
            ledger=EventLedger(),
            task_id=task_id,
            cloud_branch=cloud_branch,
            local_branch=local_branch,
            effects=effects,
            attempts=attempts,
            leases=leases,
            action_class_by_effect=action_class_by_effect,
            tool_name_by_effect=tool_name_by_effect,
            tools=self._tools,
            cloud_checkpoint=cloud_checkpoint,
            local_checkpoint=local_checkpoint,
            now=now,
        )

        if report.status == ReconciliationStatus.COMPLETED:
            task = task.model_copy(update={"active_branch_id": report.canonical_branch_id})
            task = task.transition_to(TaskStatus.COMPLETED, now)
        elif report.status == ReconciliationStatus.FAILED:
            task = task.transition_to(TaskStatus.FAILED, now)
        # else MANUAL_REVIEW_REQUIRED: task stays RECONCILING — an unresolved
        # conflict must never be silently collapsed into COMPLETED or FAILED
        # (invariant 13).
        SqlTaskRepository(session).save(task)
        return task

    def _require_task(self, session: Session, task_id: str) -> Task:
        task = SqlTaskRepository(session).get(task_id)
        if task is None:
            raise TaskNotFoundError(f"no task with id '{task_id}'")
        return task
