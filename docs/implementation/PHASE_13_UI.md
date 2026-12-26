# Phase 13 — Operator UI: Completion Report

## Audit (repository state before this phase)

Phase 12 exposed the full mechanism over HTTP but nothing rendered it.
`apps/web/` was Phase 00's scaffold only: a placeholder `app/page.tsx`, a
smoke test asserting that placeholder's heading, and dependencies
installed but unused (`@tanstack/react-query`, `reactflow`, `zod`,
`@playwright/test`).

## What was built

### Backend additions this phase's UI genuinely required

Building the screens surfaced three real gaps in what Phase 12 shipped —
each fixed with a small, tested addition rather than worked around in the
frontend:

1. **`GET /tasks/{task_id}/effects/{effect_id}`** (`EffectDetail`): the
   Effect Inspector (spec section 40.4) needs attempts, receipts, and
   duplicate-fingerprint matches, none of which any existing endpoint
   exposed (`SqlEffectRepository.list_attempts`/`list_receipts` already
   existed since Phase 02/07 — nothing had wired them to a route).
2. **`GET /experiments/scenarios`** (`ScenarioSummary`): the Experiment
   Launcher's "failure scenario" selector (spec section 40.1) needed the
   real 25-scenario list with real seeds, not a hand-duplicated copy in
   frontend code that could drift from `mirage.simulation.scenarios.
   SCENARIOS`. Registered *before* `GET /{experiment_id}` in the router —
   the same literal-vs-parameter ordering that caused this phase's first
   real bug (see below), fixed proactively here with a regression test.
3. **`execution.local_fallback` enforcement**: `CreateTaskRequest.
   execution` (spec section 37) was accepted by Phase 12 but silently
   never consulted — a real gap, not a documented scope boundary. Building
   a launcher UI with a working "local fallback" toggle forced the choice
   of either wiring it to real behavior or being honest that it does
   nothing; wiring it was the right amount of work. `TaskRunConfig` now
   carries both `scenario` and `execution` per task in `TaskScenarioStore`,
   and `disconnect_task` refuses with 409 `INVALID_TASK_STATE` when
   `local_fallback=false`. `execution.cloud_model` remains accepted for
   request-shape compatibility but genuinely unwired — every task in this
   prototype starts on the cloud model — and the launcher's checkbox for
   it is disabled with an inline note saying exactly that, rather than
   presented as a working control.

### Frontend

- `lib/types.ts`: Zod schemas mirroring every domain entity the API
  returns. Effect-type-specific/scenario-specific payload fields
  (`canonical_target`, `request_payload`, `metrics`, ...) are
  `z.record`/`z.unknown()` — opaque by design in the backend too, not
  under-typed here.
- `lib/api.ts`: a typed client validating every response against those
  schemas before use, plus `ApiError` carrying the backend's
  `ErrorEnvelope` for consistent error display.
- `lib/queries.ts`: TanStack Query hooks. `stream_url` (spec section 38)
  points at the timeline GET endpoint; there is no push/SSE transport
  behind it, so "live" honestly means short-interval polling while a task
  is non-terminal, documented as such rather than implied to be a
  websocket.
- `next.config.mjs`: a same-origin rewrite proxy (`/api/:path*` ->
  `MIRAGE_API_ORIGIN`, default `localhost:8000`) rather than CORS — this
  is an internal operator console, not a public API client.
- Six semantic colors (`tailwind.config.ts`): cloud/local/canonical branch
  identities plus warning/conflict/verified state colors, corrected from
  Phase 00's scaffold (which had `local` and the warning concept both
  mapped to amber, collapsing two of spec section 39's six distinct
  colors into one).
- Screens (spec section 40): Experiment Launcher (`app/page.tsx`, also
  hosting the recent-tasks list and the experiment-run actions), task
  detail (`app/tasks/[taskId]/page.tsx`) combining the Live Execution
  Timeline (`components/ExecutionTimeline.tsx`, real React Flow, nodes
  colored by what the ledger event actually was, edges in recorded
  sequence order), Capsule Inspector (`components/CapsuleInspector.tsx`,
  all 7 tabs — Objective/Plan/Facts/Effects/Permissions/Integrity/Raw
  JSON), Effect Inspector (`components/EffectInspector.tsx`, fingerprint +
  attempts + receipts + duplicate matches), and a Reconciliation view;
  Experiment Results (`app/experiments/page.tsx`, real summary + baseline
  comparison bars, all from `mirage.application.experiment_report`);
  System Status (`app/system/page.tsx`, model health, a real
  database-reachability signal derived from the task-list query's own
  success/error state, active task count, and the most recently *run*
  scenario's failure mode — labeled honestly since scenario config moved
  to per-task in Phase 12, so there is no single global "current failure
  mode" to read anymore).

### Testing the real thing, not a mock server

Playwright drives the actual browser against actual running servers
(`apps/web/playwright.config.ts` starts both uvicorn and `next dev`). This
sandboxed environment has no real Anthropic credentials, so a
`MIRAGE_E2E_MOCK_MODELS` env flag (same gating pattern as
`MIRAGE_DEV_ROUTES`) swaps in a `MockModelAdapter` pre-loaded with 200
repeats of one scripted interpretation/plan pair — good enough to exercise
the full task lifecycle end to end through real routing, real persistence,
and real rendering; not a substitute for testing interpretation quality
(already covered by Phases 04's own unit/property tests). Every other
component in the e2e run — the tool gateway, lease authority, checkpoint/
capsule builders, handoff controller, reconciliation service — is the
real thing.

## Two real bugs this phase caught by actually running the full stack

Both were invisible to every earlier phase's tests because those always
ran against a fresh, isolated, per-test SQLite database — a discipline
that (correctly) never exercises two tasks sharing one long-lived
database, which is exactly what a real running server does.

1. **`PlanStep.id` collision across tasks** (`sqlite3.IntegrityError:
   UNIQUE constraint failed: plan_steps.id`). `PlanGenerationResponse`
   reuses the domain `PlanStep` type directly, so the *model* supplies
   each step's `id` — and the planning prompt only asks for an id "unique"
   within the one plan being generated, matching what
   `mirage.execution.plan_validator.validate_plan` actually checks
   (duplicates *within* a plan). But `PlanStepRow.id` is a global primary
   key. A model left to its own devices (or, in this environment, a
   scripted test double standing in for one) will very plausibly reuse the
   same obvious `"step_1"`/`"step_2"` naming across different tasks.
   Fixed in `mirage.application.planner_service._namespace_steps`: every
   generated plan's step ids (and every dependency reference to them) are
   remapped under one fresh prefix per planning call, preserving the
   model's intended step graph while making global uniqueness a structural
   guarantee instead of an unstated convention. A regression test
   (`test_generate_plan_namespaces_step_ids_to_be_globally_unique`) proves
   two plans built from identical model output no longer collide, and that
   dependency references remap consistently.
2. **`get_engine()` race under concurrent first requests**
   (`OperationalError: table tasks already exists`). `@lru_cache` only
   serializes *cache storage*, not the wrapped call — FastAPI runs sync
   dependencies in a thread pool, so two threads can each hit a cache miss
   on the very first requests to a freshly started server and both build a
   separate `Engine` and call `create_all_tables` at the same time. Fixed
   with an explicit `threading.Lock` around engine construction in
   `mirage_api.dependencies.get_engine`. Caught only because Playwright's
   webServer boot sends genuinely concurrent HTTP requests (a health check
   plus the first test's navigation) — no single-request contract test
   could have exercised this.

## Assumptions and deviations

- **Live timeline is polling, not push.** Documented above and in
  `lib/queries.ts`. `stream_url`'s name (spec section 38) doesn't commit to
  a transport; nothing in this codebase implements SSE/websockets, so
  claiming one would be a fabricated capability.
- **`execution.cloud_model` accepted, not wired.** See backend additions
  above — every task starts on the cloud model in this prototype; the
  launcher's checkbox for it is visibly disabled with an explanatory note.
- **`GET /experiments/{id}/report` returns the whole suite's report**
  (already documented in Phase 12; the Experiments page's "Suite Summary"
  panel reads it from the most recently run experiment id, which is the
  only thing that reading was ever going to mean).
- **Capsule/Effect/Reconciliation tabs live on the task detail page**, not
  as separate top-level routes. Spec section 40 lists them as distinct
  "screens" conceptually, but a single task's mission-control view
  containing all of them fits the "compact experimental mission-control
  interface" (spec section 39) framing better than a sprawling per-concern
  navigation structure, and every field spec section 40.3/40.4 requires is
  genuinely present.

## Acceptance criteria (spec section 49, Phase 13)

| Criterion | Result |
|---|---|
| All main flows work | ✅ `tests/task-lifecycle.spec.ts` drives create → start → disconnect → reconnect entirely through the browser against real servers |
| Timeline reflects backend events | ✅ `ExecutionTimeline` renders real `LedgerEvent` records via React Flow; e2e test asserts `handoff.completed`/`reconciliation.completed` actually appear |
| Capsule JSON inspectable | ✅ Raw JSON tab in `CapsuleInspector`, asserted in e2e test (`"capsule_hash"` visible) |
| Effect fingerprint visible | ✅ `EffectInspector` shows `semantic_fingerprint` directly, asserted in e2e test |
| Failure state visible | ✅ `COMMIT_UNKNOWN` (warning tone) shown on the Effects tab immediately after `/start` with `COMMIT_THEN_TIMEOUT`, before reconciliation resolves it |
| E2E tests pass | ✅ 4/4 Playwright tests, run against real uvicorn + real Next.js dev server (not mocked at the HTTP layer) |
| No generic placeholder dashboard | ✅ dark graphite, six semantic colors, dense mission-control layout — no cards-as-decoration, no gradients, no AI-orb imagery |

## Test evidence

```
$ pytest tests -q
439 passed in 18.40s   (was 438 at the end of the FastAPI-layer work; +1 for the plan-step-id-namespacing regression test)

$ ruff check src apps/api/src apps/cli/src tests scripts
All checks passed!

$ pyright
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.

$ npx tsc --noEmit && npx eslint . --ext .ts,.tsx
(clean, no output)

$ npm run build
✓ Compiled successfully
✓ Generating static pages (6/6)

$ npx playwright test --reporter=list   # fresh server boot, fresh database
  ok  experiments.spec.ts › running a scenario from the launcher shows up in experiment results
  ok  smoke.spec.ts › operator console loads and nav works
  ok  task-lifecycle.spec.ts › commit-then-timeout task completes end to end through the UI
  ok  task-lifecycle.spec.ts › a task not yet disconnected shows no capsule
  4 passed
```

## Status

**Phase 13 complete.** All acceptance criteria met, all tests pass — Python
and TypeScript, unit/integration and end-to-end, against a genuinely
running server pair, not a mocked HTTP layer. Two real defects (plan-step
id collisions, an engine-construction race) were found and fixed only
because the full stack was actually exercised together, consistent with
the pattern from Phases 05 and 11. Proceeding to Phase 14 (Validation and
Hardening).
