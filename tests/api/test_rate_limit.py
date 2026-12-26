"""Contract tests for the rate-limiting middleware (spec section 49,
Phase 14 deliverable). Builds its own app with a deliberately tiny limit —
every other contract test uses the shared `client` fixture, which is
configured effectively unlimited so it never flakes on request volume.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from mirage_api.config import MirageSettings
from mirage_api.main import create_app

pytestmark = pytest.mark.api


def test_requests_beyond_the_limit_are_rejected_with_429() -> None:
    app = create_app(MirageSettings(mirage_env="development", mirage_rate_limit_per_minute=3))
    with TestClient(app) as client:
        for _ in range(3):
            response = client.get("/api/v1/system/status")
            assert response.status_code == 200

        limited = client.get("/api/v1/system/status")
        assert limited.status_code == 429
        body = limited.json()
        assert body["error_code"] == "RATE_LIMITED"
        assert "Retry-After" in limited.headers


def test_health_endpoint_is_exempt_from_rate_limiting() -> None:
    app = create_app(MirageSettings(mirage_env="development", mirage_rate_limit_per_minute=1))
    with TestClient(app) as client:
        for _ in range(5):
            response = client.get("/api/v1/health")
            assert response.status_code == 200


def test_a_limit_of_zero_disables_rate_limiting() -> None:
    app = create_app(MirageSettings(mirage_env="development", mirage_rate_limit_per_minute=0))
    with TestClient(app) as client:
        for _ in range(10):
            response = client.get("/api/v1/system/status")
            assert response.status_code == 200
