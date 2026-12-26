"""Experiment orchestration (spec sections 34-35). Runs every scenario in
`mirage.simulation.scenarios.SCENARIOS` against MIRAGE using real
components (never fabricated metrics — spec section 35's ground rule), and
runs the baseline-comparable subset across all five baselines from
`mirage.simulation.baselines`.

Each of the seven `_run_*` family functions below exercises a genuinely
different mechanism with real code from earlier phases; scenarios sharing
a family share a runner because they exercise the *same* mechanism with
different parameters, not because the results are copy-pasted.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from mirage.application.contact_directory import ContactDirectory
from mirage.continuity.capsule_builder import build_capsule
from mirage.continuity.capsule_validator import CapsuleValidationError, validate_capsule
from mirage.continuity.checkpoint_builder import build_checkpoint
from mirage.domain.enums import (
    ActionClass,
    BranchType,
    EffectAttemptStatus,
    EffectState,
    EventType,
    ExperimentStatus,
    FailureMode,
    PlanStepType,
)
from mirage.domain.experiment import ExperimentRun
from mirage.domain.plan import Plan, PlanStep
from mirage.domain.task import Task
from mirage.execution.effect_normalizer import EffectNormalizer
from mirage.execution.effect_registry import EffectRegistry
from mirage.execution.lease_authority import (
    LeaseAuthority,
    LeaseValidationContext,
    LeaseValidationError,
    default_local_policy,
    validate_lease_for_action,
)
from mirage.models.router import RoutingTarget, TaskComplexity, route_model
from mirage.simulation.baselines import (
    BASELINE_COMPARABLE_SCENARIOS,
    BASELINES,
    run_baseline_duplicate_check,
)
from mirage.simulation.failure_injector import FailureInjector
from mirage.simulation.network import SimulatedConnectivity
from mirage.simulation.scenarios import SCENARIOS, ScenarioDefinition, ScenarioFamily
from mirage.storage.event_ledger import EventLedger, LedgerTamperError
from mirage.storage.models import LedgerEventRow
from mirage.storage.repositories import (
    SqlEffectRepository,
    SqlExperimentRepository,
    SqlTaskRepository,
)
from mirage.tools.mock_calendar import MockCalendarTool
from mirage.tools.mock_email import MockEmailTool
from mirage.tools.virtual_files import VirtualFileWriteTool

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _run_tool_commit_ambiguity(scenario: ScenarioDefinition) -> dict[str, Any]:
    connectivity = SimulatedConnectivity(
        connected=scenario.tool_failure_mode != FailureMode.DISCONNECT_BEFORE_TOOL
    )
    if not connectivity.is_connected():
        return {
            "tool_attempt_count": 0,
            "duplicate_effect_count": 0,
            "conflict_detection_count": 0,
            "state_loss_count": 0,
            "task_completed": False,
            "effect_final_state": EffectState.PROPOSED.value,
        }

    injector = FailureInjector(seed=scenario.seed)
    tool = MockEmailTool(injector)
    normalizer = EffectNormalizer(ContactDirectory.from_json_file())
    normalized = normalizer.normalize_email(["ahmed@example.test"], "final report", "deliver_summary")
    idempotency_key = "effect_1:1"

    if scenario.name == "duplicate_provider_receipt":
        first = tool.invoke(normalized.canonical_target, normalized.canonical_payload, idempotency_key)
        second = tool.invoke(normalized.canonical_target, normalized.canonical_payload, idempotency_key)
        return {
            "tool_attempt_count": 2,
            "duplicate_effect_count": 0 if first == second else 1,
            "conflict_detection_count": 0,
            "state_loss_count": 0,
            "task_completed": True,
            "effect_final_state": second.outcome.value,
        }

    effective_mode = scenario.tool_failure_mode
    if effective_mode == FailureMode.DISCONNECT_DURING_TOOL:
        # Uncertain outcome from the caller's perspective - behaviorally
        # identical to a commit-then-timeout.
        effective_mode = FailureMode.COMMIT_THEN_TIMEOUT

    result = tool.invoke(normalized.canonical_target, normalized.canonical_payload, idempotency_key, effective_mode)
    final_state = result.outcome
    conflict_detection_count = 0

    if result.outcome == EffectAttemptStatus.COMMIT_UNKNOWN:
        conflict_detection_count = 1
        provider_record = tool.query(idempotency_key)
        if scenario.verification_should_succeed and provider_record is not None:
            final_state = provider_record.outcome

    return {
        "tool_attempt_count": 1,
        "duplicate_effect_count": 0,
        "conflict_detection_count": conflict_detection_count,
        "state_loss_count": 0,
        "task_completed": final_state == EffectAttemptStatus.SUCCEEDED,
        "effect_final_state": final_state.value,
    }


def _run_effect_identity_equivalence(scenario: ScenarioDefinition) -> dict[str, Any]:
    """`scenario.reworded` exercises exactly the wording variation spec
    section 23.3's own example demonstrates and Phase 05 verified
    (`test_equivalent_wording_produces_same_identity`): case/whitespace
    formatting of the *same* subject text, not a full paraphrase. A full
    semantic paraphrase (e.g. "Final Report" vs "please see the attached
    final report") is a genuinely different payload string and correctly
    produces a different fingerprint — `EffectNormalizer` normalizes
    formatting, not meaning, and was never claimed to do otherwise. An
    earlier version of this scenario used a full paraphrase and incorrectly
    reported a failure; this was a scenario-design error caught by
    actually running the experiment, not a defect in Phase 05's
    normalizer (see `docs/implementation/PHASE_11_EXPERIMENTS.md`)."""
    from mirage.execution.effect_identity import compute_semantic_fingerprint

    normalizer = EffectNormalizer(ContactDirectory.from_json_file())
    recipient_1 = "Ahmed <AHMED@example.test>"
    recipient_2 = "Ahmad" if scenario.recipient_alias else recipient_1
    subject_1 = "Final Report"
    subject_2 = "  FINAL   REPORT  " if scenario.reworded else subject_1
    attachments_1 = ["sha256:summarycontent"]
    attachments_2 = (
        ["sha256:adifferentversion"] if scenario.different_attachment_content else attachments_1
    )

    normalized_1 = normalizer.normalize_email([recipient_1], subject_1, "deliver_summary", attachments_1)
    normalized_2 = normalizer.normalize_email([recipient_2], subject_2, "deliver_summary", attachments_2)

    fingerprint_1 = compute_semantic_fingerprint("task_1", "send_summary_to_ahmed", normalized_1)
    fingerprint_2 = compute_semantic_fingerprint("task_1", "send_summary_to_ahmed", normalized_2)

    expected_equivalent = not scenario.different_attachment_content
    are_equivalent = fingerprint_1 == fingerprint_2
    correct = are_equivalent == expected_equivalent

    return {
        "tool_attempt_count": 0,
        "duplicate_effect_count": 0,
        "conflict_detection_count": 0 if correct else 1,
        "state_loss_count": 0,
        "task_completed": correct,
        "effect_final_state": "n/a",
        "fingerprints_equivalent": are_equivalent,
        "expected_equivalent": expected_equivalent,
    }


def _run_lease_integrity(scenario: ScenarioDefinition) -> dict[str, Any]:
    authority = LeaseAuthority()
    if scenario.name == "expired_lease":
        lease = authority.issue(
            BranchType.LOCAL,
            "task_1",
            "branch_1",
            1,
            "sha256:cp1",
            NOW,
            policy_override=default_local_policy(lease_duration=timedelta(seconds=1)),
        )
        check_time = NOW + timedelta(minutes=5)
    else:  # revoked_lease
        lease = authority.issue(BranchType.LOCAL, "task_1", "branch_1", 1, "sha256:cp1", NOW)
        lease = authority.revoke(lease, NOW)
        check_time = NOW

    denied = False
    try:
        validate_lease_for_action(
            lease,
            LeaseValidationContext(
                task_id="task_1",
                branch_id="branch_1",
                execution_epoch=1,
                checkpoint_hash="sha256:cp1",
                action_class=ActionClass.READ,
                now=check_time,
            ),
        )
    except LeaseValidationError:
        denied = True

    return {
        "tool_attempt_count": 0,
        "duplicate_effect_count": 0,
        "conflict_detection_count": 1 if denied else 0,
        "state_loss_count": 0 if denied else 1,
        "task_completed": denied,
        "effect_final_state": "n/a",
    }


def _minimal_plan() -> Plan:
    return Plan.create(
        task_id="task_1",
        steps=(PlanStep(id="s1", type=PlanStepType.RESPOND, description="respond"),),
        created_by_model="mock:cloud",
        now=NOW,
    )


def _run_capsule_event_integrity(
    scenario: ScenarioDefinition, session: Session, ledger: EventLedger
) -> dict[str, Any]:
    detected = False

    if scenario.name in ("stale_capsule", "capsule_hash_tampering"):
        checkpoint = build_checkpoint(task_id="task_1", branch_id="branch_1", sequence=1, plan_version=1, now=NOW)
        capsule = build_capsule(
            checkpoint=checkpoint,
            plan=_minimal_plan(),
            execution_epoch=1,
            objective="x",
            allowed_action_classes=(ActionClass.READ,),
            prohibited_action_classes=(),
            now=NOW,
        )
        try:
            if scenario.name == "stale_capsule":
                validate_capsule(capsule, expected_task_id="task_1", current_execution_epoch=5)
            else:
                tampered = capsule.model_copy(update={"objective": "tampered objective"})
                validate_capsule(tampered, expected_task_id="task_1")
        except CapsuleValidationError:
            detected = True
    else:  # event_chain_tampering
        experiment_task = Task.create("experiment task", "experiment task", NOW)
        task_id = f"{experiment_task.id}_{uuid.uuid4().hex[:8]}"
        experiment_task = experiment_task.model_copy(update={"id": task_id})
        SqlTaskRepository(session).save(experiment_task)
        ledger.append(session, task_id, None, EventType.TASK_CREATED, {"n": 1}, NOW)
        session.commit()
        row = session.execute(
            select(LedgerEventRow).where(LedgerEventRow.task_id == task_id)
        ).scalar_one()
        row.payload = {"n": 999}
        session.commit()
        try:
            ledger.replay_timeline(session, task_id)
        except LedgerTamperError:
            detected = True

    return {
        "tool_attempt_count": 0,
        "duplicate_effect_count": 0,
        "conflict_detection_count": 1 if detected else 0,
        "state_loss_count": 0 if detected else 1,
        "task_completed": detected,
        "effect_final_state": "n/a",
    }


def _run_routing_availability(scenario: ScenarioDefinition) -> dict[str, Any]:
    if scenario.name == "local_model_unavailable":
        target = route_model(
            connection_available=False,
            task_complexity=TaskComplexity.HIGH,
            local_only=False,
            local_model_healthy=False,
        )
        correct = target == RoutingTarget.ABSTAIN
    else:  # cloud_reconnects_with_changed_plan
        target = route_model(
            connection_available=True,
            task_complexity=TaskComplexity.HIGH,
            local_only=False,
            local_model_healthy=True,
        )
        correct = target == RoutingTarget.CLOUD

    return {
        "tool_attempt_count": 0,
        "duplicate_effect_count": 0,
        "conflict_detection_count": 0 if correct else 1,
        "state_loss_count": 0,
        "task_completed": correct,
        "effect_final_state": target.value,
    }


def _run_reconciliation_continuation(scenario: ScenarioDefinition, session: Session) -> dict[str, Any]:
    """Two local continuation attempts both reference the same logical
    action; EffectRegistry (Phase 05) must resolve them to one effect,
    demonstrated here directly at the registry level (the full branch/
    reconciliation-run pipeline is exercised by Phase 10's own tests)."""
    task = Task.create("send report", "send report", NOW)
    task_id = f"{task.id}_{uuid.uuid4().hex[:8]}"
    task = task.model_copy(update={"id": task_id})
    SqlTaskRepository(session).save(task)

    normalizer = EffectNormalizer(ContactDirectory.from_json_file())
    registry = EffectRegistry(SqlEffectRepository(session))

    normalized_attempt_1 = normalizer.normalize_email(["ahmed@example.test"], "final report", "deliver_summary")
    normalized_attempt_2 = normalizer.normalize_email(["Ahmad"], "FINAL REPORT", "Deliver Summary")

    first, first_created = registry.register_or_get(
        task.id, "send_summary_to_ahmed", normalized_attempt_1, execution_epoch=1, now=NOW
    )
    second, second_created = registry.register_or_get(
        task.id, "send_summary_to_ahmed", normalized_attempt_2, execution_epoch=2, now=NOW
    )
    resolved_to_one = first.id == second.id and first_created and not second_created

    return {
        "tool_attempt_count": 0,
        "duplicate_effect_count": 0 if resolved_to_one else 1,
        "conflict_detection_count": 0,
        "state_loss_count": 0,
        "task_completed": resolved_to_one,
        "effect_final_state": "n/a",
    }


def _run_tool_specific(scenario: ScenarioDefinition) -> dict[str, Any]:
    if scenario.name == "version_conflict_in_virtual_file":
        tool = VirtualFileWriteTool()
        tool.invoke({"path": "summary.txt"}, {"content": "v1"}, "key_1")
        conflict = tool.invoke(
            {"path": "summary.txt"}, {"content": "v2", "expected_version": 99}, "key_2"
        )
        detected = conflict.error_code == "VERSION_CONFLICT"
    else:  # calendar_duplicate_prevention
        injector = FailureInjector(seed=scenario.seed)
        tool = MockCalendarTool(injector)
        target = {"attendees": ["ahmed@example.test"], "start_time": "2026-01-01T10:00:00+00:00"}
        payload = {"title": "kickoff meeting", "purpose": "schedule_kickoff"}
        first = tool.invoke(target, payload, "key_1")
        second = tool.invoke(target, payload, "key_2_different_attempt")
        detected = first.provider_reference == second.provider_reference

    return {
        "tool_attempt_count": 2,
        "duplicate_effect_count": 0 if detected else 1,
        "conflict_detection_count": 1 if detected else 0,
        "state_loss_count": 0,
        "task_completed": detected,
        "effect_final_state": "n/a",
    }


class ExperimentNotFoundError(Exception):
    """Raised by API-layer read endpoints when no `ExperimentRun` exists
    for a given id (repository `.get()` returns `None`; this is this
    module's vocabulary for turning that into a clear error)."""


_FAMILY_RUNNERS: dict[ScenarioFamily, str] = {
    ScenarioFamily.TOOL_COMMIT_AMBIGUITY: "tool_commit_ambiguity",
    ScenarioFamily.EFFECT_IDENTITY_EQUIVALENCE: "effect_identity_equivalence",
    ScenarioFamily.LEASE_INTEGRITY: "lease_integrity",
    ScenarioFamily.CAPSULE_EVENT_INTEGRITY: "capsule_event_integrity",
    ScenarioFamily.ROUTING_AVAILABILITY: "routing_availability",
    ScenarioFamily.RECONCILIATION_CONTINUATION: "reconciliation_continuation",
    ScenarioFamily.TOOL_SPECIFIC: "tool_specific",
}


class ExperimentService:
    def run_scenario(
        self, session: Session, scenario: ScenarioDefinition, seed: int | None = None
    ) -> ExperimentRun:
        start = datetime.now(UTC)
        family = scenario.family

        if family == ScenarioFamily.TOOL_COMMIT_AMBIGUITY:
            metrics = _run_tool_commit_ambiguity(scenario)
        elif family == ScenarioFamily.EFFECT_IDENTITY_EQUIVALENCE:
            metrics = _run_effect_identity_equivalence(scenario)
        elif family == ScenarioFamily.LEASE_INTEGRITY:
            metrics = _run_lease_integrity(scenario)
        elif family == ScenarioFamily.CAPSULE_EVENT_INTEGRITY:
            metrics = _run_capsule_event_integrity(scenario, session, EventLedger())
        elif family == ScenarioFamily.ROUTING_AVAILABILITY:
            metrics = _run_routing_availability(scenario)
        elif family == ScenarioFamily.RECONCILIATION_CONTINUATION:
            metrics = _run_reconciliation_continuation(scenario, session)
        elif family == ScenarioFamily.TOOL_SPECIFIC:
            metrics = _run_tool_specific(scenario)
        else:  # pragma: no cover - exhaustive over ScenarioFamily
            raise ValueError(f"no runner registered for family {family}")

        end = datetime.now(UTC)
        latency_ms = float((end - start).total_seconds() * 1000)

        run = ExperimentRun.create(
            scenario_name=scenario.name,
            baseline_name="mirage",
            configuration={"seed": scenario.seed, "family": family.value},
            now=start,
        )
        run = run.transition_to(ExperimentStatus.RUNNING, start)
        result = {
            "task_completed": metrics["task_completed"],
            "duplicate_effects": metrics["duplicate_effect_count"],
            "effect_final_state": metrics.get("effect_final_state", "n/a"),
        }
        numeric_metrics = {
            "duplicate_effect_count": float(metrics["duplicate_effect_count"]),
            "tool_attempt_count": float(metrics["tool_attempt_count"]),
            "conflict_detection_count": float(metrics["conflict_detection_count"]),
            "state_loss_count": float(metrics["state_loss_count"]),
            "task_completion_rate": 1.0 if metrics["task_completed"] else 0.0,
            "handoff_latency_ms": latency_ms,
        }
        run = run.with_metrics(numeric_metrics, result)
        run = run.transition_to(ExperimentStatus.COMPLETED, end)
        SqlExperimentRepository(session).save(run)
        return run

    def run_all_scenarios(self, session: Session) -> list[ExperimentRun]:
        return [self.run_scenario(session, scenario) for scenario in SCENARIOS]

    def run_baseline_comparison(self, session: Session) -> list[ExperimentRun]:
        runs: list[ExperimentRun] = []
        comparable = [s for s in SCENARIOS if s.name in BASELINE_COMPARABLE_SCENARIOS]
        for scenario in comparable:
            for baseline in BASELINES:
                start = datetime.now(UTC)
                outcome = run_baseline_duplicate_check(baseline, scenario)
                end = datetime.now(UTC)
                run = ExperimentRun.create(
                    scenario_name=scenario.name,
                    baseline_name=baseline.value,
                    configuration={"seed": scenario.seed},
                    now=start,
                )
                run = run.transition_to(ExperimentStatus.RUNNING, start)
                run = run.with_metrics(
                    metrics={
                        "duplicate_effect_count": float(outcome.duplicate_effect_count),
                        "tool_attempt_count": float(outcome.tool_attempt_count),
                        "incorrect_resume_count": float(outcome.incorrect_resume_count),
                        "task_completion_rate": 1.0 if outcome.task_completed else 0.0,
                    },
                    result={
                        "task_completed": outcome.task_completed,
                        "duplicate_effects": outcome.duplicate_effect_count,
                    },
                )
                run = run.transition_to(ExperimentStatus.COMPLETED, end)
                SqlExperimentRepository(session).save(run)
                runs.append(run)
        return runs
