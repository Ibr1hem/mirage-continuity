"""Replay tests: reconstructing a task's history purely from its append-
only event ledger (spec sections 9.10, 18, 41). Complements
`tests/adversarial/test_ledger_tampering.py` (which proves replay *rejects*
a tampered chain) by proving replay correctly *reconstructs* an honest
one — the causal order, the hash chain, and reproducibility of the read
itself.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from mirage.application.reconciliation_service import ReconciliationService
from mirage.continuity.checkpoint_builder import build_checkpoint
from mirage.continuity.handoff_controller import HandoffController
from mirage.domain.branch import ExecutionBranch
from mirage.domain.enums import ActionClass, BranchType, EventType, FailureMode, PlanStepType
from mirage.domain.plan import Plan, PlanStep
from mirage.domain.task import Task
from mirage.execution.effect_normalizer import EffectNormalizer
from mirage.execution.effect_registry import EffectRegistry
from mirage.execution.lease_authority import LeaseAuthority
from mirage.execution.tool_gateway import ToolGateway
from mirage.security.integrity import content_hash
from mirage.simulation.failure_injector import FailureInjector
from mirage.storage.event_ledger import EventLedger
from mirage.storage.repositories import (
    SqlBranchRepository,
    SqlEffectRepository,
    SqlLeaseRepository,
    SqlTaskRepository,
)
from mirage.tools.mock_email import MockEmailTool

pytestmark = pytest.mark.replay

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _run_commit_then_timeout_and_reconcile(db_session, ledger: EventLedger, task_id_suffix: str):
    """Reuses the exact mechanism `tests/scenarios/test_commit_then_timeout_email.py`
    proves end to end (Phases 06-10), only to produce a real, honest event
    ledger to replay - this file is not re-testing the mechanism itself."""
    from mirage.application.contact_directory import ContactDirectory

    task = Task.create(f"send report {task_id_suffix}", f"send report {task_id_suffix}", NOW)
    SqlTaskRepository(db_session).save(task)
    cloud_branch = ExecutionBranch.create(
        task_id=task.id, branch_type=BranchType.CLOUD, model_id="anthropic:claude-sonnet-5", now=NOW
    )
    SqlBranchRepository(db_session).save(cloud_branch)

    plan = Plan.create(
        task_id=task.id,
        steps=(
            PlanStep(
                id="step_1",
                type=PlanStepType.PROPOSE_EFFECT,
                description="Send the report",
                action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
                logical_action_id="send_report",
            ),
            PlanStep(id="step_2", type=PlanStepType.RESPOND, description="Respond", dependencies=("step_1",)),
        ),
        created_by_model="anthropic:claude-sonnet-5",
        now=NOW,
    )

    normalizer = EffectNormalizer(ContactDirectory.from_json_file())
    normalized = normalizer.normalize_email(["ahmed@example.test"], "report", "deliver")
    registry = EffectRegistry(SqlEffectRepository(db_session))
    effect, _ = registry.register_or_get(task.id, "send_report", normalized, execution_epoch=1, now=NOW)

    lease_authority = LeaseAuthority()
    cloud_lease = lease_authority.issue(
        BranchType.CLOUD, task.id, cloud_branch.id, execution_epoch=1, checkpoint_hash="sha256:cp1", now=NOW
    )
    SqlLeaseRepository(db_session).save(cloud_lease)
    tool = MockEmailTool(FailureInjector(seed=7))
    gateway = ToolGateway({"mock_email.send": tool})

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
    SqlEffectRepository(db_session).save_attempt(execution.attempt)

    checkpoint = build_checkpoint(
        task_id=task.id,
        branch_id=cloud_branch.id,
        sequence=1,
        plan_version=plan.version,
        now=NOW,
        uncertain_effect_ids=(execution.effect.id,),
    )

    handoff = HandoffController(lease_authority).handoff(
        session=db_session,
        ledger=ledger,
        task=task,
        cloud_branch=cloud_branch,
        checkpoint=checkpoint,
        plan=plan,
        objective="send report",
        local_model_id="ollama:qwen3:4b",
        now=NOW,
    )

    local_checkpoint = build_checkpoint(
        task_id=task.id, branch_id=handoff.local_branch.id, sequence=1, plan_version=plan.version, now=NOW
    )
    report = ReconciliationService().reconcile(
        session=db_session,
        ledger=ledger,
        task_id=task.id,
        cloud_branch=handoff.cloud_branch,
        local_branch=handoff.local_branch,
        effects=[execution.effect],
        attempts=[execution.attempt],
        leases=[cloud_lease],
        action_class_by_effect={effect.id: ActionClass.SEND_EXTERNAL_MESSAGE},
        tool_name_by_effect={effect.id: "mock_email.send"},
        tools={"mock_email.send": tool},
        cloud_checkpoint=checkpoint,
        local_checkpoint=local_checkpoint,
        now=NOW,
    )
    return task, report


def test_replay_reconstructs_the_causal_order_of_a_real_handoff_and_reconciliation(db_session) -> None:
    ledger = EventLedger()
    task, report = _run_commit_then_timeout_and_reconcile(db_session, ledger, "a")

    events = ledger.replay_timeline(db_session, task.id)  # must not raise

    event_types = [e.event_type for e in events]
    assert event_types == [
        EventType.HANDOFF_STARTED,
        EventType.BRANCH_PAUSED,
        EventType.CAPSULE_CREATED,
        EventType.CAPSULE_VALIDATED,
        EventType.BRANCH_CREATED,
        EventType.LEASE_ISSUED,
        EventType.HANDOFF_COMPLETED,
        EventType.RECONCILIATION_STARTED,
        EventType.RECONCILIATION_COMPLETED,
    ]
    # No CONFLICT_DETECTED events at all for a clean run - the absence is
    # itself part of what "replay reconstructs the real history" means here.
    assert EventType.CONFLICT_DETECTED not in event_types


def test_replayed_sequence_numbers_are_contiguous_starting_at_one(db_session) -> None:
    ledger = EventLedger()
    task, _ = _run_commit_then_timeout_and_reconcile(db_session, ledger, "b")

    events = ledger.replay_timeline(db_session, task.id)
    assert [e.sequence for e in events] == list(range(1, len(events) + 1))


def test_every_replayed_event_payload_hash_matches_a_fresh_recomputation(db_session) -> None:
    """Replay doesn't just trust the stored `payload_hash` column blindly -
    `verify_chain` recomputes it from the payload itself (see
    mirage.storage.event_ledger.verify_chain). This test checks that
    property directly against every event this run actually produced."""
    ledger = EventLedger()
    task, _ = _run_commit_then_timeout_and_reconcile(db_session, ledger, "c")

    events = ledger.replay_timeline(db_session, task.id)
    assert len(events) > 0
    for event in events:
        assert content_hash(event.payload) == event.payload_hash


def test_replay_is_a_pure_read_and_reproducible(db_session) -> None:
    ledger = EventLedger()
    task, _ = _run_commit_then_timeout_and_reconcile(db_session, ledger, "d")

    first_read = ledger.replay_timeline(db_session, task.id)
    second_read = ledger.replay_timeline(db_session, task.id)
    assert first_read == second_read


def test_replay_of_a_task_with_no_recorded_events_is_empty(db_session) -> None:
    task = Task.create("no events happen for this task", "no events happen for this task", NOW)
    SqlTaskRepository(db_session).save(task)

    events = EventLedger().replay_timeline(db_session, task.id)
    assert events == []
