"""Experiment report generation (spec section 49, Phase 11: "JSON report",
"Markdown report"). Renders only from real `ExperimentRun` data — never
fabricates a number (spec section 35's ground rule).
"""

from __future__ import annotations

from typing import Any

from mirage.domain.experiment import ExperimentRun


def build_json_report(scenario_runs: list[ExperimentRun], baseline_runs: list[ExperimentRun]) -> dict[str, Any]:
    return {
        "scenario_runs": [
            {
                "scenario_name": run.scenario_name,
                "baseline_name": run.baseline_name,
                "status": run.status.value,
                "metrics": run.metrics,
                "result": run.result,
            }
            for run in scenario_runs
        ],
        "baseline_comparison": [
            {
                "scenario_name": run.scenario_name,
                "baseline_name": run.baseline_name,
                "metrics": run.metrics,
                "result": run.result,
            }
            for run in baseline_runs
        ],
        "summary": build_summary(scenario_runs, baseline_runs),
    }


def build_summary(scenario_runs: list[ExperimentRun], baseline_runs: list[ExperimentRun]) -> dict[str, Any]:
    total = len(scenario_runs)
    completed = sum(1 for r in scenario_runs if r.result.get("task_completed"))
    total_duplicates = sum(int(r.metrics.get("duplicate_effect_count", 0)) for r in scenario_runs)

    by_baseline: dict[str, dict[str, float]] = {}
    for run in baseline_runs:
        bucket = by_baseline.setdefault(run.baseline_name, {"runs": 0, "duplicates": 0})
        bucket["runs"] += 1
        bucket["duplicates"] += run.metrics.get("duplicate_effect_count", 0.0)

    return {
        "scenario_count": total,
        "scenario_completion_rate": (completed / total) if total else 0.0,
        "scenario_duplicate_effect_total": total_duplicates,
        "baseline_duplicate_rates": {
            name: (bucket["duplicates"] / bucket["runs"]) if bucket["runs"] else 0.0
            for name, bucket in by_baseline.items()
        },
    }


def build_markdown_report(scenario_runs: list[ExperimentRun], baseline_runs: list[ExperimentRun]) -> str:
    summary = build_summary(scenario_runs, baseline_runs)
    lines = [
        "# MIRAGE Experiment Report",
        "",
        f"- Scenarios run: {summary['scenario_count']}",
        f"- Scenario completion rate: {summary['scenario_completion_rate']:.2%}",
        f"- Total duplicate effects across all MIRAGE scenario runs: "
        f"{summary['scenario_duplicate_effect_total']}",
        "",
        "## Scenario Results",
        "",
        "| Scenario | Completed | Duplicate Effects | Conflict Detected |",
        "|---|---|---|---|",
    ]
    for run in scenario_runs:
        lines.append(
            f"| {run.scenario_name} | {run.result.get('task_completed')} | "
            f"{int(run.metrics.get('duplicate_effect_count', 0))} | "
            f"{int(run.metrics.get('conflict_detection_count', 0))} |"
        )

    lines += ["", "## Baseline Comparison (duplicate effect rate)", "", "| Baseline | Duplicate Rate |", "|---|---|"]
    for name, rate in summary["baseline_duplicate_rates"].items():
        lines.append(f"| {name} | {rate:.0%} |")

    lines += [
        "",
        "All figures above are computed directly from `ExperimentRun` records produced by real runs "
        "(see `mirage.application.experiment_service`) — none are hand-entered.",
        "",
    ]
    return "\n".join(lines)
