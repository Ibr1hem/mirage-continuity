"""WAL mode and foreign-key enforcement (spec section 11, Phase 02
acceptance: "WAL mode enabled")."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy.exc import IntegrityError

from mirage.storage.database import create_all_tables, create_sqlite_engine, make_session_factory
from mirage.storage.models import PlanRow

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_wal_mode_and_foreign_keys_pragmas_enabled(tmp_path) -> None:
    engine = create_sqlite_engine(f"sqlite:///{tmp_path / 'pragma_test.db'}")
    create_all_tables(engine)
    with engine.connect() as conn:
        journal_mode = conn.exec_driver_sql("PRAGMA journal_mode").scalar()
        foreign_keys = conn.exec_driver_sql("PRAGMA foreign_keys").scalar()
    engine.dispose()
    assert journal_mode is not None and journal_mode.lower() == "wal"
    assert foreign_keys == 1


def test_foreign_key_violation_is_rejected(tmp_path) -> None:
    engine = create_sqlite_engine(f"sqlite:///{tmp_path / 'fk_test.db'}")
    create_all_tables(engine)
    session = make_session_factory(engine)()
    session.add(
        PlanRow(
            id="plan_1",
            task_id="nonexistent_task",
            version=1,
            completion_conditions=[],
            created_by_model="mock:cloud",
            created_at=NOW,
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()
    session.close()
    engine.dispose()
