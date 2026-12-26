"""Contract tests for the dev-only routes and their env gating (spec
section 36: "Development endpoints must be disabled outside development
mode")."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from mirage.domain.enums import ActionClass, PlanStepType, RiskLevel
from mirage.domain.plan import PlanStep
from mirage.models.mock_model import MockModelAdapter
from mirage.models.schemas import (
    EntityType,
    InterpretedEntity,
    PlanGenerationResponse,
    RequestInterpretation,
    RequestType,
)
from mirage_api.config import MirageSettings
from mirage_api.main import create_app

pytestmark = pytest.mark.api


def test_dev_routes_are_not_mounted_outside_development() -> None:
    production_app = create_app(MirageSettings(mirage_env="production", mirage_dev_routes=True))
    with TestClient(production_app) as production_client:
        response = production_client.post("/api/v1/dev/reset")
    assert response.status_code == 404


def test_dev_routes_are_not_mounted_when_flag_is_off() -> None:
    disabled_app = create_app(MirageSettings(mirage_env="development", mirage_dev_routes=False))
    with TestClient(disabled_app) as disabled_client:
        response = disabled_client.post("/api/v1/dev/reset")
    assert response.status_code == 404


def test_dev_reset_wipes_all_tasks(client: TestClient) -> None:
    client.post("/api/v1/tasks", json={"message": "will be wiped"})
    # (interpretation abstains with no queued model response - the task
    # still gets created and persisted before it does, which is enough to
    # prove /dev/reset actually clears storage.)

    reset_response = client.post("/api/v1/dev/reset")
    assert reset_response.status_code == 204

    assert client.get("/api/v1/tasks").json() == []


def test_dev_failure_mode_override_is_applied_on_next_start(
    client: TestClient, cloud_model: MockModelAdapter
) -> None:
    cloud_model.queue_structured(
        RequestInterpretation(
            request_type=RequestType.MULTI_STEP_TASK,
            objective="Send it to Ahmed.",
            entities=[InterpretedEntity(type=EntityType.PERSON, value="Ahmed")],
            risk_level=RiskLevel.MODERATE,
        )
    )
    cloud_model.queue_structured(
        PlanGenerationResponse(
            steps=[
                PlanStep(
                    id="s1",
                    type=PlanStepType.PROPOSE_EFFECT,
                    description="send",
                    action_class=ActionClass.SEND_EXTERNAL_MESSAGE,
                    logical_action_id="send_to_ahmed",
                    tool_name="mock_email.send",
                ),
                PlanStep(id="s2", type=PlanStepType.RESPOND, description="respond", dependencies=("s1",)),
            ]
        )
    )
    created = client.post("/api/v1/tasks", json={"message": "Send it to Ahmed."}).json()

    override = client.post(
        "/api/v1/dev/failure-mode",
        json={"task_id": created["task_id"], "tool_failure_mode": "COMMIT_THEN_TIMEOUT"},
    )
    assert override.status_code == 204

    started = client.post(f"/api/v1/tasks/{created['task_id']}/start")
    assert started.status_code == 200
    assert started.json()["status"] == "CHECKPOINTING"
