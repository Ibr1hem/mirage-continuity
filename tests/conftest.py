"""Shared pytest fixtures."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from mirage.storage.database import create_all_tables, create_sqlite_engine, make_session_factory


@pytest.fixture
def db_engine(tmp_path: Path) -> Iterator[Engine]:
    """A fresh, isolated, file-based SQLite database per test (spec section
    11: tests must run against temporary isolated SQLite databases). File-
    based (not :memory:) so WAL mode can actually be exercised."""
    db_path = tmp_path / "mirage_test.db"
    engine = create_sqlite_engine(f"sqlite:///{db_path}")
    create_all_tables(engine)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db_session(db_engine: Engine) -> Iterator[Session]:
    factory = make_session_factory(db_engine)
    session = factory()
    try:
        yield session
    finally:
        session.close()
