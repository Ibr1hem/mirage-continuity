# Phase 00 — Repository Foundation: Completion Report

## Audit (repository state before this phase)

The repository contained only `MIRAGE_MASTER_IMPLEMENTATION_SPEC.md`. No git
repository, no source, no tooling. This phase established everything else.

## What was built

- Git repository initialized (`main` branch).
- Full directory structure per spec section 8 (`apps/`, `src/mirage/*`,
  `tests/*`, `docs/*`, `fixtures/*`, `artifacts/*`, `scripts/`).
- `pyproject.toml`: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic,
  httpx, Tenacity, structlog, Anthropic SDK, pytest/Hypothesis/Ruff/Pyright
  as dev extras. Ruff and Pyright configured. Coverage configured to target
  `src/mirage/domain` at ≥90% (enforced starting Phase 01).
- Frontend workspace: `pnpm-workspace.yaml`, root `package.json`, and
  `apps/web` scaffolded with Next.js 14 (App Router), TypeScript strict mode,
  Tailwind CSS (with cloud/local/canonical/conflict color tokens per spec
  section 39), and Playwright configured (`apps/web/playwright.config.ts`,
  smoke test in `apps/web/tests/smoke.spec.ts`). `@tanstack/react-query`,
  `reactflow`, and `zod` are installed as dependencies for later phases.
- `.env.example` with every variable from spec section 51.
- `Makefile` implementing all commands from spec section 50.
- `CLAUDE.md` reproducing the 20 mandatory rules (spec section 48) plus the
  architecture/invariant summary implementers need without re-reading the
  full spec every time.
- `README.md`, `LICENSE` (MIT), `SECURITY.md`, `CONTRIBUTING.md`.
- Minimal `docker-compose.yml` for local dev convenience (not a production
  topology — no Kubernetes, per prime directive).
- Logging: `mirage.observability.logging` (structlog, JSON renderer, secret
  redaction processor wired in from `mirage.security.redaction`).
- Config: `mirage.config.settings.MirageSettings` (pydantic-settings) reading
  every env var in spec section 51; re-exported by `apps/api/src/mirage_api/config.py`.
- Minimal FastAPI app (`apps/api/src/mirage_api/main.py`) with a single
  `/api/v1/health` route, enough to prove the backend imports and runs — the
  full router set (`tasks`, `experiments`, `system`, dev routes) is Phase 12
  scope and is intentionally not built yet.
- Minimal CLI entry point (`apps/cli/src/mirage_cli/__main__.py`).
- `scripts/verify_repository.py`: checks required files/dirs exist, `.env`
  is not tracked by git, and the domain package never imports forbidden
  infrastructure modules (FastAPI, SQLAlchemy, Anthropic, Ollama, httpx,
  uvicorn). This check becomes meaningful once Phase 01 adds domain code and
  will be re-run at the end of every subsequent phase.
- Core docs: `docs/invention/{INVENTION_NUCLEUS,CLAIM_HYPOTHESES,
  PRIOR_ART_BOUNDARIES,PATENT_EVIDENCE_INDEX}.md`,
  `docs/architecture/{SYSTEM_ARCHITECTURE,DOMAIN_MODEL,STATE_MACHINES,
  DATA_MODEL}.md`, `docs/architecture/ADR/0001-modular-monolith.md`,
  `docs/experiments/{EXPERIMENT_PROTOCOL,BASELINES,FAILURE_SCENARIOS,
  METRICS}.md`, `docs/security/{THREAT_MODEL,SAFETY_BOUNDARIES}.md`. These
  are living documents updated as each phase lands; none contain fabricated
  results.

## Assumptions and deviations

- `apps/web/tests/` (Playwright specs, colocated with the Next app) is used
  as the actual Playwright `testDir`; the top-level `tests/e2e/` directory
  from spec section 8 is kept as a pointer (`tests/e2e/README.md`) rather
  than a duplicate Python package, since Playwright specs are TypeScript,
  not pytest.
- `pyproject.toml` targets exactly Python 3.12.x (`>=3.12,<3.13`) to match
  the spec's stated target and the interpreter available in this
  environment (3.12.10).
- Installed into a project-local virtualenv (`.venv/`, gitignored) rather
  than system Python, for isolation. `make setup` still works with any
  active Python/pip.
- No live Anthropic/Ollama calls were made or are needed for this phase;
  `ANTHROPIC_API_KEY` is unset in this environment, which is expected and
  handled (settings default to `None`/documented defaults).

## Acceptance criteria (spec section 49, Phase 00)

| Criterion | Result |
|---|---|
| Backend imports successfully | ✅ `python -c "import mirage; import mirage_api.main"` |
| Frontend builds successfully | ✅ `pnpm build` in `apps/web` — static export of `/` succeeds |
| Ruff passes | ✅ `ruff check src apps/api/src apps/cli/src tests` — all checks passed |
| Type checking passes | ✅ `pyright src apps/api/src apps/cli/src` — 0 errors; `tsc --noEmit` in `apps/web` — 0 errors |
| Pytest runs | ✅ 5/5 tests passed (`tests/unit/test_bootstrap.py`) |
| Playwright is configured | ✅ `apps/web/playwright.config.ts`, smoke spec present, `@playwright/test` installed |
| No secrets committed | ✅ `.env` is gitignored and not tracked; `.env.example` has empty secret values |
| Repository verification script passes | ✅ `python scripts/verify_repository.py` → "Repository verification passed." |

## Test evidence

```
$ pytest tests -q
5 passed in 0.32s

$ ruff check src apps/api/src apps/cli/src tests
All checks passed!

$ pyright src apps/api/src apps/cli/src
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.

$ pnpm build   (apps/web)
✓ Compiled successfully
✓ Generating static pages (4/4)
```

## Status

**Phase 00 complete.** All acceptance criteria met, all tests pass. Proceeding
to Phase 01 (Domain Kernel).
