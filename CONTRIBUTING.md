# Contributing

This is a phase-driven prototype build. Before making changes:

1. Read `MIRAGE_MASTER_IMPLEMENTATION_SPEC.md` in full.
2. Read `CLAUDE.md` for the non-negotiable rules and invariants.
3. Identify which implementation phase (spec section 49) your change belongs to.

## Workflow

1. Make the smallest correct change that satisfies the phase's acceptance
   criteria.
2. Add or update tests in the matching `tests/` subdirectory
   (`unit`, `integration`, `property`, `scenarios`, `adversarial`, `replay`,
   `api`, `e2e`).
3. Run `make lint`, `make typecheck`, and the relevant `make test-*` target.
4. Update the corresponding `docs/implementation/PHASE_XX_*.md` file and any
   architecture docs affected by contract changes.
5. Only commit once tests pass.

## Code layout rules

- `src/mirage/domain/` must not import FastAPI, SQLAlchemy, the Anthropic SDK,
  the Ollama client, or any frontend code. See `CLAUDE.md`.
- Provider-specific logic (Anthropic, Ollama) lives only in
  `src/mirage/models/`.
- Tools are only ever invoked through
  `src/mirage/execution/tool_gateway.py` — never directly by a model adapter.

## Commit style

Small, phase-scoped commits. Do not bundle unrelated phases into one commit.
