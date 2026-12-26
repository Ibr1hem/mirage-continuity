"""Contract tests for the task lifecycle endpoints (spec section 36):
create -> start -> disconnect -> reconnect, plus the read-only timeline/
checkpoint/capsule/effects/reconciliation projections.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from mirage.domain.enums import RiskLevel
from mirage.models.mock_model import MockModelAdapter
from mirage.models.schemas import (
    EntityType,
    InterpretedEntity,
    PlanGenerationResponse,
    RequestInterpretation,
    RequestType,
)

pytestmark = pytest.mark.api

_INTERPRETATION = RequestInterpretation(
    request_type=RequestType.MULTI_STEP_TASK,
    objective="Prepare the final report and send it to Ahmed.",
    subgoals=[],
    entities=[InterpretedEntity(type=EntityType.PERSON, value="Ahmed")],
    required_tools=["mock_email.send"],
    risk_level=RiskLevel.MODERATE,
)

_PLAN_RESPONSE_JSON = {
    "steps": [
        {"id": "step_1", "type": "RETRIEVE", "description": "Read the latest report"},
        {
            "id": "step_2",
            "type": "GENERATE",
            "description": "Summarize it",
            "dependencies": ["step_1"],
        },
        {
            "id": "step_3",
            "type": "CREATE_ARTIFACT",
            "description": "Save the summary",
            "dependencies": ["step_2"],
        },
        {
            "id": "step_4",
            "type": "PROPOSE_EFFECT",
            "description": "Send the file to Ahmed",
            "dependencies": ["step_3"],
            "action_class": "SEND_EXTERNAL_MESSAGE",
            "logical_action_id": "send_summary_to_ahmed",
            "tool_name": "mock_email.send",
        },
        {"id": "step_5", "type": "RESPOND", "description": "Respond", "dependencies": ["step_4"]},
    ],
    "completion_conditions": ["Ahmed received the summary"],
}
_PLAN_RESPONSE = PlanGenerationResponse.model_validate(_PLAN_RESPONSE_JSON)


def _queue_happy_path_model_responses(cloud_model: MockModelAdapter) -> None:
    cloud_model.queue_structured(_INTERPRETATION)
    cloud_model.queue_structured(_PLAN_RESPONSE)


def test_create_task_reaches_running_cloud(client: TestClient, cloud_model: MockModelAdapter) -> None:
    _queue_happy_path_model_responses(cloud_model)
    response = client.post(
        "/api/v1/tasks", json={"message": "Prepare the final report and send it to Ahmed."}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "RUNNING_CLOUD"
    assert body["stream_url"] == f"/api/v1/tasks/{body['task_id']}/timeline"


def test_get_unknown_task_returns_404_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/tasks/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error_code"] == "TASK_NOT_FOUND"
    assert body["request_id"] is not None


def test_list_tasks_includes_created_task(client: TestClient, cloud_model: MockModelAdapter) -> None:
    _queue_happy_path_model_responses(cloud_model)
    created = client.post(
        "/api/v1/tasks", json={"message": "Prepare the final report and send it to Ahmed."}
    ).json()

    response = client.get("/api/v1/tasks")
    assert response.status_code == 200
    assert any(t["id"] == created["task_id"] for t in response.json())


def test_start_with_no_failure_mode_completes_immediately(
    client: TestClient, cloud_model: MockModelAdapter
) -> None:
    _queue_happy_path_model_responses(cloud_model)
    created = client.post(
        "/api/v1/tasks", json={"message": "Prepare the final report and send it to Ahmed."}
    ).json()

    response = client.post(f"/api/v1/tasks/{created['task_id']}/start")
    assert response.status_code == 200
    assert response.json()["status"] == "COMPLETED"

    effects = client.get(f"/api/v1/tasks/{created['task_id']}/effects").json()
    assert len(effects) == 1
    assert effects[0]["state"] == "COMMITTED"


def test_full_commit_then_timeout_lifecycle_via_http(
    client: TestClient, cloud_model: MockModelAdapter
) -> None:
    """Drives the primary demonstration scenario (spec section 5) entirely
    through the HTTP API: create (with the scenario's failure mode) ->
    start -> disconnect -> reconnect."""
    _queue_happy_path_model_responses(cloud_model)
    created = client.post(
        "/api/v1/tasks",
        json={
            "message": "Prepare the final report and send it to Ahmed.",
            "scenario": {"tool_failure_mode": "COMMIT_THEN_TIMEOUT"},
        },
    ).json()
    task_id = created["task_id"]

    start_response = client.post(f"/api/v1/tasks/{task_id}/start")
    assert start_response.status_code == 200
    assert start_response.json()["status"] == "CHECKPOINTING"

    checkpoint = client.get(f"/api/v1/tasks/{task_id}/checkpoint").json()
    assert checkpoint is not None
    assert checkpoint["uncertain_effect_ids"]

    disconnect_response = client.post(
        f"/api/v1/tasks/{task_id}/disconnect", json={"local_model_id": "mock:local"}
    )
    assert disconnect_response.status_code == 200
    assert disconnect_response.json()["status"] == "RUNNING_LOCAL"

    capsule = client.get(f"/api/v1/tasks/{task_id}/capsule").json()
    assert capsule is not None
    assert capsule["task_id"] == task_id

    reconnect_response = client.post(f"/api/v1/tasks/{task_id}/reconnect")
    assert reconnect_response.status_code == 200
    assert reconnect_response.json()["status"] == "COMPLETED"

    effects = client.get(f"/api/v1/tasks/{task_id}/effects").json()
    assert len(effects) == 1
    assert effects[0]["state"] == "COMMITTED"

    reconciliation = client.get(f"/api/v1/tasks/{task_id}/reconciliation").json()
    assert len(reconciliation) == 1
    assert reconciliation[0]["status"] == "COMPLETED"

    timeline = client.get(f"/api/v1/tasks/{task_id}/timeline").json()
    assert any(e["event_type"] == "handoff.completed" for e in timeline)
    assert any(e["event_type"] == "reconciliation.completed" for e in timeline)

    effect_detail = client.get(f"/api/v1/tasks/{task_id}/effects/{effects[0]['id']}").json()
    assert effect_detail["effect"]["id"] == effects[0]["id"]
    assert len(effect_detail["attempts"]) == 1
    assert effect_detail["duplicate_effect_ids"] == []


def test_get_unknown_effect_returns_404(client: TestClient, cloud_model: MockModelAdapter) -> None:
    _queue_happy_path_model_responses(cloud_model)
    created = client.post(
        "/api/v1/tasks", json={"message": "Prepare the final report and send it to Ahmed."}
    ).json()

    response = client.get(f"/api/v1/tasks/{created['task_id']}/effects/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error_code"] == "TASK_NOT_FOUND"


def test_disconnect_is_refused_when_local_fallback_disabled(
    client: TestClient, cloud_model: MockModelAdapter
) -> None:
    _queue_happy_path_model_responses(cloud_model)
    created = client.post(
        "/api/v1/tasks",
        json={
            "message": "Prepare the final report and send it to Ahmed.",
            "scenario": {"tool_failure_mode": "COMMIT_THEN_TIMEOUT"},
            "execution": {"local_fallback": False},
        },
    ).json()
    task_id = created["task_id"]
    client.post(f"/api/v1/tasks/{task_id}/start")

    response = client.post(f"/api/v1/tasks/{task_id}/disconnect", json={"local_model_id": "mock:local"})
    assert response.status_code == 409
    assert response.json()["error_code"] == "INVALID_TASK_STATE"


def test_disconnect_before_running_cloud_returns_409(
    client: TestClient, cloud_model: MockModelAdapter
) -> None:
    _queue_happy_path_model_responses(cloud_model)
    created = client.post(
        "/api/v1/tasks", json={"message": "Prepare the final report and send it to Ahmed."}
    ).json()

    response = client.post(
        f"/api/v1/tasks/{created['task_id']}/disconnect", json={"local_model_id": "mock:local"}
    )
    assert response.status_code == 409
    assert response.json()["error_code"] == "INVALID_TASK_STATE"
