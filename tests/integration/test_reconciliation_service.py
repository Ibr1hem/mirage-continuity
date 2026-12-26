"""Full reconciliation pipeline tests (spec section 31)."""

from __future__ import annotations

from datetime import UTC, datetime

from mirage.application.contact_directory import ContactDirectory
from mirage.application.reconciliation_service import ReconciliationService
from mirage.continuity.checkpoint_builder import build_checkpoint
from mirage.domain.branch import ExecutionBranch
from mirage.domain.enums import (
    ActionClass,
    BranchStatus,
    BranchType,
    EffectState,
    FailureMode,
    ReconciliationStatus,
)
from mirage.domain.task import Task
from mirage.execution.effect_normalizer import EffectNormalizer
from mirage.execution.effect_registry import EffectRegistry
from mirage.execution.lease_authority import LeaseAuthority
from mirage.execution.tool_gateway import ToolGateway
from mirage.simulation.failure_injector import FailureInjector
from mirage.storage.event_ledger import EventLedger
from mirage.storage.models import LedgerEventRow
from mirage.storage.repositories import (
    SqlBranchRepository,
    SqlEffectRepository,
    SqlTaskRepository,
)
from mirage.tools.mock_email import MockEmailTool

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _setup(db_session):
    task = Task.create("send report to ahmed", "send report to ahmed", NOW)
    SqlTaskRepository(db_session).save(task)

    branch_repo = SqlBranchRepository(db_session)
    cloud_branch = ExecutionBranch.create(
        task_id=task.id, branch_type=BranchType.CLOUD, model_id="mock:cloud", now=NOW
    )
    cloud_branch = cloud_branch.transition_to(BranchStatus.PAUSED, NOW)
    branch_repo.save(cloud_branch)
    local_branch = ExecutionBranch.create(
        task_id=task.id,
        branch_type=BranchType.LOCAL,
        model_id="ollama:qwen3:4b",
        now=NOW,
        parent_branch_id=cloud_branch.id,
        execution_epoch=2,
    )
    branch_repo.save(local_branch)

    return task, cloud_branch, local_branch


def test_reconciliation_resolves_commit_unknown_and_completes(db_session) -> None:
    task, cloud_branch, local_branch = _setup(db_session)
    normalizer = EffectNormalizer(ContactDirectory.from_json_file())
    normalized = normalizer.normalize_email(["ahmed@example.test"], "final report", "deliver_summary")

    registry = EffectRegistry(SqlEffectRepository(db_session))
    effect, _ = registry.register_or_get(task.id, "send_summary_to_ahmed", normalized, 1, NOW)

    lease_authority = LeaseAuthority()
    cloud_lease = lease_authority.issue(
        BranchType.CLOUD, task.id, cloud_branch.id, execution_epoch=1, checkpoint_hash="sha256:cp1", now=NOW
    )
    email_tool = MockEmailTool(FailureInjector(seed=1))
    gateway = ToolGateway({"mock_email.send": email_tool})
    from mirage.storage.repositories import SqlLeaseRepository

    SqlLeaseRepository(db_session).save(cloud_lease)

    execution = gateway.execute(
        effect=effect,
        lease=cloud_lease,
        action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
        tool_name="mock_email.send",
        branch_id=cloud_branch.id,
        tool_target=normalized.canonical_target,
        tool_payload=normalized.canonical_payload,
        attempt_number=1,
        now=NOW,
        failure_mode=FailureMode.COMMIT_THEN_TIMEOUT,
    )
    assert execution.effect.state == EffectState.COMMIT_UNKNOWN
    SqlEffectRepository(db_session).save_attempt(execution.attempt)

    cloud_checkpoint = build_checkpoint(
        task_id=task.id, branch_id=cloud_branch.id, sequence=1, plan_version=1, now=NOW,
        uncertain_effect_ids=(effect.id,),
    )
    local_checkpoint = build_checkpoint(
        task_id=task.id, branch_id=local_branch.id, sequence=1, plan_version=1, now=NOW,
    )

    service = ReconciliationService()
    ledger = EventLedger()
    report = service.reconcile(
        session=db_session,
        ledger=ledger,
        task_id=task.id,
        cloud_branch=cloud_branch,
        local_branch=local_branch,
        effects=[execution.effect],
        attempts=[execution.attempt],
        leases=[cloud_lease],
        action_class_by_effect={effect.id: ActionClass.SEND_EXTERNAL_MESSAGE},
        tool_name_by_effect={effect.id: "mock_email.send"},
        tools={"mock_email.send": email_tool},
        cloud_checkpoint=cloud_checkpoint,
        local_checkpoint=local_checkpoint,
        now=NOW,
    )

    assert report.status == ReconciliationStatus.COMPLETED
    assert report.canonical_branch_id is not None
    assert report.duplicate_effect_count == 0
    assert report.canonical_committed_effect_count == 1

    cloud_reloaded = SqlBranchRepository(db_session).get(cloud_branch.id)
    local_reloaded = SqlBranchRepository(db_session).get(local_branch.id)
    assert cloud_reloaded is not None and cloud_reloaded.status == BranchStatus.CLOSED
    assert local_reloaded is not None and local_reloaded.status == BranchStatus.CLOSED


def test_reconciliation_requires_manual_review_for_conflicting_committed_effects(db_session) -> None:
    task, cloud_branch, local_branch = _setup(db_session)
    normalizer = EffectNormalizer(ContactDirectory.from_json_file())

    registry = EffectRegistry(SqlEffectRepository(db_session))
    cloud_normalized = normalizer.normalize_email(["ahmed@example.test"], "x", "p")
    cloud_effect, _ = registry.register_or_get(task.id, "send_x", cloud_normalized, 1, NOW)

    # A genuinely different (different recipient => different fingerprint)
    # committed effect for the *same logical action* - both branches
    # thought they were doing "send_x" but ended up sending to different
    # people.
    local_normalized = normalizer.normalize_email(["sara@example.test"], "x", "p")
    local_effect = cloud_effect.model_copy(
        update={
            "id": "effect_local_conflict",
            "semantic_fingerprint": "SEND_EMAIL:different_recipient",
            "canonical_target": local_normalized.canonical_target,
        }
    )
    SqlEffectRepository(db_session).save_effect(local_effect)

    for target in (EffectState.NORMALIZED, EffectState.AUTHORIZED, EffectState.COMMITTING, EffectState.COMMITTED):
        cloud_effect = cloud_effect.transition_to(target, NOW)
        local_effect = local_effect.transition_to(target, NOW)
    SqlEffectRepository(db_session).save_effect(cloud_effect)
    SqlEffectRepository(db_session).save_effect(local_effect)

    checkpoint = build_checkpoint(
        task_id=task.id, branch_id=cloud_branch.id, sequence=1, plan_version=1, now=NOW
    )
    local_checkpoint = build_checkpoint(
        task_id=task.id, branch_id=local_branch.id, sequence=1, plan_version=1, now=NOW
    )

    service = ReconciliationService()
    ledger = EventLedger()
    report = service.reconcile(
        session=db_session,
        ledger=ledger,
        task_id=task.id,
        cloud_branch=cloud_branch,
        local_branch=local_branch,
        effects=[cloud_effect, local_effect],
        attempts=[],
        leases=[],
        action_class_by_effect={},
        tool_name_by_effect={},
        tools={},
        cloud_checkpoint=checkpoint,
        local_checkpoint=local_checkpoint,
        now=NOW,
    )

    assert report.status == ReconciliationStatus.MANUAL_REVIEW_REQUIRED
    assert report.canonical_branch_id is None
    assert report.conflict_detection_count >= 1


def test_reconciliation_fails_on_tampered_event_chain(db_session) -> None:
    task, cloud_branch, local_branch = _setup(db_session)
    ledger = EventLedger()
    from mirage.domain.enums import EventType

    ledger.append(db_session, task.id, None, EventType.TASK_CREATED, {"n": 1}, NOW)
    db_session.commit()

    row = db_session.get(LedgerEventRow, ledger.timeline(db_session, task.id)[0].id)
    row.payload = {"n": 999}
    db_session.commit()

    checkpoint = build_checkpoint(
        task_id=task.id, branch_id=cloud_branch.id, sequence=1, plan_version=1, now=NOW
    )
    service = ReconciliationService()
    report = service.reconcile(
        session=db_session,
        ledger=ledger,
        task_id=task.id,
        cloud_branch=cloud_branch,
        local_branch=local_branch,
        effects=[],
        attempts=[],
        leases=[],
        action_class_by_effect={},
        tool_name_by_effect={},
        tools={},
        cloud_checkpoint=checkpoint,
        local_checkpoint=checkpoint,
        now=NOW,
    )
    assert report.status == ReconciliationStatus.FAILED


def test_reconciliation_is_deterministic_across_runs(db_session) -> None:
    """Same inputs -> same conflict classification and same final
    counts, run twice independently."""
    task, cloud_branch, local_branch = _setup(db_session)
    normalizer = EffectNormalizer(ContactDirectory.from_json_file())
    normalized = normalizer.normalize_email(["ahmed@example.test"], "x", "p")

    def _run_once(effect_id: str):
        effect = SqlEffectRepository(db_session).get_effect(effect_id)
        assert effect is not None
        checkpoint = build_checkpoint(
            task_id=task.id, branch_id=cloud_branch.id, sequence=1, plan_version=1, now=NOW
        )
        service = ReconciliationService()
        ledger = EventLedger()
        return service.reconcile(
            session=db_session,
            ledger=ledger,
            task_id=task.id,
            cloud_branch=cloud_branch,
            local_branch=local_branch,
            effects=[effect],
            attempts=[],
            leases=[],
            action_class_by_effect={},
            tool_name_by_effect={},
            tools={},
            cloud_checkpoint=checkpoint,
            local_checkpoint=checkpoint,
            now=NOW,
        )

    registry = EffectRegistry(SqlEffectRepository(db_session))
    effect, _ = registry.register_or_get(task.id, "send_x", normalized, 1, NOW)
    for target in (EffectState.NORMALIZED, EffectState.AUTHORIZED, EffectState.COMMITTING, EffectState.COMMITTED):
        effect = effect.transition_to(target, NOW)
    SqlEffectRepository(db_session).save_effect(effect)

    first = _run_once(effect.id)
    second = _run_once(effect.id)

    assert first.status == second.status == ReconciliationStatus.COMPLETED
    assert first.duplicate_effect_count == second.duplicate_effect_count
    assert first.canonical_committed_effect_count == second.canonical_committed_effect_count
    assert len(first.conflicts) == len(second.conflicts)
