"""Contract tests for POST/GET /api/v1/experiments/* (spec section 36)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.api


def test_list_scenarios_returns_all_25_and_does_not_collide_with_experiment_id_route(
    client: TestClient,
) -> None:
    """Regression test for the same class of routing bug `/experiments/run`
    had (see docs/implementation/PHASE_13_UI.md): a literal path segment
    registered after a `/{experiment_id}` route would otherwise be
    swallowed by it."""
    response = client.get("/api/v1/experiments/scenarios")
    assert response.status_code == 200
    scenarios = response.json()
    assert len(scenarios) == 25
    names = {s["name"] for s in scenarios}
    assert "commit_then_timeout" in names
    assert all(isinstance(s["seed"], int) for s in scenarios)


def test_run_single_scenario(client: TestClient) -> None:
    response = client.post(
        "/api/v1/experiments/run",
        json={"mode": "scenario", "scenario_name": "disconnect_before_tool_call"},
    )
    assert response.status_code == 201
    runs = response.json()
    assert len(runs) == 1
    assert runs[0]["scenario_name"] == "disconnect_before_tool_call"
    assert runs[0]["status"] == "COMPLETED"


def test_run_unknown_scenario_returns_422(client: TestClient) -> None:
    response = client.post(
        "/api/v1/experiments/run", json={"mode": "scenario", "scenario_name": "not_a_real_scenario"}
    )
    assert response.status_code == 422
    assert response.json()["error_code"] in ("DOMAIN_ERROR", "VALIDATION_ERROR")


def test_run_unknown_mode_returns_422(client: TestClient) -> None:
    response = client.post("/api/v1/experiments/run", json={"mode": "not_a_real_mode"})
    assert response.status_code == 422


def test_list_and_get_and_report_round_trip(client: TestClient) -> None:
    run = client.post(
        "/api/v1/experiments/run",
        json={"mode": "scenario", "scenario_name": "commit_then_timeout"},
    ).json()[0]

    listed = client.get("/api/v1/experiments").json()
    assert any(r["id"] == run["id"] for r in listed)

    fetched = client.get(f"/api/v1/experiments/{run['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == run["id"]

    report = client.get(f"/api/v1/experiments/{run['id']}/report")
    assert report.status_code == 200
    body = report.json()
    assert "summary" in body
    assert body["summary"]["scenario_count"] >= 1


def test_get_unknown_experiment_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/experiments/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error_code"] == "EXPERIMENT_NOT_FOUND"
