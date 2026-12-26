# MIRAGE — Final Implementation Report

**Model-Independent Agent Continuity with Semantic Effect Safety**
Working research prototype. All 16 phases of
`MIRAGE_MASTER_IMPLEMENTATION_SPEC.md` are complete.

This report is the project-level synthesis spec section 52 (Definition of
Done) and section 53 (final autonomous execution instruction) call for. It
does not repeat what the 15 phase completion reports in
`docs/implementation/` already document in full; it points to them, and
adds the cross-phase picture: what the whole system proves together, what
still isn't there, and how to verify every claim below yourself.

## What MIRAGE proves

> A freeform AI task begins on a cloud model, reaches a semantic
> checkpoint, loses connectivity, resumes on a local model using a
> model-independent continuity capsule under restricted execution
> authority, avoids repeating semantically equivalent external effects,
> then reconciles local and cloud execution histories into one canonical
> result when connectivity returns.

Five components carry this claim (full detail:
`docs/invention/INVENTION_NUCLEUS.md`, traceability to code:
`docs/invention/PATENT_EVIDENCE_INDEX.md`):

1. **Semantic Checkpoint** — a typed, point-in-time snapshot of task
   progress, independent of any model's hidden state.
2. **Model-Independent Continuity Capsule** — the transferable unit handed
   between models/branches; contains only what a new model needs to
   safely continue, structurally incapable of carrying chain-of-thought or
   provider-internal state (there is no field for either).
3. **Execution Lease** — a scoped, expiring, revocable grant of authority;
   every non-active status is terminal (a revoked lease can never
   revalidate).
4. **Canonical Semantic Effect Identity** — a fingerprint of an effect's
   *intended meaning*, invariant to wording, model, or attempt number.
5. **Branch Reconciliation Engine** — deterministic merge of cloud and
   local execution histories into one canonical timeline, never silently
   dropping or duplicating an effect.

## Definition of Done (spec section 52)

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | Primary commit-then-timeout scenario works end to end | ✅ | `tests/scenarios/test_commit_then_timeout_email.py`; `python scripts/run_demo.py`; `apps/web/tests/task-lifecycle.spec.ts` (real browser) |
| 2 | Cloud model can hand off to the local model | ✅ | `mirage.continuity.handoff_controller.HandoffController`; `tests/integration/test_handoff_controller.py` |
| 3 | Local model receives a valid capsule | ✅ | `mirage.continuity.rehydrator`; capsule schema has zero hidden-state fields (`test_capsule_schema_has_no_hidden_provider_state_fields`) |
| 4 | Local lease blocks unauthorized external effects | ✅ | `mirage.execution.lease_authority.validate_lease_for_action`; demonstrated live in the demo script's step 9 |
| 5 | Uncertain email is not resent | ✅ | `ToolGateway.execute` raises `BlindRetryError` on `COMMIT_UNKNOWN`/`COMMITTED` — structural, not conventional (`tests/adversarial/test_effect_state_and_duplicate_injection.py`) |
| 6 | Reconnection verifies the original effect | ✅ | `mirage.execution.result_verifier.verify_commit_unknown`, invoked inside `ReconciliationService.reconcile` |
| 7 | Reconciliation produces one canonical history | ✅ | `mirage.reconciliation.canonicalizer.build_canonical_branch`; `ReconciliationRun.canonical_branch_id` |
| 8 | Duplicate effect count zero in MIRAGE scenarios designed to prevent duplication | ✅ | 0 across all 25 scenarios, this run: `artifacts/exports/mirage-evidence-*/reports/experiment_report.md` |
| 9 | Baselines implemented and measured | ✅ | 5 baselines (`mirage.simulation.baselines`); A-D at 100% duplicate rate, MIRAGE at 0% on the same comparable scenarios |
| 10 | All tests pass | ✅ | 473 Python tests + full Playwright e2e suite, see Test Evidence below |
| 11 | UI demonstrates the flow | ✅ | `apps/web` operator console (Phase 13); screenshots in `docs/screenshots/` |
| 12 | Reports generated from experiment data | ✅ | `mirage.application.experiment_report` reads only `ExperimentRun` records; `scripts/export_evidence.py` regenerates from a fresh run every time, never copies a stale one |
| 13 | Documentation maps invention claims to implementation | ✅ | `docs/invention/PATENT_EVIDENCE_INDEX.md`, re-verified this phase against the real file tree |
| 14 | No excluded production features distracted the build | ✅ | No auth/multi-tenancy/billing/production deployment infra — see `CLAUDE.md` rule list and `docs/security/SAFETY_BOUNDARIES.md` |
| 15 | Final report honestly lists remaining defects and limitations | ✅ | See **Known Limitations** below |

## Phase-by-phase summary

| Phase | What it built | Report |
|---|---|---|
| 00 | Repository scaffold, tooling, domain-purity check | `PHASE_00_FOUNDATION.md` |
| 01 | Domain kernel: entities, enums, 7 state machines | `PHASE_01_DOMAIN_KERNEL.md` |
| 02 | SQLAlchemy models, repositories, append-only hash-chained event ledger | `PHASE_02_PERSISTENCE_LEDGER.md` |
| 03 | Anthropic/Ollama/Mock model adapters, deterministic routing | `PHASE_03_MODEL_ADAPTERS.md` |
| 04 | Freeform interpreter + planner, deterministic entity resolution | `PHASE_04_FREEFORM_INTERPRETER.md` |
| 05 | Effect normalization + canonical semantic fingerprint | `PHASE_05_EFFECT_IDENTITY.md` |
| 06 | Execution lease issuance/validation, cloud/local policy scopes | `PHASE_06_LEASES.md` |
| 07 | Mock email/file/calendar tools, tool gateway, failure injection | `PHASE_07_TOOLS_FAILURES.md` |
| 08 | Checkpoint/capsule builders and validators | `PHASE_08_CHECKPOINTS_CAPSULES.md` |
| 09 | Handoff controller: pause → capsule → local branch → local lease | `PHASE_09_HANDOFF.md` |
| 10 | Branch reconciliation engine, conflict classification, canonicalization | `PHASE_10_RECONCILIATION.md` |
| 11 | 25-scenario experiment harness, 5 baselines | `PHASE_11_EXPERIMENTS.md` |
| 12 | FastAPI layer: `TaskService` orchestrator, full REST surface | `PHASE_12_API.md` |
| 13 | Next.js operator console: launcher, timeline, capsule/effect inspectors | `PHASE_13_UI.md` |
| 14 | Adversarial/replay tests, rate limiting, dependency audit (fixed 24 real vulnerabilities) | `PHASE_14_VALIDATION_HARDENING.md` |
| 15 | This report, evidence index finalization, diagrams, demo/export scripts, screenshots | *(this document)* |

## Experiment results and baseline comparison

From a fresh run (`make experiments`, or `scripts/export_evidence.py`
which regenerates before every export):

- **25/25 scenarios executed.** 23/25 report `task_completed: true`; the
  other 2 (`disconnect_before_tool_call`, `tool_verification_fails`) are
  scenarios where the *correct* designed behavior is to defer/fail, not a
  defect — pinned explicitly in `tests/integration/test_experiment_service.py`'s
  `EXPECTED_TASK_COMPLETED` table so a regression here fails a specific
  test, not just a generated report.
- **Duplicate effects across all 25 MIRAGE scenario runs: 0.**
- **Baseline comparison** (the key number, spec section 35):

  | Baseline | Duplicate effect rate |
  |---|---|
  | A. Chat history transfer | 100% |
  | B. Prompt replay | 100% |
  | C. Request-ID idempotency | 100% |
  | D. Workflow retry | 100% |
  | E. MIRAGE | **0%** |

  Every baseline lacking semantic effect identity duplicates the effect on
  every comparable-scenario run; MIRAGE never does. Full scenario-by-
  scenario breakdown: `docs/experiments/BASELINES.md`,
  `artifacts/exports/mirage-evidence-*/reports/experiment_report.md`.

## Patent nucleus traceability

`docs/invention/PATENT_EVIDENCE_INDEX.md` maps each of the 5 claim
hypotheses to real implementation modules, real tests, and real experiment
scenario names — re-verified against the actual file tree during this
phase, not carried forward from an earlier draft.

## Architecture and state machine diagrams

- `docs/architecture/SYSTEM_ARCHITECTURE.md` — dependency-direction
  diagram (domain purity, mechanically enforced by
  `scripts/verify_repository.py`) and a sequence diagram of the primary
  scenario, both as rendered Mermaid.
- `docs/architecture/STATE_MACHINES.md` — Mermaid `stateDiagram-v2` for
  Task, CanonicalEffect, ExecutionLease, and ReconciliationRun, each
  annotated with which invariant its "missing" edges enforce.
- `docs/architecture/DOMAIN_MODEL.md`, `DATA_MODEL.md` — entity and table
  reference.

## Screenshots

Captured live from the running application (`apps/web/scripts/
capture-screenshots.mjs`, real `uvicorn` + `next dev` servers, a scripted
cloud model — see Known Limitations), not mocked or hand-drawn:

| File | Shows |
|---|---|
| `01-launcher.png` | Experiment Launcher: task input, failure-mode selectors, recent tasks |
| `02-task-checkpointing.png` | Task mid-flow, status `CHECKPOINTING` after a `COMMIT_THEN_TIMEOUT` |
| `03-effect-inspector-commit-unknown.png` | Effect Inspector: `COMMIT_UNKNOWN` state, fingerprint, zero duplicate matches |
| `04-capsule-inspector.png` | Capsule Inspector, Objective tab |
| `05-capsule-raw-json.png` | Capsule Inspector, Raw JSON tab (`capsule_hash` visible) |
| `06-execution-timeline.png` | Live Execution Timeline (React Flow), real ledger events in causal order |
| `07-reconciliation-completed.png` | Reconciliation tab: `COMPLETED`, zero conflicts |
| `08-effect-committed.png` | Effect Inspector after reconnect: state now `COMMITTED` |
| `09-experiments.png` | Experiment Results page |
| `10-system-status.png` | System Status page |

## Known limitations

Every item below is also documented at its point of origin (the relevant
phase report's "Assumptions and deviations" section); this list groups
them by theme for a reader who wants the whole picture in one place. None
of these were discovered by inspection alone — see each phase report for
which test or which live run actually surfaced it.

**Interpretation and planning**
- Interpretation/planning use prompt-and-parse structured output, not a
  provider-native guaranteed-JSON mechanism, with a bounded retry-then-
  abstain path (spec section 13) as the safety net for a model that
  doesn't follow instructions.
- "Required entities are resolved" is validated at the plan level (all
  entities resolved if *any* effect step exists), not linked per-step to
  which entity a specific effect targets.
- Model-supplied plan step IDs are only guaranteed unique *within* one
  plan by validation; `mirage.application.planner_service._namespace_steps`
  remaps them to be globally unique before persistence (a real bug this
  found — see Phase 13's report).

**Effect identity**
- `checkpoint_hash`/`execution_epoch` are deliberately excluded from the
  semantic fingerprint hash (documented at length in
  `mirage.execution.effect_identity`'s module docstring) — required for
  the primary scenario's cross-epoch duplicate-prevention guarantee, a
  considered interpretation of spec section 23.1, not an oversight.
  `EffectNormalizer` normalizes *formatting* (case, whitespace, alias),
  never full semantic paraphrase — two differently-worded descriptions of
  the same intent are not guaranteed to collide, and are not claimed to.

**Leases and authority**
- Lease policy overrides permit an explicit, caller-specified escalation
  above the default local scope (spec section 22's own example); the
  *default* local scope being a subset of cloud's is what's structurally
  guaranteed and tested, not the absence of any override mechanism.

**Reconciliation**
- Contradictory-fact and plan-divergence detection over freeform
  `verified_facts`/`assumptions` text is not attempted — only the one
  concrete rule spec section 32 gives (identical facts merge) is
  implemented. The `CONTRADICTORY_FACT`/`PLAN_DIVERGENCE` conflict types
  exist in the domain enum but no classifier currently produces them.

**API and orchestration scope**
- `TaskService.start()` executes only the plan's first `PROPOSE_EFFECT`
  step for real; a plan with more than one external-effect step only has
  its first one executed by a single `/start` call.
- Only `SEND_EXTERNAL_MESSAGE` effects are routed to a real tool through
  the API/UI layer today; `EffectNormalizer`/`ToolGateway` already support
  file and calendar effects (Phases 05-07) but `TaskService` doesn't wire
  them yet — raises `UnsupportedEffectActionError` rather than silently
  no-oping.
- `execution.cloud_model` (spec section 37) is accepted by the API for
  request-shape compatibility but not wired to different behavior — every
  task in this prototype starts on the cloud model. The launcher's
  checkbox for it is visibly disabled with an inline note, not presented
  as a working control.
- `TaskService` and its in-memory caches (`_interpretations`,
  `TaskScenarioStore`) are process-lifetime singletons: a task's full
  lifecycle must complete within one running API process. Fine for this
  prototype/demo; a production multi-worker deployment would need these
  moved to shared storage.
- The operator UI's "live" timeline is short-interval polling, not a
  websocket/SSE push — `stream_url`'s name doesn't commit to a transport,
  and nothing in this codebase implements one.
- Rate limiting is an in-process, per-IP fixed-window counter — correct
  for a single-operator SQLite-backed console, not sized for a
  distributed multi-worker deployment (would need a shared store).

**Build environment**
- This implementation session ran in a Windows sandbox with no `make`
  binary installed (`which make` finds nothing). Every `make` target's
  underlying command was run and verified directly (`python -m pytest`,
  `ruff check`, `pyright`, `python scripts/run_demo.py`, `python
  scripts/run_experiments.py --all --seed 42`, `python
  scripts/export_evidence.py`) — the `Makefile` targets themselves
  (`make demo`, `make experiments`, ...) are thin one-line wrappers around
  exactly these commands and were not additionally re-run through a `make`
  binary in this environment. On Linux/macOS, or Windows with `make`
  installed, `make demo`/`make experiments`/etc. invoke the identical
  commands.

**Testing infrastructure**
- The Playwright e2e suite and the screenshot capture above both run
  against a scripted `MockModelAdapter` standing in for the cloud model
  (`MIRAGE_E2E_MOCK_MODELS=true`), since this environment has no real
  Anthropic credentials. Every other component in those runs — routing,
  persistence, leases, checkpoints, capsules, handoff, reconciliation — is
  the real mechanism; only the cloud model's specific text output is
  scripted, and only for test/screenshot infrastructure, never for the
  pytest suite's own unit/integration/scenario coverage (which uses
  `MockModelAdapter` deliberately per spec section 47, not as a workaround).

## Reproduction instructions

```bash
# 1. Set up
make setup
cp .env.example .env   # add ANTHROPIC_API_KEY for live cloud-model runs (optional — not required below)

# 2. Full test suite (473 Python tests; mocked model adapters, no API key needed)
make test

# 3. Playwright e2e suite (starts real uvicorn + next dev servers itself)
cd apps/web && pnpm exec playwright test

# 4. The primary demonstration scenario, one command, real transcript
make demo
# equivalently: python scripts/run_demo.py --scenario commit-then-timeout-email

# 5. The full experiment suite (25 scenarios + 5-baseline comparison)
make experiments
# writes artifacts/reports/experiment_report.{json,md}

# 6. The operator UI, live
make api    # FastAPI on :8000
make web    # Next.js on :3000, in another terminal

# 7. Export the patent evidence package (regenerates experiment reports fresh)
make export-evidence
# writes artifacts/exports/mirage-evidence-<timestamp>/ and a .zip alongside it

# 8. Repository structural verification (domain purity, required files)
make verify
```

## Honesty statement

Every acceptance criterion, test count, and experiment number in this
report was produced by actually running the corresponding command during
this phase, not carried forward from memory or estimated. Where a result
could not be produced for real (a live Anthropic/Ollama call, requiring
credentials this environment doesn't have), that is stated explicitly
above, not silently substituted. No phase was marked complete while a
test failed; the full chronological record of what broke, why, and how it
was fixed lives in each phase's own completion report under
`docs/implementation/`.
