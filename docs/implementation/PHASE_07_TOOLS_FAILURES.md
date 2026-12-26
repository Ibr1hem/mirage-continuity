# Phase 07 — Simulated Tools and Failure Injection: Completion Report

## Audit (repository state before this phase)

Phases 05/06 gave effects an identity and leases a scope, but nothing
actually executed a simulated external action — `src/mirage/tools/` was
empty, and no gateway existed to enforce the lease/duplicate/attempt
pipeline end to end.

## What was built

- `mirage.simulation.failure_injector.FailureInjector`: seed-based
  deterministic ID generation. The failure *mode* is always an explicit
  argument to a tool call, never randomly chosen, so reproducibility only
  has to cover synthetic provider IDs — same seed, same ID sequence.
- `mirage.ports.tools`: the `Tool` Protocol (`invoke`/`query`) and
  `ToolResult`, reusing `EffectAttemptStatus` rather than a parallel
  outcome enum.
- `mirage.tools.mock_email.MockEmailTool`, `mirage.tools.virtual_files.{VirtualFileReadTool,VirtualFileWriteTool}`,
  `mirage.tools.mock_calendar.MockCalendarTool` — spec sections 25.1–25.3.
  Each keeps an **authoritative provider-side record** separate from what
  `invoke()` returns synchronously. This is the mechanism, not a
  description of one: for `COMMIT_THEN_TIMEOUT`, the record shows
  `SUCCEEDED` (the send/write/create really happened) while the immediate
  return value is `COMMIT_UNKNOWN` (the acknowledgement was lost) — the
  same asymmetry a real network timeout-after-commit produces. All three
  tools detect duplicate submissions by idempotency key (returning the
  stored record unchanged instead of re-executing) and validate their
  `target`/`payload` inputs against Pydantic schemas before doing anything.
  The calendar tool additionally detects duplicate creation by content
  fingerprint even across *different* idempotency keys. The file-read tool
  rejects path traversal (`is_relative_to` after resolving both paths).
- `mirage.execution.tool_gateway.ToolGateway`: the pipeline from spec
  section 24 (lease validation → effect state advancement → attempt
  creation → tool execution → receipt construction). Refuses outright
  (`BlindRetryError`) to attempt an effect that is already `COMMIT_UNKNOWN`
  or `COMMITTED` — invariant 6 is therefore a structural property of this
  gateway, not a convention callers are trusted to follow.
- `mirage.execution.result_verifier.verify_commit_unknown`: the only
  sanctioned way a `COMMIT_UNKNOWN` effect moves forward. Queries the
  tool's authoritative record; resolves to `COMMITTED` (with a verified
  receipt) if the provider shows success, to `FAILED` if the provider has
  no record at all, or leaves the effect unchanged if the provider is
  itself still uncertain (invariant 5 — never silently collapsed to
  `FAILED`).

## Assumptions and deviations

- **`DUPLICATE_REQUEST` (spec section 25.1's mock-email failure-mode list)
  is not a member of the shared `FailureMode` enum** (spec section 26,
  already defined in Phase 01) and isn't modeled as an injectable mode at
  all. It's the natural behavior of calling `invoke()` twice with the same
  idempotency key — every tool detects and handles that directly. Section
  25.1's list and section 26's canonical enum are reconciled here:
  `SUCCESS` = `FailureMode.NONE` (the default), `DUPLICATE_REQUEST` =
  idempotency-key reuse (a behavior, not a mode flag).
- **Raw execution payload is separate from the canonical
  target/payload used for fingerprinting.** `EffectNormalizer` (Phase 05)
  deliberately excludes raw content from `canonical_payload` (only a
  content hash, per spec section 23.1's "artifact hashes"), but a tool
  actually performing a file write needs the real bytes to store and hash.
  `ToolGateway.execute` therefore takes `tool_target`/`tool_payload`
  explicitly from the caller, independent of `effect.canonical_target`/
  `canonical_payload` — the identity hash and the execution payload are
  related but distinct data, and conflating them would have required
  either leaking raw content into the fingerprint (breaking equivalence
  across differently-encoded-but-identical content) or leaving tools
  unable to actually write anything.
- **Idempotency key is `f"{effect_id}:{attempt_number}"`**, deterministic
  and independent of wall-clock time or random values — a retried
  *attempt* (same number) at the transport level reuses the same key and
  gets deduplicated by the tool; a deliberately new attempt (incremented
  number, e.g. after failed verification) gets a fresh one. This is a
  second, provider-level duplicate-prevention layer underneath
  `EffectRegistry`'s task-level semantic deduplication (Phase 05) — the two
  operate at different granularities and both matter.
- Basic path-traversal protection was added now (file-read tool) rather
  than deferred entirely to Phase 14, since it was directly relevant to
  building the tool at all; Phase 14 will still do a fuller security audit
  per spec section 46.

## Acceptance criteria (spec section 49, Phase 07)

| Criterion | Result |
|---|---|
| Every failure mode reproducible | ✅ `test_failure_injector.py`: same seed → same ID sequence |
| `COMMIT_THEN_TIMEOUT` yields `COMMIT_UNKNOWN` | ✅ `test_commit_then_timeout_ends_commit_unknown_not_failed`; per-tool tests for all three tools |
| Destination verification resolves uncertainty | ✅ `test_result_verifier.py`: resolves to `COMMITTED` (provider succeeded), `FAILED` (no record), or unchanged (still uncertain) |
| Blind retry impossible | ✅ `test_blind_retry_on_commit_unknown_effect_is_refused`, `test_blind_retry_on_committed_effect_is_refused` — `BlindRetryError` raised structurally by the gateway |
| Duplicate requests detectable | ✅ Per-tool idempotency tests (email, file write, calendar); calendar additionally by content fingerprint |
| Tool schemas validated | ✅ Malformed target/payload rejected via Pydantic `ValidationError` for all three tools |

## Test evidence

```
$ pytest tests -q
272 passed in 9.45s   (was 234 at the end of Phase 06; +38 for Phase 07)

$ ruff check src apps/api/src apps/cli/src tests
All checks passed!

$ pyright
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.
```

## Status

**Phase 07 complete.** All acceptance criteria met, all tests pass. Proceeding
to Phase 08 (Checkpoints and Capsules) — the remaining two invention
components (Semantic Checkpoint, Continuity Capsule) begin here.
