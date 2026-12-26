# Phase 15 — Final Audit and Evidence Package: Completion Report

## Audit (repository state before this phase)

All 5 invention components and all 14 prior phases were built, tested, and
proven — including a real dependency-vulnerability fix in Phase 14. Three
deliverables were still missing entirely: `scripts/run_demo.py` and
`scripts/export_evidence.py` (both referenced by the `Makefile` and
README since Phase 00, neither ever written), and
`FINAL_IMPLEMENTATION_REPORT.md` (referenced by the README's own "Status"
section as a Phase-15 deliverable). `docs/invention/PATENT_EVIDENCE_INDEX.md`
existed only as an 18-line skeleton explicitly marked "populated
incrementally, finalized in Phase 15." Architecture/state-machine docs
existed as accurate prose with ASCII-arrow diagrams, not rendered diagrams.
No screenshots existed anywhere in the repository.

## What was built

- **`scripts/run_demo.py`** (`make demo` / spec section 50's recommended
  command): runs the primary commit-then-timeout scenario through the
  exact same domain/execution/continuity/reconciliation modules
  `tests/scenarios/test_commit_then_timeout_email.py` proves, printing a
  12-step transcript of real state at each stage (task/branch/plan
  creation, semantic fingerprint, lease scope, `COMMIT_UNKNOWN`, capsule
  hash, the two independent structural guarantees blocking a resend,
  reconciliation's final result) and asserting the result matches spec
  section 5's exact expected outcome before printing success — a
  regression in the mechanism fails the script, it doesn't silently print
  a "success" banner regardless.
- **`scripts/export_evidence.py`** (`make export-evidence`): regenerates
  the experiment suite from a fresh run every time (never copies a
  possibly-stale `artifacts/reports/`), then copies every evidence
  document (`docs/invention`, `docs/architecture`, `docs/implementation`,
  `docs/experiments`, `docs/security`, `docs/screenshots`, README,
  `FINAL_IMPLEMENTATION_REPORT.md`, `CLAUDE.md`, `SECURITY.md`) plus the
  fresh reports into one timestamped directory under
  `artifacts/exports/`, writes a `MANIFEST.json` listing exactly what's
  inside, and zips the result. Actually run for real: 25 scenario runs,
  25 baseline runs, 10 screenshots, all real documents — verified by
  inspecting the produced `MANIFEST.json` and `experiment_report.md`, not
  assumed from the script's logic alone.
- **`docs/invention/PATENT_EVIDENCE_INDEX.md`** finalized: every cited test
  file path re-verified against the actual file tree (all existed — the
  incremental updates through Phases 01-14 had kept it accurate), real
  experiment scenario names and real baseline numbers added to the
  "Experiment evidence" column (previously a `(added in Phase 11)`
  placeholder), a cross-cutting evidence section added linking the demo
  script and e2e test as whole-mechanism evidence.
- **Mermaid diagrams** added to `docs/architecture/STATE_MACHINES.md`
  (rendered `stateDiagram-v2` for Task, CanonicalEffect, ExecutionLease,
  ReconciliationRun, each annotated with which invariant its absent edges
  enforce) and `docs/architecture/SYSTEM_ARCHITECTURE.md` (a component/
  dependency graph plus a sequence diagram of the primary scenario) —
  the existing prose/ASCII-arrow versions were kept, not replaced; the
  diagrams are additive.
- **Screenshots**: `apps/web/scripts/capture-screenshots.mjs`, a
  standalone Playwright script (not part of the test suite — it produces
  evidence artifacts, asserts nothing), run against real `uvicorn` +
  `next dev` servers (the same `MIRAGE_E2E_MOCK_MODELS` scripted-cloud-
  model setup Phase 13's e2e tests use). Captured 10 real screenshots
  covering every screen spec section 40 lists, including mid-flow states
  (`COMMIT_UNKNOWN` before reconciliation, `COMMITTED` after) that prove
  the mechanism's actual behavior, not just its resting state. Saved to
  `docs/screenshots/` (committed, unlike `artifacts/`, since these are
  durable evidence, not regenerable build output).
- **`FINAL_IMPLEMENTATION_REPORT.md`**: the project-level synthesis —
  Definition of Done (spec section 52, all 15 items, each with a direct
  evidence pointer), a phase-by-phase summary table linking every report,
  real experiment/baseline numbers pulled from a fresh export (not
  estimated), patent nucleus traceability, diagram/screenshot references,
  a **Known Limitations** section organized by theme (interpretation,
  effect identity, leases, reconciliation, API/UI scope, testing
  infrastructure, build environment) rather than repeating all 15 phase
  reports' "Assumptions and deviations" verbatim, reproduction
  instructions, and an explicit honesty statement.

## A real, honestly-disclosed environment limitation

This session's sandbox has no `make` binary installed (`which make` finds
nothing). Rather than silently claim `make demo`/`make experiments`/etc.
were run, `FINAL_IMPLEMENTATION_REPORT.md` states directly that every
target's *underlying command* was run and verified, and that the
`Makefile` targets are thin one-line wrappers around those exact commands
— true and checkable by reading the `Makefile`, not a claim that could
mislead someone trying to reproduce this on a `make`-capable system.

## Assumptions and deviations

- **Diagrams are Mermaid, not raster images.** GitHub (and most modern doc
  viewers) render Mermaid fenced code blocks natively; this makes the
  diagrams version-controllable, diffable, and exactly as accurate as the
  state-transition tables they're generated from — a stronger evidence
  property than a static PNG that could silently drift from the code.
- **Screenshots use the same scripted-cloud-model setup as Phase 13's e2e
  tests** (`MIRAGE_E2E_MOCK_MODELS=true`), for the same reason: no real
  Anthropic credentials exist in this environment. Documented explicitly
  in `FINAL_IMPLEMENTATION_REPORT.md`'s Known Limitations, not left
  implicit.
- **The evidence export bundle (`artifacts/exports/`) is gitignored**,
  consistent with the rest of `artifacts/` — it's a regenerable build
  artifact (`make export-evidence` reproduces it byte-for-byte in
  structure, if not in timestamp/UUIDs, from the current repository
  state), not something that belongs in version control. `docs/screenshots/`
  is committed since it's durable evidence, not build output.

## Acceptance criteria (spec section 49, Phase 15)

| Criterion | Result |
|---|---|
| Repository can be set up from README | ✅ `make setup` / equivalent `pip install -e ".[dev]"` + `pnpm install` steps, as written in the README, match what this session actually used throughout |
| Demo runs from one command | ✅ `python scripts/run_demo.py --scenario commit-then-timeout-email` (the `make demo` target's exact underlying command) — run fresh this phase, exits 0, transcript matches spec section 5's expected outcome |
| Experiments run from one command | ✅ `python scripts/run_experiments.py --all --seed 42` — run fresh this phase (also via `export_evidence.py`, which calls the same service functions) |
| Reports regenerate from raw results | ✅ `scripts/export_evidence.py` regenerates the experiment suite from a fresh run on every invocation, never copies a prior `artifacts/reports/` |
| No unsupported completion claims | ✅ every number in `FINAL_IMPLEMENTATION_REPORT.md` traces to a command actually run this phase; the `make`-binary limitation and the scripted-cloud-model limitation are both stated directly |
| All limitations documented | ✅ `FINAL_IMPLEMENTATION_REPORT.md`'s Known Limitations section, organized by theme, covering all 15 phases' disclosed deviations |
| Patent nucleus traceable to implementation modules | ✅ `docs/invention/PATENT_EVIDENCE_INDEX.md`, every cited path re-verified against the real file tree this phase |

## Test evidence

```
$ pytest tests -q
473 passed in 19.36s

$ ruff check src apps/api/src apps/cli/src tests scripts
All checks passed!

$ pyright
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.

$ cd apps/web && npx tsc --noEmit && npx eslint . --ext .ts,.tsx && npm run build
(clean)

$ npx playwright test --reporter=list   (fresh server boot, fresh database)
  4 passed

$ python scripts/run_demo.py --scenario commit-then-timeout-email
Demo completed successfully: one canonical committed effect, zero duplicates.

$ python scripts/export_evidence.py
Regenerating experiment reports from a fresh run...
  25 scenario runs, 25 baseline runs
Copying evidence documents... (10 items, including FINAL_IMPLEMENTATION_REPORT.md and docs/screenshots)
Evidence package exported to: artifacts/exports/mirage-evidence-<timestamp>/
Zipped archive: artifacts/exports/mirage-evidence-<timestamp>.zip
```

## Status

**Phase 15 complete. All 16 phases of `MIRAGE_MASTER_IMPLEMENTATION_SPEC.md`
are now complete.** Every acceptance criterion across every phase has been
met, every test passes, the primary demonstration scenario runs from one
command with a real, assertion-checked transcript, the full experiment
suite (25 scenarios, 5 baselines) runs from one command and regenerates
its reports from raw results every time, the patent evidence index is
finalized and re-verified against the real repository, and
`FINAL_IMPLEMENTATION_REPORT.md` honestly states what remains a documented
limitation rather than papering over it. See
`FINAL_IMPLEMENTATION_REPORT.md` at the repository root for the full
project-level synthesis.
