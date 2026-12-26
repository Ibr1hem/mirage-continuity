"""Fixtures for FastAPI contract tests (spec section 36).

Builds a real `FastAPI` app via `mirage_api.main.create_app`, with every
dependency that would otherwise reach a real network (cloud/local model
adapters) or leak state across tests (DB engine, `TaskService`'s
interpretation cache, `TaskScenarioStore`) swapped for a test-scoped
instance via `dependency_overrides` — the same mechanism a real deployment
uses, not a parallel test-only code path.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from mirage.application.alias_resolver import AliasResolver
from mirage.application.contact_directory import ContactDirectory
from mirage.application.experiment_service import ExperimentService
from mirage.application.task_service import TaskService
from mirage.execution.lease_authority import LeaseAuthority
from mirage.execution.tool_gateway import ToolGateway
from mirage.models.mock_model import MockModelAdapter
from mirage.ports.tools import Tool
from mirage.simulation.failure_injector import FailureInjector
from mirage.storage.database import create_all_tables, create_sqlite_engine, make_session_factory
from mirage.tools.mock_email import MockEmailTool
from mirage_api.config import MirageSettings
from mirage_api.dependencies import (
    TaskScenarioStore,
    get_cloud_model,
    get_db_session,
    get_engine,
    get_experiment_service,
    get_local_model,
    get_session_factory,
    get_task_scenario_store,
    get_task_service,
)
from mirage_api.main import create_app


@pytest.fixture
def api_engine(tmp_path: Path) -> Iterator[Engine]:
    engine = create_sqlite_engine(f"sqlite:///{tmp_path / 'mirage_api_test.db'}")
    create_all_tables(engine)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def cloud_model() -> MockModelAdapter:
    return MockModelAdapter(model_id="mock:cloud")


@pytest.fixture
def local_model() -> MockModelAdapter:
    return MockModelAdapter(model_id="mock:local")


@pytest.fixture
def email_tool() -> MockEmailTool:
    return MockEmailTool(FailureInjector(seed=1))


@pytest.fixture
def app(
    api_engine: Engine, cloud_model: MockModelAdapter, local_model: MockModelAdapter, email_tool: MockEmailTool
) -> FastAPI:
    factory = make_session_factory(api_engine)
    tools: dict[str, Tool] = {"mock_email.send": email_tool}
    gateway = ToolGateway(tools)
    task_service = TaskService(
        model=cloud_model,
        contacts=ContactDirectory.from_json_file(),
        aliases=AliasResolver.from_json_file(),
        lease_authority=LeaseAuthority(),
        tool_gateway=gateway,
        tools=tools,
    )
    scenario_store = TaskScenarioStore()

    def _db_session() -> Iterator[Session]:
        session = factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    # Rate limiting gets its own dedicated test (test_rate_limit.py) with a
    # deliberately tiny limit; every other contract test here is exercising
    # something else and would be flaky if throttled, so it runs effectively
    # unlimited.
    test_app = create_app(
        MirageSettings(
            mirage_env="development", mirage_dev_routes=True, mirage_rate_limit_per_minute=100_000
        )
    )
    test_app.dependency_overrides[get_db_session] = _db_session
    test_app.dependency_overrides[get_engine] = lambda: api_engine
    test_app.dependency_overrides[get_session_factory] = lambda: factory
    test_app.dependency_overrides[get_task_service] = lambda: task_service
    test_app.dependency_overrides[get_cloud_model] = lambda: cloud_model
    test_app.dependency_overrides[get_local_model] = lambda: local_model
    test_app.dependency_overrides[get_task_scenario_store] = lambda: scenario_store
    test_app.dependency_overrides[get_experiment_service] = lambda: ExperimentService()
    return test_app


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
