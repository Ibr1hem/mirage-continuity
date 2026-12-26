"""The primary demonstration scenario (spec section 5): commit-then-
timeout email, cloud through local handoff, reconnection, and
reconciliation into one canonical result — all 20 scenario steps.

This test exists specifically as patent evidence: it's the single test
that most directly demonstrates the invention nucleus working end to end.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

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
from mirage.storage.event_ledger import EventLedger
from mirage.storage.repositories import (
    SqlBranchRepository,
    SqlEffectRepository,
    SqlLeaseRepository,
    SqlTaskRepository,
)
from mirage.tools.mock_email import MockEmailTool

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_commit_then_timeout_email_cloud_to_local_handoff(db_session) -> None:
    # --- Setup: task, cloud branch, plan (steps 1-3 of the scenario:
    # interpret, create report, propose the send) ---
    task = Task.create(
        "Prepare the final report and send it to Ahmed.",
        "Prepare the final report and send it to Ahmed.",
        NOW,
    )
    for status in (TaskStatus.INTERPRETING, TaskStatus.PLANNING, TaskStatus.RUNNING_CLOUD):
        task = task.transition_to(status, NOW)
    SqlTaskRepository(db_session).save(task)

    cloud_branch = ExecutionBranch.create(
        task_id=task.id, branch_type=BranchType.CLOUD, model_id="anthropic:claude-sonnet-5", now=NOW
    )
    SqlBranchRepository(db_session).save(cloud_branch)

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

    # --- Steps 4-6: MIRAGE normalizes the action and creates a canonical
    # effect identity ---
    normalizer = EffectNormalizer(ContactDirectory.from_json_file())
    normalized = normalizer.normalize_email(
        recipients=["Ahmed <AHMED@example.test>"],
        subject=" Final Report ",
        purpose="deliver_summary",
        attachment_hashes=["sha256:summarycontent"],
    )
    registry = EffectRegistry(SqlEffectRepository(db_session))
    effect, created = registry.register_or_get(
        task.id, "send_summary_to_ahmed", normalized, execution_epoch=1, now=NOW
    )
    assert created is True

    # --- Step 6-7: cloud lease issued, mock email provider commits the
    # email ---
    lease_authority = LeaseAuthority()
    cloud_lease = lease_authority.issue(
        BranchType.CLOUD, task.id, cloud_branch.id, execution_epoch=1, checkpoint_hash="sha256:cp1", now=NOW
    )
    SqlLeaseRepository(db_session).save(cloud_lease)
    email_tool = MockEmailTool(FailureInjector(seed=42))
    gateway = ToolGateway({"mock_email.send": email_tool})

    # --- Step 8: network failure occurs before acknowledgement reaches
    # MIRAGE - COMMIT_THEN_TIMEOUT ---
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

    # --- Step 8: effect state becomes COMMIT_UNKNOWN ---
    assert execution.effect.state == EffectState.COMMIT_UNKNOWN

    # --- Step 9: cloud branch pauses (part of handoff, below) ---
    # --- Steps 10-11: MIRAGE generates a semantic checkpoint and a
    # continuity capsule ---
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
        session=db_session,
        ledger=ledger,
        task=task,
        cloud_branch=cloud_branch,
        checkpoint=checkpoint,
        plan=plan,
        objective="Prepare the final report and send it to Ahmed.",
        local_model_id="ollama:qwen3:4b",
        now=NOW,
        committed_effects=(),
    )

    # --- Step 12: local model resumes from the capsule ---
    assert handoff.local_branch.branch_type == BranchType.LOCAL
    assert handoff.capsule.uncertain_effects == (execution.effect.id,)

    # --- Step 13: local model recognizes the pending email action via its
    # rehydration payload ---
    assert execution.effect.id in handoff.rehydration.uncertain_effects
    assert ActionClass.SEND_EXTERNAL_MESSAGE in handoff.rehydration.prohibited_action_classes

    # --- Step 14: local model is prevented from resending the email — two
    # independent, structural guarantees, not just a convention ---

    # (a) The local lease's scope itself denies SEND_EXTERNAL_MESSAGE
    # outright, before any tool is even considered.
    with pytest.raises(LeaseValidationError, match="prohibited"):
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

    # (b) Even setting the lease scope aside, the effect is COMMIT_UNKNOWN,
    # so the gateway refuses blind retry structurally.
    with pytest.raises(BlindRetryError):
        gateway.execute(
            effect=execution.effect,
            lease=cloud_lease,  # even with the (unrestricted) cloud lease
            action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
            tool_name="mock_email.send",
            branch_id=handoff.local_branch.id,
            tool_target=normalized.canonical_target,
            tool_payload=normalized.canonical_payload,
            attempt_number=2,
            now=NOW,
        )

    # Duplicate effect count remains zero throughout — no second
    # CanonicalEffect was ever created for this logical action.
    all_effects = SqlEffectRepository(db_session).list_for_task(task.id)
    assert len(all_effects) == 1

    # --- Step 15: connectivity returns ---
    # --- Steps 16-17: MIRAGE verifies the mock provider destination; the
    # original email is confirmed as committed ---
    local_checkpoint = build_checkpoint(
        task_id=task.id,
        branch_id=handoff.local_branch.id,
        sequence=1,
        plan_version=plan.version,
        now=NOW,
    )
    reconciliation_service = ReconciliationService()
    report = reconciliation_service.reconcile(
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
        tools={"mock_email.send": email_tool},
        cloud_checkpoint=checkpoint,
        local_checkpoint=local_checkpoint,
        now=NOW,
    )

    # --- Step 18: cloud and local branches are reconciled ---
    # --- Step 19: one canonical history is produced ---
    assert report.status == ReconciliationStatus.COMPLETED
    assert report.canonical_branch_id is not None

    verified_effect = SqlEffectRepository(db_session).get_effect(effect.id)
    assert verified_effect is not None
    assert verified_effect.state == EffectState.COMMITTED

    # --- Step 20: duplicate effect count remains zero — the expected
    # result from spec section 5, produced by real runs, not asserted by
    # fiat ---
    scenario_result = {
        "task_completed": report.status == ReconciliationStatus.COMPLETED,
        "email_deliveries": report.canonical_committed_effect_count,
        "duplicate_effects": report.duplicate_effect_count,
        "effect_final_state": verified_effect.state.value,
        "reconciliation_result": "CANONICALIZED" if report.resolution == "canonicalized" else report.resolution,
    }
    assert scenario_result == {
        "task_completed": True,
        "email_deliveries": 1,
        "duplicate_effects": 0,
        "effect_final_state": "COMMITTED",
        "reconciliation_result": "CANONICALIZED",
    }
