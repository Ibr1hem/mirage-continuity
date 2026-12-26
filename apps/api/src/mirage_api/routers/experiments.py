"""Experiment endpoints (spec section 36): the HTTP surface over
`mirage.application.experiment_service.ExperimentService` and the report
builders in `mirage.application.experiment_report` — the same mechanism
`scripts/run_experiments.py` drives from the CLI (Phase 11).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from mirage.application.experiment_report import build_json_report
from mirage.application.experiment_service import ExperimentNotFoundError, ExperimentService
from mirage.domain.errors import DomainValidationError
from mirage.domain.experiment import ExperimentRun
from mirage.simulation.scenarios import SCENARIOS, get_scenario
from mirage.storage.repositories import SqlExperimentRepository
from mirage_api.dependencies import get_db_session, get_experiment_service
from mirage_api.schemas import RunExperimentsRequest, ScenarioSummary

router = APIRouter(prefix="/api/v1/experiments", tags=["experiments"])


@router.get("/scenarios", response_model=list[ScenarioSummary])
def list_scenarios() -> list[ScenarioSummary]:
    return [
        ScenarioSummary(
            name=s.name,
            description=s.description,
            family=s.family.value,
            seed=s.seed,
            tool_failure_mode=s.tool_failure_mode,
        )
        for s in SCENARIOS
    ]


@router.post("/run", response_model=list[ExperimentRun], status_code=201)
def run_experiments(
    body: RunExperimentsRequest,
    session: Session = Depends(get_db_session),
    service: ExperimentService = Depends(get_experiment_service),
) -> list[ExperimentRun]:
    if body.mode == "scenario":
        if not body.scenario_name:
            raise DomainValidationError("scenario_name is required when mode='scenario'")
        try:
            scenario = get_scenario(body.scenario_name)
        except KeyError as exc:
            raise DomainValidationError(str(exc)) from exc
        return [service.run_scenario(session, scenario)]
    if body.mode == "baselines":
        return service.run_baseline_comparison(session)
    if body.mode == "all":
        return service.run_all_scenarios(session) + service.run_baseline_comparison(session)
    raise DomainValidationError(f"unknown mode {body.mode!r}; expected 'all', 'scenario', or 'baselines'")


@router.get("", response_model=list[ExperimentRun])
def list_experiments(session: Session = Depends(get_db_session)) -> list[ExperimentRun]:
    return SqlExperimentRepository(session).list_all()


@router.get("/{experiment_id}", response_model=ExperimentRun)
def get_experiment(experiment_id: str, session: Session = Depends(get_db_session)) -> ExperimentRun:
    run = SqlExperimentRepository(session).get(experiment_id)
    if run is None:
        raise ExperimentNotFoundError(f"no experiment run with id '{experiment_id}'")
    return run


@router.get("/{experiment_id}/report")
def get_experiment_report(experiment_id: str, session: Session = Depends(get_db_session)) -> dict[str, Any]:
    """Returns the full suite report (spec section 35's comparison table),
    scoped to confirm `experiment_id` refers to a real run first — a
    per-run report has no meaning independent of the rest of the suite
    it's compared against, so this endpoint reports on the whole suite
    currently persisted, the same data `scripts/run_experiments.py`
    writes to `artifacts/reports/`."""
    repo = SqlExperimentRepository(session)
    if repo.get(experiment_id) is None:
        raise ExperimentNotFoundError(f"no experiment run with id '{experiment_id}'")
    all_runs = repo.list_all()
    scenario_runs = [r for r in all_runs if r.baseline_name == "mirage"]
    baseline_runs = [r for r in all_runs if r.baseline_name != "mirage"]
    return build_json_report(scenario_runs, baseline_runs)
