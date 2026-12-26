# Phase 12 — FastAPI Layer: Completion Report

## Audit (repository state before this phase)

Phases 00–11 built every mechanism and proved it end to end in tests and
the experiment harness, but only through direct Python calls
(`tests/scenarios/test_commit_then_timeout_email.py`,
`scripts/run_experiments.py`). Nothing was reachable over HTTP.
`apps/api/src/mirage_api/` existed only as scaffolding: `main.py` had a
single `/health` route, `dependencies.py` and `errors.py` were empty
placeholders, and no `TaskService` existed to orchestrate a task's
lifecycle behind an endpoint — every prior phase's service took its inputs
as direct constructor/method arguments in a test, not from a persisted,
resumable task.

## What was built

### `mirage.application.task_service.TaskService` (new — not an API-layer
file; this is the missing application-layer orchestrator spec's own repo
tree lists under `application/`)

Wires `InterpreterService` → `PlannerService`/`plan_validator` →
`EffectRegistry`/`ToolGateway` → `HandoffController` →
`ReconciliationService` behind four methods matching spec section 36's
endpoint list exactly: `create_task`, `start`, `disconnect`, `reconnect`.
Each method persists everything it produces in FK-safe order (the same
"persist parents before children" discipline every earlier phase
converged on) and never raises a raw domain exception for an expected
outcome — `InterpretationAbstainedError`/`PlanningAbstainedError`/
`HandoffAbstainedError` are caught internally and turned into a
`Task` in `ABSTAINED` state, matching spec section 29's "Task -> ABSTAINED,
no local continuation" and section 13's "abstain rather than guess" rule.

Two scope boundaries, documented in the module docstring and enforced by a
dedicated exception rather than silently ignored:

1. `start()` executes bookkeeping step types as immediately complete and
   executes only the plan's *first* `PROPOSE_EFFECT` step for real. A plan
   with more than one external-effect step only has its first one
   executed by a single `/start` call.
2. Only `SEND_EXTERNAL_MESSAGE` effects are routed to a real tool
   (`mock_email.send`). `EffectNormalizer`/`ToolGateway` already support
   file and calendar effects (Phases 05–07); `UnsupportedEffectActionError`
   is raised for any other action class on a `PROPOSE_EFFECT` step rather
   than silently no-oping.

`RequestInterpretation` (with its resolved recipient entities) has no
dedicated storage table — nothing before this phase needed it to outlive
one request. It is kept in an in-process cache
(`TaskService._interpretations`) for a task's lifetime, since
`TaskService` is a per-process singleton (see dependency wiring below).
Documented as a prototype-appropriate simplification, not a hidden gap.

### API layer (`apps/api/src/mirage_api/`)

- `dependencies.py`: every service is a cached (`@lru_cache`) singleton
  factory — `get_engine`, `get_session_factory`, `get_cloud_model`
  (`AnthropicModelAdapter`), `get_local_model` (`OllamaModelAdapter`),
  `get_contacts`, `get_aliases`, `get_lease_authority`, `get_tools`
  (all four known tools, keyed by name), `get_tool_gateway`,
  `get_task_service`, `get_experiment_service`. `get_db_session` is the one
  per-request dependency (commit on success, rollback on exception, mirrors
  `mirage.storage.database.session_scope`). `TaskScenarioStore` is a small
  in-memory `task_id -> ScenarioConfig` map, the same prototype-scope
  rationale as `TaskService`'s interpretation cache: spec section 37's
  `scenario.tool_failure_mode` is supplied once at task creation and must
  be recalled by a later `/start` call.
- `schemas.py`: `CreateTaskRequest`/`CreateTaskResponse` matching spec
  sections 37–38's exact examples, `ScenarioConfig`, `ExecutionConfig`,
  `DisconnectRequest`, `RunExperimentsRequest`. Every read endpoint returns
  domain Pydantic entities (`Task`, `LedgerEvent`, `Checkpoint`,
  `ContinuityCapsule`, `CanonicalEffect`, `ReconciliationRun`,
  `ExperimentRun`) directly rather than duplicating their fields into
  parallel DTOs — they are already immutable and hold nothing sensitive.
- `routers/health.py`, `routers/system.py`, `routers/tasks.py`,
  `routers/experiments.py`, `routers/dev.py`: all eleven route groups spec
  section 36 lists. `dev.py` is only ever imported and mounted inside
  `create_app` when `MIRAGE_DEV_ROUTES=true` and `MIRAGE_ENV=development`
  — verified by test, not just by code inspection (see below).
- `middleware/request_id.py`: `RequestIDMiddleware` stamps every response
  with `X-Request-ID` (reusing an inbound one if the caller supplied it).
- `errors.py`: `ErrorEnvelope` plus `register_exception_handlers`, mapping
  every domain/application exception this layer can encounter to a status
  code that reflects what happened — 404 missing row, 409 invalid state or
  a structural invariant refusing to proceed (`BlindRetryError`,
  `LedgerTamperError`), 403 lease denial, 422 validation, 502/504 upstream
  model failure — never flattened to a bare 500. `LedgerTamperError` is
  deliberately surfaced as a clear 409, not hidden: silently swallowing a
  detected tamper would defeat the point of detecting it.
- `main.py`: `create_app(settings=None)` factory (not just a module-level
  `app`) so tests can build an app from an explicit `MirageSettings`
  rather than real process environment; it registers
  `dependency_overrides[get_settings]` to that same settings object so
  every route — not just the dev-route mounting decision — is consistent
  with it. `app = create_app()` is what `make api` / `uvicorn
  mirage_api.main:app` serves.

## A real bug this phase caught

The experiments router's run endpoint was first written as
`@router.post("", ...)`, intending "POST to the experiments collection."
Running the actual contract test against it (not just reading the code)
produced `405 Method Not Allowed` on `POST /api/v1/experiments/run` — the
route only existed at `POST /api/v1/experiments`, not `/experiments/run`.
Spec section 36 lists `POST /api/v1/experiments/run` as a distinct action
endpoint, separate from the bare collection path — a real path mismatch,
not a test artifact, caught only because the test hit the endpoint over
real HTTP routing instead of asserting against the handler function
directly. Fixed by changing the route to `@router.post("/run", ...)`.

A second, design-level issue was caught the same way, before it became a
bug: `create_app`'s dev-route gating originally only affected which
routers were mounted, while `health.py`/`system.py` handlers called the
module-level `get_settings()` directly — meaning a test-supplied
`MirageSettings` (e.g. `mirage_env="production"`) would correctly disable
dev routes but silently *not* affect what `/health` or `/system/status`
reported, since those handlers would still read real process environment.
Fixed by making every route depend on settings via `Depends(get_settings)`
and having `create_app` override that dependency to the same settings
object used for route mounting, so the whole app is internally consistent
with whatever it was built from — required for the dev-route-gating tests
to be trustworthy rather than accidentally correct because of a default
value.

## Assumptions and deviations

- **`GET /experiments/{experiment_id}/report` returns the full suite
  report** (spec section 35's comparison table), after confirming
  `experiment_id` refers to a real run. A report scoped to one run in
  isolation has no meaning independent of the baselines it's compared
  against; this endpoint validates the id, then reports on the whole
  suite currently persisted — the same data `scripts/run_experiments.py`
  writes to `artifacts/reports/`. Documented in the router's docstring.
- **`network_failure_mode` is accepted and stored but not auto-enforced.**
  `POST /disconnect` is itself the explicit, caller-invoked action a
  network failure would trigger; nothing calls it automatically based on
  the stored scenario config. An operator (or Phase 13's UI) decides when
  to call it, same as spec section 36's endpoint list implies (a distinct
  action endpoint, not an automatic timer).
- **`TaskService` and `TaskScenarioStore` are process-lifetime singletons**
  with in-memory state (`_interpretations`, `_by_task_id`). A task's full
  `create → start → disconnect → reconnect` lifecycle must complete within
  one running API process — acceptable for this prototype/demo API, not a
  production multi-worker deployment. Documented in both modules.

## Acceptance criteria (spec section 49, Phase 12)

| Criterion | Result |
|---|---|
| API contract tests pass | ✅ 19 tests in `tests/api/`, all passing |
| Invalid states return structured errors | ✅ every mapped exception returns `ErrorEnvelope` with `error_code`/`message`/`request_id`; verified for 404/409/422 |
| Dev routes disabled outside dev mode | ✅ `test_dev_routes_are_not_mounted_outside_development`, `test_dev_routes_are_not_mounted_when_flag_is_off` — route genuinely absent (404), not just guarded |
| OpenAPI generated | ✅ `app.openapi()` produces a valid, fully JSON-serializable schema with 17 path templates |
| API starts with one command | ✅ `make api` (already wired in Phase 00) — also smoke-tested directly with `uvicorn mirage_api.main:app`, confirmed `/health` and `/system/status` respond over real HTTP, not just through `TestClient` |
| Task lifecycle accessible through API | ✅ `test_full_commit_then_timeout_lifecycle_via_http` drives the primary demonstration scenario (spec section 5) end to end through `POST /tasks` → `/start` → `/disconnect` → `/reconnect`, then reads it back via `/timeline`, `/checkpoint`, `/capsule`, `/effects`, `/reconciliation` |

## Test evidence

```
$ pytest tests -q
435 passed in 17.96s   (was 416 at the end of this phase's TaskService work; +19 for the API contract tests)

$ ruff check src apps/api/src apps/cli/src tests scripts
All checks passed!

$ pyright
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.

$ uvicorn mirage_api.main:app --host 127.0.0.1 --port 8123   # real process, not TestClient
$ curl http://127.0.0.1:8123/api/v1/health
{"status":"ok","env":"development"}    # with X-Request-ID response header present
$ curl http://127.0.0.1:8123/api/v1/system/status
{"env":"development","dev_routes_enabled":false,"cloud_model":"claude-sonnet-5","local_model":"qwen3:4b", ...}
```

## Status

**Phase 12 complete.** All acceptance criteria met, all tests pass,
including a real end-to-end HTTP run of the patent-critical scenario and a
real (non-TestClient) server boot. Proceeding to Phase 13 (Operator UI).
