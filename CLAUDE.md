# CLAUDE.md — MIRAGE Implementation Rules

This file governs how Claude Code (or any implementer) must work in this repository.
It is derived from `MIRAGE_MASTER_IMPLEMENTATION_SPEC.md`, which is the canonical
source of truth. If this file and the spec ever disagree, the spec wins.

## Mandatory rules

1. Read `MIRAGE_MASTER_IMPLEMENTATION_SPEC.md` fully before coding.
2. Create a repository audit before implementation (see `docs/implementation/` phase
   reports for the audit performed at the start of each phase).
3. Build one phase at a time, in order. Do not skip ahead.
4. Run tests after every phase. A phase is not done until its tests pass.
5. Do not silently weaken the invariants in spec section 3.
6. Do not replace missing logic with fake stubs.
7. Do not label mocked behavior as production behavior — mocked tools and models
   must be clearly named (`mock_email`, `MockModelAdapter`, etc.) and documented as such.
8. Do not implement excluded enterprise features (spec section 0 and 4.2): no
   multi-tenancy, billing, Kubernetes, Kafka, real Gmail/payments/calendar accounts,
   general agent marketplace, Neo4j, Elasticsearch, Redis.
9. Do not allow models to call tools directly. All tool access goes through the
   Tool Gateway (`src/mirage/execution/tool_gateway.py`).
10. Do not collapse `COMMIT_UNKNOWN` into `FAILED`. It is a distinct terminal-ish
    state that requires verification or explicit compensation.
11. Do not retry uncertain (`COMMIT_UNKNOWN`) effects blindly — no automatic retry
    without a verification step.
12. Do not create untyped JSON blobs where typed Pydantic models are required.
13. Keep provider SDKs (Anthropic, Ollama) outside the domain layer. The domain
    package (`src/mirage/domain/`) must never import `anthropic`, `httpx`,
    `sqlalchemy`, `fastapi`, or any infrastructure adapter.
14. Add tests before marking each phase complete.
15. Update documentation with every contract change (domain fields, API shapes,
    state machines).
16. Preserve deterministic experiment seeds — every experiment/failure-injection
    run must be reproducible from a seed.
17. Record all assumptions in the relevant phase report under `docs/implementation/`.
18. Stop and produce a failure report if a required dependency cannot be installed.
19. Never claim the system is complete if tests fail.
20. At the end, run the full validation suite and produce
    `FINAL_IMPLEMENTATION_REPORT.md`.

## Architecture rules (spec section 7)

Dependency direction is one-way:

```
Domain  ←  Application  ←  Infrastructure/Adapters  ←  API/CLI/UI
```

`src/mirage/domain/` may only depend on the Python standard library and Pydantic
value objects it defines itself. It must never import FastAPI, SQLAlchemy, the
Anthropic SDK, the Ollama client, or frontend code.

## Non-negotiable invariants

See spec section 3 for the full list of 20 invariants. The five most
operationally important, repeated here because they are easy to violate by
accident:

- No external effect may execute without a logical action identity, an effect
  record, and a valid execution lease.
- A model may propose actions but may never directly execute tools.
- `COMMIT_UNKNOWN` must never be treated as `FAILED`, and must never trigger a
  blind retry.
- A revoked lease can never become valid again; a stale checkpoint cannot
  authorize execution in a newer causal epoch.
- Equivalent semantic effects must resolve to one canonical effect identity;
  conflicting irreversible effects must never be silently merged.

## Definition of done for any phase

A phase is complete only when:

- The deliverables listed in its `docs/implementation/PHASE_XX_*.md` section
  of the spec exist.
- Its acceptance criteria (spec section 49, per-phase) are met.
- `pytest` passes for all tests introduced by or affected by the phase.
- `ruff check` passes.
- Type checking (`pyright`) passes for changed code, or any pre-existing,
  documented exceptions are unchanged.
- A short phase completion report has been written.

Do not mark a phase, a feature, or the whole project as "complete" while any
required test is failing, skipped-without-justification, or red.
