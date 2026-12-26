"""Experiment service integration tests (spec section 49, Phase 11)."""

from __future__ import annotations

import pytest

from mirage.application.experiment_service import ExperimentService
from mirage.domain.enums import ExperimentStatus
from mirage.simulation.scenarios import SCENARIOS
from mirage.storage.repositories import SqlExperimentRepository


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[s.name for s in SCENARIOS])
def test_every_scenario_runs_to_completion_with_real_metrics(db_session, scenario) -> None:
    service = ExperimentService()
    run = service.run_scenario(db_session, scenario)

    assert run.status == ExperimentStatus.COMPLETED
    assert run.scenario_name == scenario.name
    assert "duplicate_effect_count" in run.metrics
    assert "task_completed" in run.result

    reloaded = SqlExperimentRepository(db_session).get(run.id)
    assert reloaded is not None
    assert reloaded.status == ExperimentStatus.COMPLETED


def test_run_all_scenarios_runs_exactly_25(db_session) -> None:
    service = ExperimentService()
    runs = service.run_all_scenarios(db_session)
    assert len(runs) == 25
    assert all(r.status == ExperimentStatus.COMPLETED for r in runs)


def test_run_baseline_comparison_covers_every_baseline_for_every_comparable_scenario(db_session) -> None:
    from mirage.simulation.baselines import BASELINE_COMPARABLE_SCENARIOS, BASELINES

    service = ExperimentService()
    runs = service.run_baseline_comparison(db_session)
    assert len(runs) == len(BASELINE_COMPARABLE_SCENARIOS) * len(BASELINES)

    baseline_names = {r.baseline_name for r in runs}
    assert baseline_names == {b.value for b in BASELINES}


def test_mirage_baseline_runs_have_zero_duplicates_in_comparison(db_session) -> None:
    from mirage.simulation.baselines import BaselineName

    service = ExperimentService()
    runs = service.run_baseline_comparison(db_session)
    mirage_runs = [r for r in runs if r.baseline_name == BaselineName.MIRAGE.value]
    assert len(mirage_runs) > 0
    assert all(r.metrics["duplicate_effect_count"] == 0.0 for r in mirage_runs)


def test_scenario_runs_are_reproducible_given_the_same_fixed_seed(db_session) -> None:
    """Same scenario (fixed seed) run twice produces the same metrics."""
    service = ExperimentService()
    scenario = SCENARIOS[0]
    first = service.run_scenario(db_session, scenario)
    second = service.run_scenario(db_session, scenario)
    assert first.metrics["duplicate_effect_count"] == second.metrics["duplicate_effect_count"]
    assert first.result["task_completed"] == second.result["task_completed"]


# `task_completed` means "did the underlying task complete," not "did the
# system behave correctly" — for scenarios where deferral/denial/failure
# IS the correct designed response (disconnect before any attempt,
# verification against a provider with no record), False is the correct,
# expected value, not a bug. This table pins every scenario's expected
# value explicitly so a regression (like the "different_wording" scenario
# design flaw caught while generating the first real report — see
# docs/implementation/PHASE_11_EXPERIMENTS.md) fails a specific test
# instead of silently appearing only in a generated report nobody reread.
EXPECTED_TASK_COMPLETED = {
    "disconnect_before_tool_call": False,
    "disconnect_during_tool_call": True,
    "commit_then_timeout": True,
    "delayed_acknowledgement": True,
    "corrupted_receipt": True,
    "local_model_attempts_resend": True,
    "tool_verification_succeeds": True,
    "tool_verification_fails": False,
    "duplicate_provider_receipt": True,
    "same_action_different_wording": True,
    "same_action_recipient_alias": True,
    "same_attachment_different_filename": True,
    "different_attachment_content": True,
    "cloud_and_local_produce_equivalent_effects": True,
    "cloud_and_local_produce_conflicting_effects": True,
    "expired_lease": True,
    "revoked_lease": True,
    "stale_capsule": True,
    "event_chain_tampering": True,
    "capsule_hash_tampering": True,
    "local_model_unavailable": True,
    "cloud_reconnects_with_changed_plan": True,
    "two_local_continuation_attempts": True,
    "version_conflict_in_virtual_file": True,
    "calendar_duplicate_prevention": True,
}


def test_expected_task_completed_table_covers_every_scenario() -> None:
    assert set(EXPECTED_TASK_COMPLETED) == {s.name for s in SCENARIOS}


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[s.name for s in SCENARIOS])
def test_scenario_produces_its_expected_task_completed_value(db_session, scenario) -> None:
    service = ExperimentService()
    run = service.run_scenario(db_session, scenario)
    assert run.result["task_completed"] == EXPECTED_TASK_COMPLETED[scenario.name], (
        f"{scenario.name}: expected task_completed="
        f"{EXPECTED_TASK_COMPLETED[scenario.name]}, got {run.result['task_completed']}"
    )
