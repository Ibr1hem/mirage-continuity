# Data Model

SQLite, WAL mode, foreign keys enabled (spec section 11). Implemented in
Phase 02: `mirage.storage.models` (SQLAlchemy 2.0 declarative models),
`mirage.storage.database` (engine/session factory, WAL + FK pragmas),
`mirage.storage.repositories` (translation between ORM rows and the
immutable domain entities from Phase 01), `mirage.storage.event_ledger`
(append-only ledger with hash chaining). Alembic migrations live under
`src/mirage/storage/migrations/` (`alembic.ini` at repo root).

## Tables

```text
tasks, plans, plan_steps, branches, checkpoints, capsules, leases,
canonical_effects, effect_attempts, effect_receipts, ledger_events,
reconciliation_runs, experiment_runs, model_invocations, tool_invocations
```

`model_invocations`/`tool_invocations` are not part of spec section 9's
five invention entities — they back `mirage.domain.telemetry.ModelInvocation`
/`ToolInvocation`, typed append-only observability records added in Phase 02
to satisfy spec section 11's table list without leaving them as untyped rows.

## Conventions

- Every table uses UUID strings as primary keys (`mirage.domain.value_objects.new_id`).
- Every important table includes `created_at`; mutable rows also have
  `updated_at`.
- All JSON-shaped columns use `CanonicalJSON` (`mirage.storage.models`), a
  `TypeDecorator` that serializes through
  `mirage.security.integrity.canonical_json_dumps` (sorted keys, compact
  separators) — this is the same low-level primitive Phase 05's semantic
  effect identity algorithm builds its domain-specific normalization on top
  of.
- All timestamp columns use `UTCDateTime` (`mirage.storage.models`), a
  `TypeDecorator` that normalizes to naive UTC on write and re-attaches
  `tzinfo=UTC` on read — plain `DateTime(timezone=True)` does not survive a
  round trip through SQLite's pysqlite driver (it comes back naive), which
  would otherwise silently break equality between a saved and reloaded
  domain entity.
- `ledger_events` is append-only by construction: `mirage.storage.event_ledger.EventLedger`
  exposes only `append` and read methods (`timeline`, `replay_timeline`) —
  there is no update or delete method, which is what actually enforces "no
  API route may directly modify ledger rows," not a convention comment.
- Indexes: task ID, branch ID, effect fingerprint, logical action ID,
  effect/lease state, and created-time, per spec section 11.
  `ledger_events` additionally has a unique `(task_id, sequence)` index.

## Migration and test policy

- Schema changes go through Alembic revisions (`src/mirage/storage/migrations/versions/`),
  never hand-edited SQLite files. `env.py` reads `MIRAGE_DATABASE_URL` at
  runtime so the same migration chain targets dev, test, or CI databases.
- Tests run against a fresh temporary file-based SQLite database per test
  (`tests/conftest.py`'s `db_engine`/`db_session` fixtures, using pytest's
  `tmp_path`) — never against `mirage.db` used for interactive/dev runs.
  File-based (not `:memory:`) specifically so WAL mode can be exercised in
  `tests/integration/test_database_pragmas.py`.
