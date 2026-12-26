"""Contract tests for GET /api/v1/system/* (spec section 36)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.api


def test_status_reports_development_env_with_dev_routes_enabled(client: TestClient) -> None:
    response = client.get("/api/v1/system/status")
    assert response.status_code == 200
    body = response.json()
    assert body["env"] == "development"
    assert body["dev_routes_enabled"] is True


def test_models_reports_health_for_both_cloud_and_local(client: TestClient) -> None:
    response = client.get("/api/v1/system/models")
    assert response.status_code == 200
    body = response.json()
    assert body["cloud"]["model_id"] == "mock:cloud"
    assert body["cloud"]["available"] is True
    assert body["local"]["model_id"] == "mock:local"
    assert body["local"]["available"] is True
