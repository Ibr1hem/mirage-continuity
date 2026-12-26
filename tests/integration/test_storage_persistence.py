"""Integration tests: every entity round-trips through its SQLAlchemy
repository (spec section 49, Phase 02 acceptance: "Full task state
persists"). Uses a fresh temporary SQLite database per test (`db_session`
fixture, spec section 11). Foreign keys are enforced (WAL/FK pragmas are
verified separately in test_database_pragmas.py), so each test creates its
parent rows (task, branch, lease) before the dependent row under test."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from mirage.domain.branch import ExecutionBranch
from mirage.domain.capsule import ContinuityCapsule
from mirage.domain.checkpoint import Checkpoint
from mirage.domain.effect import CanonicalEffect, EffectAttempt, EffectReceipt
from mirage.domain.enums import (
    ActionClass,
    BranchType,
    ConflictType,
    EffectType,
    ExperimentStatus,
    PlanStepType,
    RiskLevel,
    TaskStatus,
)
from mirage.domain.experiment import ExperimentRun
from mirage.domain.lease import ExecutionLease
from mirage.domain.plan import Plan, PlanStep
from mirage.domain.reconciliation import ReconciliationConflict, ReconciliationRun
from mirage.domain.task import Task
from mirage.domain.telemetry import ModelInvocation, ToolInvocation
from mirage.storage.repositories import (
    SqlBranchRepository,
    SqlCapsuleRepository,
    SqlCheckpointRepository,
    SqlEffectRepository,
    SqlExperimentRepository,
    SqlLeaseRepository,
    SqlPlanRepository,
    SqlReconciliationRepository,
    SqlTaskRepository,
    SqlTelemetryRepository,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _make_task(session, task_id: str = "task_1") -> Task:
    repo = SqlTaskRepository(session)
    task = Task.create("send report to ahmed", "send report to ahmed", NOW).model_copy(
        update={"id": task_id}
    )
    repo.save(task)
    return task


def _make_branch(session, task_id: str, branch_id: str = "branch_1") -> ExecutionBranch:
    repo = SqlBranchRepository(session)
    branch = ExecutionBranch.create(
        task_id=task_id, branch_type=BranchType.CLOUD, model_id="mock:cloud", now=NOW
    ).model_copy(update={"id": branch_id})
    repo.save(branch)
    return branch


def test_task_persists_and_reloads(db_session) -> None:
    repo = SqlTaskRepository(db_session)
    task = Task.create("send report to ahmed", "send report to ahmed", NOW)
    repo.save(task)
    reloaded = repo.get(task.id)
    assert reloaded == task
    assert repo.get("missing") is None
    assert task in repo.list_all()


def test_task_update_overwrites_existing_row(db_session) -> None:
    repo = SqlTaskRepository(db_session)
    task = Task.create("send report to ahmed", "send report to ahmed", NOW)
    repo.save(task)
    later = NOW + timedelta(minutes=1)
    updated = task.transition_to(TaskStatus.INTERPRETING, later)
    repo.save(updated)
    reloaded = repo.get(task.id)
    assert reloaded is not None
    assert reloaded.status == TaskStatus.INTERPRETING
    assert len(repo.list_all()) == 1


def test_plan_with_steps_round_trips_in_order(db_session) -> None:
    task = _make_task(db_session)
    plan_repo = SqlPlanRepository(db_session)

    steps = (
        PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read report"),
        PlanStep(id="step_2", type=PlanStepType.GENERATE, description="Summarize"),
        PlanStep(
            id="step_4",
            type=PlanStepType.PROPOSE_EFFECT,
            description="Send to Ahmed",
            dependencies=("step_2",),
            risk_level=RiskLevel.HIGH,
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            logical_action_id="send_summary_to_ahmed",
        ),
    )
    plan = Plan.create(task_id=task.id, steps=steps, created_by_model="mock:cloud", now=NOW)
    plan_repo.save(plan)

    reloaded = plan_repo.get(plan.id)
    assert reloaded is not None
    assert reloaded == plan
    assert [s.id for s in reloaded.steps] == ["step_1", "step_2", "step_4"]
    assert plan_repo.get_latest_for_task(task.id) == plan
    assert plan_repo.list_for_task(task.id) == [plan]


def test_plan_resave_replaces_steps(db_session) -> None:
    task = _make_task(db_session)
    plan_repo = SqlPlanRepository(db_session)
    steps = (PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read"),)
    plan = Plan.create(task_id=task.id, steps=steps, created_by_model="mock:cloud", now=NOW)
    plan_repo.save(plan)

    new_steps = (
        PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read"),
        PlanStep(id="step_2", type=PlanStepType.RESPOND, description="Respond"),
    )
    updated_plan = plan.model_copy(update={"steps": new_steps, "version": 2})
    plan_repo.save(updated_plan)

    reloaded = plan_repo.get(plan.id)
    assert reloaded is not None
    assert [s.id for s in reloaded.steps] == ["step_1", "step_2"]
    assert reloaded.version == 2


def test_branch_round_trip_and_list_for_task(db_session) -> None:
    task = _make_task(db_session)
    branch_repo = SqlBranchRepository(db_session)
    cloud = ExecutionBranch.create(
        task_id=task.id, branch_type=BranchType.CLOUD, model_id="mock:cloud", now=NOW
    )
    branch_repo.save(cloud)
    local = ExecutionBranch.create(
        task_id=task.id,
        branch_type=BranchType.LOCAL,
        model_id="ollama:qwen3:4b",
        now=NOW,
        parent_branch_id=cloud.id,
        execution_epoch=2,
    )
    branch_repo.save(local)

    assert branch_repo.get(cloud.id) == cloud
    branches = branch_repo.list_for_task(task.id)
    assert {b.id for b in branches} == {cloud.id, local.id}


def test_checkpoint_round_trip_and_latest_for_branch(db_session) -> None:
    task = _make_task(db_session)
    branch = _make_branch(db_session, task.id)
    checkpoint_repo = SqlCheckpointRepository(db_session)
    first = Checkpoint.create(
        task_id=task.id,
        branch_id=branch.id,
        sequence=1,
        plan_version=1,
        state_hash="sha256:one",
        now=NOW,
    )
    second = Checkpoint.create(
        task_id=task.id,
        branch_id=branch.id,
        sequence=2,
        plan_version=1,
        state_hash="sha256:two",
        now=NOW + timedelta(minutes=1),
        uncertain_effect_ids=("effect_1",),
    )
    checkpoint_repo.save(first)
    checkpoint_repo.save(second)

    assert checkpoint_repo.get(first.id) == first
    assert checkpoint_repo.latest_for_branch(branch.id) == second
    assert checkpoint_repo.list_for_task(task.id) == [first, second]


def test_capsule_round_trip_preserves_plan_snapshot(db_session) -> None:
    task = _make_task(db_session)
    branch = _make_branch(db_session, task.id)
    capsule_repo = SqlCapsuleRepository(db_session)
    plan = Plan.create(
        task_id=task.id,
        steps=(PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read"),),
        created_by_model="mock:cloud",
        now=NOW,
    )
    capsule = ContinuityCapsule.create(
        task_id=task.id,
        source_branch_id=branch.id,
        execution_epoch=2,
        objective="Prepare and send a report",
        plan_snapshot=plan,
        checkpoint_hash="sha256:checkpoint",
        capsule_hash="sha256:capsule",
        now=NOW,
        uncertain_effects=("effect_1",),
        allowed_action_classes=(ActionClass.READ, ActionClass.GENERATE),
        prohibited_action_classes=(ActionClass.SEND_EXTERNAL_MESSAGE,),
    )
    capsule_repo.save(capsule)

    reloaded = capsule_repo.get(capsule.id)
    assert reloaded is not None
    assert reloaded == capsule
    assert reloaded.plan_snapshot == plan
    assert capsule_repo.latest_for_task(task.id) == capsule


def test_lease_round_trip(db_session) -> None:
    task = _make_task(db_session)
    branch = _make_branch(db_session, task.id)
    lease_repo = SqlLeaseRepository(db_session)
    lease = ExecutionLease.create(
        task_id=task.id,
        branch_id=branch.id,
        execution_epoch=1,
        checkpoint_hash="sha256:abc",
        allowed_action_classes=(ActionClass.READ,),
        max_tool_calls=5,
        max_external_effects=1,
        expires_at=NOW + timedelta(minutes=10),
        integrity_hash="sha256:integrity",
        now=NOW,
    )
    lease_repo.save(lease)
    assert lease_repo.get(lease.id) == lease
    assert lease_repo.list_for_branch(branch.id) == [lease]


def test_effect_attempt_and_receipt_round_trip(db_session) -> None:
    task = _make_task(db_session)
    branch = _make_branch(db_session, task.id)
    lease_repo = SqlLeaseRepository(db_session)
    lease = ExecutionLease.create(
        task_id=task.id,
        branch_id=branch.id,
        execution_epoch=1,
        checkpoint_hash="sha256:abc",
        allowed_action_classes=(ActionClass.READ,),
        max_tool_calls=5,
        max_external_effects=1,
        expires_at=NOW + timedelta(minutes=10),
        integrity_hash="sha256:integrity",
        now=NOW,
    )
    lease_repo.save(lease)

    effect_repo = SqlEffectRepository(db_session)
    effect = CanonicalEffect.create(
        task_id=task.id,
        logical_action_id="send_summary_to_ahmed",
        effect_type=EffectType.SEND_EMAIL,
        canonical_target={"recipients": ["ahmed@example.test"]},
        canonical_payload={"subject": "final report"},
        semantic_fingerprint="SEND_EMAIL:9f1ab",
        execution_epoch=1,
        now=NOW,
    )
    effect_repo.save_effect(effect)
    assert effect_repo.get_effect(effect.id) == effect
    assert effect_repo.find_by_fingerprint(task.id, "SEND_EMAIL:9f1ab") == effect
    assert effect_repo.find_by_fingerprint(task.id, "SEND_EMAIL:missing") is None
    assert effect_repo.list_for_task(task.id) == [effect]

    attempt = EffectAttempt.create(
        effect_id=effect.id,
        branch_id=branch.id,
        lease_id=lease.id,
        attempt_number=1,
        request_payload={"to": ["ahmed@example.test"]},
        request_hash="sha256:req",
        now=NOW,
    )
    effect_repo.save_attempt(attempt)
    assert effect_repo.list_attempts(effect.id) == [attempt]

    receipt = EffectReceipt.create(
        effect_id=effect.id,
        attempt_id=attempt.id,
        receipt_payload={"provider_message_id": "prov_1"},
        now=NOW,
        provider_reference="prov_1",
    )
    effect_repo.save_receipt(receipt)
    assert effect_repo.list_receipts(effect.id) == [receipt]


def test_reconciliation_run_round_trip_with_typed_conflicts(db_session) -> None:
    task = _make_task(db_session)
    branch_repo = SqlBranchRepository(db_session)
    cloud_branch = ExecutionBranch.create(
        task_id=task.id, branch_type=BranchType.CLOUD, model_id="mock:cloud", now=NOW
    )
    local_branch = ExecutionBranch.create(
        task_id=task.id, branch_type=BranchType.LOCAL, model_id="ollama:qwen3:4b", now=NOW
    )
    branch_repo.save(cloud_branch)
    branch_repo.save(local_branch)

    recon_repo = SqlReconciliationRepository(db_session)
    run = ReconciliationRun.create(
        task_id=task.id,
        cloud_branch_id=cloud_branch.id,
        local_branch_id=local_branch.id,
        now=NOW,
    )
    conflict = ReconciliationConflict(
        conflict_type=ConflictType.DUPLICATE_EQUIVALENT_EFFECT,
        description="dup",
        related_effect_ids=("effect_1", "effect_2"),
    )
    run = run.with_conflicts((conflict,))
    recon_repo.save(run)

    reloaded = recon_repo.get(run.id)
    assert reloaded is not None
    assert reloaded == run
    assert reloaded.conflicts[0].conflict_type == ConflictType.DUPLICATE_EQUIVALENT_EFFECT
    assert recon_repo.list_for_task(task.id) == [run]


def test_experiment_run_round_trip(db_session) -> None:
    exp_repo = SqlExperimentRepository(db_session)
    run = ExperimentRun.create(
        scenario_name="commit-then-timeout-email",
        baseline_name="MIRAGE",
        configuration={"seed": 42},
        now=NOW,
    )
    run = run.transition_to(ExperimentStatus.RUNNING, NOW)
    run = run.with_metrics(metrics={"duplicate_effect_count": 0.0}, result={"task_completed": True})
    exp_repo.save(run)

    reloaded = exp_repo.get(run.id)
    assert reloaded is not None
    assert reloaded == run
    assert reloaded.metrics["duplicate_effect_count"] == 0.0
    assert run in exp_repo.list_all()


def test_telemetry_records_persist(db_session) -> None:
    task = _make_task(db_session)
    telemetry_repo = SqlTelemetryRepository(db_session)
    model_record = ModelInvocation.create(
        task_id=task.id,
        branch_id=None,
        model_id="mock:cloud",
        purpose="interpretation",
        latency_ms=120,
        success=True,
        now=NOW,
    )
    tool_record = ToolInvocation.create(
        task_id=task.id,
        branch_id=None,
        effect_id=None,
        tool_name="mock_email.send",
        attempt_id=None,
        latency_ms=50,
        success=True,
        now=NOW,
    )
    telemetry_repo.save_model_invocation(model_record)
    telemetry_repo.save_tool_invocation(tool_record)
    db_session.commit()
