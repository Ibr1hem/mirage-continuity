#!/usr/bin/env python
"""Run the primary demonstration scenario end to end and print a readable
transcript of every stage (spec section 5, section 50's recommended demo
command).

Usage:
    python scripts/run_demo.py --scenario commit-then-timeout-email

This exercises the exact mechanism `tests/scenarios/test_commit_then_
timeout_email.py` proves in the test suite — the same domain/execution/
continuity/reconciliation modules, not a separate demo-only code path.
Interpretation and planning are constructed directly (as that test does)
rather than through a live LLM call: the invention this script demonstrates
is the continuity mechanism, not interpretation quality, and a live model
call would add a real API-key/network dependency to `make demo` without
adding anything to what's being proven. Every value printed is read back
from real objects the mechanism produced — nothing here is hand-typed
narration of what "would" happen.
"""

from __future__ import annotations

import argparse
import io
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from mirage.application.contact_directory import ContactDirectory
from mirage.application.reconciliation_service import ReconciliationService
from mirage.continuity.checkpoint_builder import build_checkpoint
from mirage.continuity.handoff_controller import HandoffController
from mirage.domain.branch import ExecutionBranch
from mirage.domain.enums import (
    ActionClass,
    BranchType,
    EffectState,
    FailureMode,
    PlanStepType,
    ReconciliationStatus,
    TaskStatus,
)
from mirage.domain.plan import Plan, PlanStep
from mirage.domain.task import Task
from mirage.execution.effect_normalizer import EffectNormalizer
from mirage.execution.effect_registry import EffectRegistry
from mirage.execution.lease_authority import (
    LeaseAuthority,
    LeaseValidationContext,
    LeaseValidationError,
    validate_lease_for_action,
)
from mirage.execution.tool_gateway import BlindRetryError, ToolGateway
from mirage.simulation.failure_injector import FailureInjector
from mirage.storage.database import create_all_tables, create_sqlite_engine, make_session_factory
from mirage.storage.event_ledger import EventLedger
from mirage.storage.repositories import (
    SqlBranchRepository,
    SqlEffectRepository,
    SqlLeaseRepository,
    SqlTaskRepository,
)
from mirage.tools.mock_email import MockEmailTool

if isinstance(sys.stdout, io.TextIOWrapper):
    sys.stdout.reconfigure(encoding="utf-8")

NOW = datetime(2026, 1, 1, tzinfo=UTC)
SUPPORTED_SCENARIOS = ("commit-then-timeout-email",)


def _step(n: int, title: str) -> None:
    print(f"\n[{n:2d}] {title}")


def run_commit_then_timeout_email() -> None:
    tmpdir = tempfile.mkdtemp(prefix="mirage_demo_")
    engine = create_sqlite_engine(f"sqlite:///{Path(tmpdir) / 'demo.db'}")
    create_all_tables(engine)
    session = make_session_factory(engine)()

    user_message = "Prepare the final report and send it to Ahmed."
    _step(1, f"User request: {user_message!r}")
    task = Task.create(user_message, user_message, NOW)
    for status in (TaskStatus.INTERPRETING, TaskStatus.PLANNING, TaskStatus.RUNNING_CLOUD):
        task = task.transition_to(status, NOW)
    SqlTaskRepository(session).save(task)
    print(f"     task_id={task.id} status={task.status.value}")

    cloud_branch = ExecutionBranch.create(
        task_id=task.id, branch_type=BranchType.CLOUD, model_id="anthropic:claude-sonnet-5", now=NOW
    )
    SqlBranchRepository(session).save(cloud_branch)
    _step(2, f"Cloud execution branch created: {cloud_branch.id} (model={cloud_branch.model_id})")

    plan = Plan.create(
        task_id=task.id,
        steps=(
            PlanStep(id="step_1", type=PlanStepType.RETRIEVE, description="Read the latest report"),
            PlanStep(id="step_2", type=PlanStepType.GENERATE, description="Prepare a concise summary"),
            PlanStep(id="step_3", type=PlanStepType.CREATE_ARTIFACT, description="Save the summary"),
            PlanStep(
                id="step_4",
                type=PlanStepType.PROPOSE_EFFECT,
                description="Send the file to Ahmed",
                dependencies=("step_3",),
                action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
                logical_action_id="send_summary_to_ahmed",
            ),
            PlanStep(id="step_5", type=PlanStepType.RESPOND, description="Respond", dependencies=("step_4",)),
        ),
        created_by_model="anthropic:claude-sonnet-5",
        now=NOW,
    )
    _step(3, f"Plan generated: {len(plan.steps)} steps, ending in a PROPOSE_EFFECT for 'send_summary_to_ahmed'")

    normalizer = EffectNormalizer(ContactDirectory.from_json_file())
    normalized = normalizer.normalize_email(
        recipients=["Ahmed <AHMED@example.test>"],
        subject=" Final Report ",
        purpose="deliver_summary",
        attachment_hashes=["sha256:summarycontent"],
    )
    registry = EffectRegistry(SqlEffectRepository(session))
    effect, created = registry.register_or_get(
        task.id, "send_summary_to_ahmed", normalized, execution_epoch=1, now=NOW
    )
    _step(4, "Canonical semantic effect identity computed")
    print(f"     semantic_fingerprint={effect.semantic_fingerprint}")
    print(f"     newly registered: {created}")

    lease_authority = LeaseAuthority()
    cloud_lease = lease_authority.issue(
        BranchType.CLOUD, task.id, cloud_branch.id, execution_epoch=1, checkpoint_hash="sha256:cp1", now=NOW
    )
    SqlLeaseRepository(session).save(cloud_lease)
    _step(5, f"Cloud execution lease issued: allows {[a.value for a in cloud_lease.allowed_action_classes]}")

    email_tool = MockEmailTool(FailureInjector(seed=42))
    gateway = ToolGateway({"mock_email.send": email_tool})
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
    SqlEffectRepository(session).save_attempt(execution.attempt)
    _step(6, "Tool call attempted — network fails after the provider commits, before the ack arrives")
    print(f"     effect.state = {execution.effect.state.value}  (COMMIT_UNKNOWN, not FAILED — invariant 5)")
    assert execution.effect.state == EffectState.COMMIT_UNKNOWN

    checkpoint = build_checkpoint(
        task_id=task.id,
        branch_id=cloud_branch.id,
        sequence=1,
        plan_version=plan.version,
        now=NOW,
        completed_step_ids=("step_1", "step_2", "step_3"),
        active_step_id="step_4",
        verified_facts=("report_v2 exists", "summary.txt created"),
        uncertain_effect_ids=(execution.effect.id,),
    )
    handoff_controller = HandoffController(lease_authority)
    ledger = EventLedger()
    handoff = handoff_controller.handoff(
        session=session,
        ledger=ledger,
        task=task,
        cloud_branch=cloud_branch,
        checkpoint=checkpoint,
        plan=plan,
        objective=user_message,
        local_model_id="ollama:qwen3:4b",
        now=NOW,
    )
    _step(7, f"Semantic checkpoint + continuity capsule built, handed off to local branch {handoff.local_branch.id}")
    print(f"     capsule_hash={handoff.capsule.capsule_hash}")
    print(f"     uncertain_effects in capsule: {handoff.capsule.uncertain_effects}")

    _step(8, "Local model receives the rehydration payload (no chat history, only typed state)")
    print(f"     prohibited_action_classes for local lease: {[a.value for a in handoff.local_lease.prohibited_action_classes]}")
    assert ActionClass.SEND_EXTERNAL_MESSAGE in handoff.local_lease.prohibited_action_classes

    _step(9, "Local model is prevented from resending the email (two independent structural guarantees)")
    try:
        validate_lease_for_action(
            handoff.local_lease,
            LeaseValidationContext(
                task_id=task.id,
                branch_id=handoff.local_branch.id,
                execution_epoch=handoff.local_lease.execution_epoch,
                checkpoint_hash=handoff.local_lease.checkpoint_hash,
                action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
                tool_name="mock_email.send",
                now=NOW,
            ),
        )
        print("     UNEXPECTED: local lease allowed the send")
        sys.exit(1)
    except LeaseValidationError as exc:
        print(f"     (a) lease scope denies it: {exc}")

    try:
        gateway.execute(
            effect=execution.effect,
            lease=cloud_lease,
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            tool_name="mock_email.send",
            branch_id=handoff.local_branch.id,
            tool_target=normalized.canonical_target,
            tool_payload=normalized.canonical_payload,
            attempt_number=2,
            now=NOW,
        )
        print("     UNEXPECTED: blind retry succeeded")
        sys.exit(1)
    except BlindRetryError as exc:
        print(f"     (b) gateway refuses blind retry after uncertainty: {exc}")

    all_effects = SqlEffectRepository(session).list_for_task(task.id)
    _step(10, f"Duplicate effect count so far: {len(all_effects) - 1} (still exactly 1 CanonicalEffect)")
    assert len(all_effects) == 1

    _step(11, "Connectivity returns — reconnecting and reconciling cloud + local branches")
    local_checkpoint = build_checkpoint(
        task_id=task.id, branch_id=handoff.local_branch.id, sequence=1, plan_version=plan.version, now=NOW
    )
    report = ReconciliationService().reconcile(
        session=session,
        ledger=ledger,
        task_id=task.id,
        cloud_branch=handoff.cloud_branch,
        local_branch=handoff.local_branch,
        effects=[execution.effect],
        attempts=[execution.attempt],
        leases=[cloud_lease],
        action_class_by_effect={effect.id: ActionClass.SEND_EXTERNAL_MESSAGE},
        tool_name_by_effect={effect.id: "mock_email.send"},
        tools={"mock_email.send": email_tool},
        cloud_checkpoint=checkpoint,
        local_checkpoint=local_checkpoint,
        now=NOW,
    )
    verified_effect = SqlEffectRepository(session).get_effect(effect.id)
    assert verified_effect is not None

    _step(12, "Reconciliation result (spec section 5's expected outcome)")
    result = {
        "task_completed": report.status == ReconciliationStatus.COMPLETED,
        "email_deliveries": report.canonical_committed_effect_count,
        "duplicate_effects": report.duplicate_effect_count,
        "effect_final_state": verified_effect.state.value,
        "reconciliation_result": "CANONICALIZED" if report.resolution == "canonicalized" else report.resolution,
    }
    for key, value in result.items():
        print(f"     {key}: {value}")

    expected = {
        "task_completed": True,
        "email_deliveries": 1,
        "duplicate_effects": 0,
        "effect_final_state": "COMMITTED",
        "reconciliation_result": "CANONICALIZED",
    }
    if result != expected:
        print("\nFAILED: result does not match the expected outcome.")
        print(f"expected: {expected}")
        sys.exit(1)

    print("\nDemo completed successfully: one canonical committed effect, zero duplicates.")
    session.close()
    engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", default="commit-then-timeout-email", choices=SUPPORTED_SCENARIOS)
    args = parser.parse_args()

    print(f"MIRAGE demo — scenario: {args.scenario}")
    if args.scenario == "commit-then-timeout-email":
        run_commit_then_timeout_email()
    return 0


if __name__ == "__main__":
    sys.exit(main())
