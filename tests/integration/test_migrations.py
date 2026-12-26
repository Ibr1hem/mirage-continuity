"""Alembic migration tests (spec section 49, Phase 02 acceptance:
"Migration tests pass")."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

REPO_ROOT = Path(__file__).resolve().parents[2]

EXPECTED_TABLES = {
    "tasks",
    "plans",
    "plan_steps",
    "branches",
    "checkpoints",
    "capsules",
    "leases",
    "canonical_effects",
    "effect_attempts",
    "effect_receipts",
    "ledger_events",
    "reconciliation_runs",
    "experiment_runs",
    "model_invocations",
    "tool_invocations",
}


def _alembic_config(database_url: str) -> Config:
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", database_url)
    return cfg


def test_migration_upgrade_creates_all_expected_tables(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("MIRAGE_DATABASE_URL", raising=False)
    database_url = f"sqlite:///{tmp_path / 'migration_test.db'}"
    command.upgrade(_alembic_config(database_url), "head")

    engine = create_engine(database_url)
    try:
        tables = set(inspect(engine).get_table_names())
        assert EXPECTED_TABLES.issubset(tables)
        assert "alembic_version" in tables
    finally:
        engine.dispose()


def test_migration_downgrade_removes_all_tables(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("MIRAGE_DATABASE_URL", raising=False)
    database_url = f"sqlite:///{tmp_path / 'migration_test.db'}"
    cfg = _alembic_config(database_url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")

    engine = create_engine(database_url)
    try:
        tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
        assert tables == set()
    finally:
        engine.dispose()


def test_migration_upgrade_is_idempotent_to_rerun_from_scratch(tmp_path, monkeypatch) -> None:
    """Running upgrade -> downgrade -> upgrade again must succeed cleanly."""
    monkeypatch.delenv("MIRAGE_DATABASE_URL", raising=False)
    database_url = f"sqlite:///{tmp_path / 'migration_test.db'}"
    cfg = _alembic_config(database_url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")

    engine = create_engine(database_url)
    try:
        tables = set(inspect(engine).get_table_names())
        assert EXPECTED_TABLES.issubset(tables)
    finally:
        engine.dispose()
