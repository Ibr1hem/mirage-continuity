# Phase 02 — Persistence and Event Ledger: Completion Report

## Audit (repository state before this phase)

Phase 01 left a complete, pure domain kernel with no persistence — nothing
under `src/mirage/storage/` beyond an empty package, and no `mirage.ports`
or `mirage.security` modules beyond the redaction helper from Phase 00.

## What was built

- `mirage.security.integrity`: `canonical_json_dumps` (sorted keys, compact
  separators), `sha256_hex`, `content_hash` (`sha256:<hex>` of canonical
  JSON), `verify_content_hash`. Shared low-level primitive for storage-layer
  canonical JSON and event-ledger hash chaining; Phase 05's effect identity
  algorithm will build its domain-specific normalization on top of this
  rather than reimplementing it.
- `mirage.domain.telemetry`: `ModelInvocation`/`ToolInvocation` — typed,
  immutable, append-only records backing the `model_invocations`/
  `tool_invocations` tables (spec section 11), which aren't part of section
  9's five invention entities but aren't left as untyped rows either.
- `mirage.domain.effect.EffectReceipt` added alongside `CanonicalEffect`/
  `EffectAttempt`, backing the `effect_receipts` table and invariant 12
  ("every committed effect must have a verifiable receipt or explicit
  unresolved status").
- `mirage.storage.models`: SQLAlchemy 2.0 declarative models for all 15
  tables in spec section 11, plus two custom `TypeDecorator`s:
  - `CanonicalJSON` — JSON-shaped columns stored as canonical JSON text.
  - `UTCDateTime` — normalizes to naive UTC on write, re-attaches
    `tzinfo=UTC` on read. This was necessary, not decorative: SQLite's
    pysqlite driver returns naive `datetime`s from `DateTime(timezone=True)`
    columns, which silently broke round-trip equality against
    timezone-aware domain entities until this was added (caught by the
    first full test run of this phase).
- `mirage.storage.database`: engine/session factory with `PRAGMA
  foreign_keys=ON` and `PRAGMA journal_mode=WAL` set on every connection.
- `mirage.ports.repositories`: pure `Protocol` interfaces (no SQLAlchemy
  import) for every repository — `TaskRepository`, `PlanRepository`,
  `BranchRepository`, `CheckpointRepository`, `CapsuleRepository`,
  `LeaseRepository`, `EffectRepository`, `ReconciliationRepository`,
  `ExperimentRepository`, `TelemetryRepository`.
- `mirage.storage.repositories`: concrete SQLAlchemy implementations of
  every port above, each translating between ORM rows and the Phase 01
  domain entities (enum ↔ string, tuple ↔ JSON list, nested `Plan`/
  `ReconciliationConflict` ↔ JSON via `model_dump(mode="json")`/
  `model_validate`).
- `mirage.storage.event_ledger`: `EventLedger.append` (assigns the next
  per-task sequence number, computes `payload_hash = content_hash(payload)`,
  links `previous_event_hash` to the prior event's `payload_hash`) and
  `EventLedger.timeline`/`replay_timeline` (the latter re-verifies the whole
  chain via `verify_chain`, raising `LedgerTamperError` on any break). No
  update/delete method exists on this class — that absence is what makes the
  ledger append-only, not a docstring.
- Alembic wired up: `alembic.ini` at repo root (`script_location` pointing
  at `src/mirage/storage/migrations`), `env.py` reads `MIRAGE_DATABASE_URL`
  at runtime and targets `Base.metadata` for autogenerate, first migration
  `27813c9a4dbf_initial_schema.py` creating all 15 tables (autogenerate's
  output needed one manual fix — see Assumptions below).
- `tests/conftest.py`: `db_engine`/`db_session` fixtures — a fresh, isolated,
  file-based temporary SQLite database per test (via pytest's `tmp_path`),
  fully migrated/created before the test body runs.
- 34 new tests across `tests/integration/` (`test_storage_persistence.py`,
  `test_event_ledger.py`, `test_migrations.py`, `test_database_pragmas.py`)
  and `tests/unit/` (`test_security_integrity.py`,
  `test_domain_telemetry.py`, plus `EffectReceipt` cases added to
  `test_domain_effect.py`).

## Assumptions and deviations

- **Alembic autogenerate omitted the `import mirage.storage.models` needed
  for the `CanonicalJSON` column type reference in the generated migration.**
  This was caught by actually running `alembic upgrade head` against a fresh
  database (not just eyeballing the generated file) and fixed by hand-adding
  the import. Recorded here per CLAUDE.md rule 17 as a concrete instance of
  "don't trust generated code without running it."
- **`UTCDateTime` custom type added, not in the original plan.** Discovered
  by running the persistence test suite: SQLite doesn't preserve tzinfo
  through pysqlite's default datetime handling, so every round-tripped
  timestamp came back naive and broke equality against the original
  (timezone-aware) domain entity. This is a real correctness fix, not
  optional polish — without it, `repo.get(id) == original` is false for
  every entity with a timestamp field.
- **`model_invocations`/`tool_invocations` given a typed domain
  representation** (`mirage.domain.telemetry`) even though spec section 9
  doesn't define them, to avoid storing them as untyped rows (CLAUDE.md rule
  12). Kept deliberately minimal — no state machine, since they're
  observability records, not part of the five invention components.
- Repository classes take a `Session` at construction time (unit-of-work per
  instance), matching `mirage.storage.database.session_scope`. Callers
  (Phase 03+ application services) are expected to construct repositories
  within one `session_scope` block per logical operation.

## Acceptance criteria (spec section 49, Phase 02)

| Criterion | Result |
|---|---|
| Full task state persists | ✅ `test_storage_persistence.py` round-trips Task, Plan+PlanSteps, ExecutionBranch, Checkpoint, ContinuityCapsule (with nested Plan), ExecutionLease, CanonicalEffect+EffectAttempt+EffectReceipt, ReconciliationRun (with typed conflicts), ExperimentRun, ModelInvocation/ToolInvocation |
| Event chain verifies | ✅ `test_event_ledger.py::test_replay_timeline_returns_events_in_order` and hash-linking tests |
| Tampering is detected | ✅ `test_replay_detects_payload_tampering`, `test_replay_detects_broken_chain_from_deleted_event` — both raise `LedgerTamperError` |
| Replay reconstructs task timeline | ✅ `EventLedger.replay_timeline` returns ordered, chain-verified events |
| Migration tests pass | ✅ `test_migrations.py`: upgrade creates all 15 tables, downgrade removes them, upgrade→downgrade→upgrade is clean |
| WAL mode enabled | ✅ `test_database_pragmas.py::test_wal_mode_and_foreign_keys_pragmas_enabled`; FK enforcement also verified (`test_foreign_key_violation_is_rejected`) |

## Test evidence

```
$ pytest tests -q --cov=src/mirage/domain --cov-report=term-missing
100 passed in 5.36s
TOTAL   548 stmts   0 miss   100% cover
Required test coverage of 90.0% reached. Total coverage: 100.00%

$ ruff check src apps/api/src apps/cli/src tests
All checks passed!

$ pyright
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.
```

## Status

**Phase 02 complete.** All acceptance criteria met, all tests pass. Proceeding
to Phase 03 (Model Adapters).
