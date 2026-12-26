# Phase 01 — Domain Kernel: Completion Report

## Audit (repository state before this phase)

Phase 00 left `src/mirage/domain/` as an empty package (`__init__.py` only).
No entities, enums, or state machines existed yet.

## What was built

- `mirage.domain.enums`: all hardcoded vocabulary from spec section 16
  (`TaskStatus`, `EffectState`, `LeaseStatus`, `RiskLevel`, `ActionClass`,
  `ConflictType`, `BranchType`, `FailureMode`, `EventType`) plus the
  additional enums the entity field lists in section 9 require but section
  16 doesn't separately name (`BranchStatus`, `PlanStepType`,
  `PlanStepStatus`, `EffectType`, `EffectAttemptStatus`,
  `ReconciliationStatus`, `ExperimentStatus`). All are `StrEnum` (Python
  3.12).
- `mirage.domain.errors`: `MirageDomainError`, `InvalidStateTransitionError`,
  `DomainValidationError`.
- `mirage.domain.value_objects`: `new_id()` (UUID4 strings, spec section
  11), `Sha256Digest`/`EffectFingerprint` type aliases, and the shared
  `guard_transition[EnumT](...)` primitive (PEP 695 generic) used by every
  stateful entity.
- All eleven entities from spec section 9, as immutable
  (`ConfigDict(frozen=True)`) Pydantic v2 models with `.create(...)`
  factories and, for stateful entities, `.transition_to(...)` methods:
  `Task`, `Plan`/`PlanStep`, `ExecutionBranch`, `Checkpoint`,
  `ContinuityCapsule`, `ExecutionLease`, `CanonicalEffect`/`EffectAttempt`,
  `LedgerEvent`, `ReconciliationRun` (+ typed `ReconciliationConflict`),
  `ExperimentRun`.
- State machines for `Task`, `CanonicalEffect`, `ExecutionLease`,
  `ExecutionBranch`, `ReconciliationRun`, `PlanStep`, and `ExperimentRun` —
  each an explicit `dict[Enum, frozenset[Enum]]` transition table checked by
  `guard_transition`, which raises `InvalidStateTransitionError` on any
  disallowed move. See `docs/architecture/STATE_MACHINES.md` for the full,
  implemented tables and the reasoning behind extending the Task chain
  beyond the spec's single linear path.
- 66 tests: 61 unit tests (one file per entity, covering create/transition/
  round-trip serialization/invalid-transition rejection) plus 5 Hypothesis
  property tests (`tests/property/test_domain_state_machines.py`) that check
  every (current, target) pair against each transition table, plus explicit
  structural checks for invariants 5, 6, 7, and 11, plus a domain-purity
  test (`tests/unit/test_domain_purity.py`) mirroring
  `scripts/verify_repository.py`'s AST-based import check.

## Assumptions and deviations (recorded per CLAUDE.md rule 17)

- **Task state machine extended beyond the literal spec chain.** The spec's
  section 10.1 diagram is a single line from `CREATED` to `COMPLETED`. Since
  checkpoints recur throughout cloud execution, local execution, and
  reconciliation (section 27), a literal one-way reading would make it
  impossible to represent more than one checkpoint per task. The
  implemented map is a strict superset that still executes the documented
  path exactly, plus checkpoint loops and the abstain/cancel exits the spec
  calls for elsewhere (sections 15, 29). Documented in the `task.py` module
  docstring and `STATE_MACHINES.md`.
- **`BranchStatus`, `PlanStepStatus`, `ExperimentStatus` added.** Spec
  section 9 gives these entities a `status` field but section 10 doesn't
  define their machines. Minimal, conservative machines were added (see
  `STATE_MACHINES.md`) rather than leaving `status` an untyped free string.
- **`CanonicalEffect.canonical_target`/`canonical_payload` typed as
  `dict[str, Any]`**, not a discriminated union per effect type. The
  variability (email recipients vs. file path vs. calendar time) is
  genuine; per-type validated construction is Phase 05's job
  (`effect_normalizer`). Revisit if Phase 05 shows a concrete need for a
  tighter type here.
- **`ContinuityCapsule.plan_snapshot` typed as the real `Plan` model**, not
  a raw dict, satisfying CLAUDE.md rule 12 even though the spec's JSON
  example shows `"plan_snapshot": {}`.
- No hashing algorithms were implemented in this phase. `state_hash`,
  `checkpoint_hash`, `capsule_hash`, `integrity_hash`, `payload_hash`,
  `previous_event_hash`, and `request_hash` are all plain `str` fields
  carrying values produced elsewhere (Phase 02 event ledger, Phase 05 effect
  identity, Phase 08 checkpoint/capsule hashing).

## Acceptance criteria (spec section 49, Phase 01)

| Criterion | Result |
|---|---|
| No infrastructure imports in domain | ✅ `test_domain_purity.py`; `scripts/verify_repository.py` |
| All state transitions tested | ✅ Directed unit tests per entity + Hypothesis exhaustive-pair property test |
| Invalid transitions rejected | ✅ Every non-listed (current, target) pair raises `InvalidStateTransitionError` (property-tested) |
| Serialization deterministic | ✅ `model_dump_json()` round-trips to an equal object; verified directed (all entities) and via Hypothesis (`Task`, `CanonicalEffect`) |
| Coverage ≥ 90% for domain package | ✅ 100% (`--cov=src/mirage/domain`) |

## Test evidence

```
$ pytest tests -q --cov=src/mirage/domain --cov-report=term-missing
66 passed in 1.53s
TOTAL   500 stmts   0 miss   100% cover
Required test coverage of 90.0% reached. Total coverage: 100.00%

$ ruff check src apps/api/src apps/cli/src tests
All checks passed!

$ pyright src apps/api/src apps/cli/src
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.
```

## Status

**Phase 01 complete.** All acceptance criteria met, all tests pass. Proceeding
to Phase 02 (Persistence and Event Ledger).
