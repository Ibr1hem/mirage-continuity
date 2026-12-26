from datetime import UTC, datetime

from mirage.application.experiment_report import (
    build_json_report,
    build_markdown_report,
    build_summary,
)
from mirage.domain.enums import ExperimentStatus
from mirage.domain.experiment import ExperimentRun

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _run(scenario_name: str, baseline_name: str, duplicate_count: float, completed: bool) -> ExperimentRun:
    run = ExperimentRun.create(scenario_name, baseline_name, {"seed": 1}, NOW)
    run = run.transition_to(ExperimentStatus.RUNNING, NOW)
    run = run.with_metrics(
        {"duplicate_effect_count": duplicate_count, "conflict_detection_count": 0.0},
        {"task_completed": completed},
    )
    return run.transition_to(ExperimentStatus.COMPLETED, NOW)


def test_build_summary_computes_completion_rate_and_duplicate_total() -> None:
    runs = [
        _run("scenario_a", "mirage", 0.0, True),
        _run("scenario_b", "mirage", 1.0, False),
    ]
    summary = build_summary(runs, [])
    assert summary["scenario_count"] == 2
    assert summary["scenario_completion_rate"] == 0.5
    assert summary["scenario_duplicate_effect_total"] == 1


def test_build_summary_computes_baseline_duplicate_rates() -> None:
    baseline_runs = [
        _run("commit_then_timeout", "mirage", 0.0, True),
        _run("commit_then_timeout", "chat_history_transfer", 1.0, True),
    ]
    summary = build_summary([], baseline_runs)
    assert summary["baseline_duplicate_rates"]["mirage"] == 0.0
    assert summary["baseline_duplicate_rates"]["chat_history_transfer"] == 1.0


def test_build_json_report_contains_all_sections() -> None:
    scenario_runs = [_run("scenario_a", "mirage", 0.0, True)]
    baseline_runs = [_run("commit_then_timeout", "mirage", 0.0, True)]
    report = build_json_report(scenario_runs, baseline_runs)
    assert "scenario_runs" in report
    assert "baseline_comparison" in report
    assert "summary" in report
    assert report["scenario_runs"][0]["scenario_name"] == "scenario_a"


def test_build_markdown_report_is_nonempty_and_mentions_scenarios() -> None:
    scenario_runs = [_run("scenario_a", "mirage", 0.0, True)]
    markdown = build_markdown_report(scenario_runs, [])
    assert "scenario_a" in markdown
    assert "MIRAGE Experiment Report" in markdown


def test_empty_runs_do_not_crash_report_generation() -> None:
    report = build_json_report([], [])
    assert report["summary"]["scenario_count"] == 0
    assert report["summary"]["scenario_completion_rate"] == 0.0
    markdown = build_markdown_report([], [])
    assert "MIRAGE Experiment Report" in markdown
