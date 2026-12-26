# Phase 14 — Validation and Hardening: Completion Report

## Audit (repository state before this phase)

Every mechanism was built and proven end to end (Phases 00-13), but three
of this phase's explicit deliverables had never been touched: the
`adversarial` and `replay` pytest markers were declared in `pyproject.toml`
since Phase 00 but exercised by zero tests (both directories held only an
`__init__.py`); no rate limiting existed anywhere in the API layer; and no
dependency vulnerability audit had ever been run. Secret redaction
(`mirage.security.redaction`) and path-traversal protection
(`VirtualFileReadTool`) already existed and already had tests — Phase 00
and Phase 07 respectively — verified, not rebuilt.

## What was built

### Adversarial (tampering) tests — `tests/adversarial/` (26 tests)

- `test_ledger_tampering.py`: tampers with persisted `LedgerEventRow` bytes
  directly through the ORM — a stored payload, a `previous_event_hash`,
  and deleting a middle event outright — proving each is detected by
  `EventLedger.replay_timeline`, plus a control case proving an honest
  chain does *not* raise, and that a terminal `Task` status structurally
  cannot be forced backward.
- `test_capsule_and_lease_tampering.py`: tampers with a built
  `ContinuityCapsule`'s hashed fields (objective, execution_epoch,
  allowed_action_classes, committed_effects) via `model_copy` and proves
  `validate_capsule` catches each; proves forging the `capsule_hash` field
  itself with a hash lifted from a *different* genuine capsule still
  fails (the hash is bound to every other field's actual value, not just
  present); proves a revoked `ExecutionLease` has zero outgoing
  transitions (invariant 7) and that widening a lease's permissions after
  issuance is caught by `LeaseAuthority.verify_integrity`.
- `test_effect_state_and_duplicate_injection.py`: proves `COMMITTED` has
  no outgoing transitions against every other `EffectState` value
  (parametrized, invariant 11); proves `ToolGateway.execute` refuses a
  second attempt on a `COMMIT_UNKNOWN` effect (invariant 6); proves that
  even a `CanonicalEffect` injected directly into the duplicate-fingerprint
  path (bypassing `EffectRegistry.register_or_get` entirely) is still
  caught by reconciliation's `classify_duplicate_fingerprint_groups`
  (invariant 10) — a second, independent line of defense, not reliance on
  one gate alone.

### Replay tests — `tests/replay/` (5 tests)

`test_event_ledger_replay.py` runs the real handoff + reconciliation
mechanism (the same one `tests/scenarios/test_commit_then_timeout_email.py`
proves, reused here only to produce an honest ledger) and proves replay:
reconstructs the exact causal event-type order with zero
`CONFLICT_DETECTED` events for a clean run; produces contiguous sequence
numbers starting at 1; recomputes every event's `payload_hash` and finds
it matching (not just trusting the stored column); is a pure, reproducible
read (two replays of the same task return equal results); and correctly
returns an empty list for a task with no recorded events.

### Rate limiting

`mirage_api.middleware.rate_limit.RateLimitMiddleware`: an in-process,
per-client-IP fixed-window limiter (`MirageSettings.
mirage_rate_limit_per_minute`, default 120/min) — appropriate for a
single-operator SQLite-backed console, not a distributed/Redis-backed
limiter a public multi-tenant API would need. `/api/v1/health` is exempt.
Returns 429 with a `Retry-After` header and the standard `ErrorEnvelope`
shape. `create_app` reads the limit from whatever `MirageSettings` it was
built with (same pattern as dev-route gating and `Depends(get_settings)`),
so `tests/api/conftest.py`'s shared fixture runs with an effectively
unlimited setting (existing contract tests aren't testing this) while
`tests/api/test_rate_limit.py` builds its own app with a deliberately tiny
limit to prove 429s actually happen, `Retry-After` is present, `/health` is
exempt, and a limit of `0` disables limiting entirely.

### Dependency audit

- **Python** (`pip-audit`, installed transiently for this one audit and
  removed afterward — not a project dependency): **no known
  vulnerabilities** across every installed package.
- **JavaScript** (`pnpm audit`): found **24 real vulnerabilities** in
  `next@14.2.35` (2 low, 12 moderate, 10 high) — cache poisoning / cache
  confusion / server-action-disclosure advisories, all fixed only in
  `next>=15.5.16` or `>=15.5.21` depending on the specific CVE (no patched
  14.x release exists for any of them). Assessed upgrade risk for *this*
  specific app as low before attempting it: every page is a client
  component (`"use client"`), so Next 15's server-side `params`/
  `searchParams`-become-Promises change doesn't apply; `lib/api.ts`
  already passes `cache: "no-store"` explicitly, so Next 15's changed
  fetch-caching default doesn't change behavior either; `reactflow@11`
  declares an open-ended `react: >=17` peer range, so React 19 needs no
  override. Upgraded `next` to `^15.5.21`, `react`/`react-dom` to `^19`,
  `@types/react(-dom)` to `^19`, `eslint-config-next` to match — verified
  with a full `tsc`/`eslint`/production build/Playwright e2e pass, all
  green, **zero code changes required**. Re-running `pnpm audit`
  afterward surfaced two *new* transitive advisories bundled inside
  `next@15.5.21` itself (`next>sharp` CVE-2026-33327/33328/35590/35591,
  `next>postcss` CVE for sourceMappingURL file disclosure + a `</style>`
  XSS) — fixed with `pnpm-workspace.yaml`'s `overrides` field forcing
  `postcss>=8.5.12` and `sharp>=0.35.0` regardless of what `next` pins
  internally, re-verified with the same full check. Final state:
  **`pnpm audit` reports no known vulnerabilities.**

## Assumptions and deviations

- **Rate limiting is in-process, not distributed.** A real multi-worker
  production deployment would need a shared store (Redis) for the limiter
  to be effective across workers; this prototype runs as one process, so
  an in-memory fixed-window counter is the right-sized solution, not a
  placeholder for a "real" one.
- **`pip-audit` was installed and removed for this one audit**, not added
  to `pyproject.toml`'s dev dependencies — it's a one-time verification
  tool, not something the running application or test suite needs.
- **Property tests were not expanded this phase.** Phases 01, 05, and 06
  already built genuine Hypothesis property tests (domain state machines,
  effect identity normalization, lease validation) that caught two real
  bugs at the time (Phase 05's `parseaddr` fix, a Unicode case-folding
  edge case) — reviewed as part of this phase's "full test suite" pass and
  found still sound; no gap identified that warranted new property tests
  specifically.

## Acceptance criteria (spec section 49, Phase 14)

| Criterion | Result |
|---|---|
| All tests pass | ✅ 473 Python tests, full Playwright e2e suite, all green |
| No critical security issue | ✅ `pip-audit` clean; `pnpm audit` clean after the Next.js 15 upgrade and transitive-dependency overrides (was 24 vulnerabilities, 10 high, before this phase) |
| No invariant violation | ✅ 26 adversarial tests attack invariants 3, 6, 7, 10, 11 directly and every one holds |
| Duplicate effect count zero in MIRAGE success scenarios | ✅ still true per Phase 11's experiment suite (unchanged this phase) and reconfirmed by this phase's own duplicate-injection adversarial test |
| Tampering detected | ✅ ledger payload/hash-chain tampering, event deletion, capsule field tampering, capsule-hash forgery, and lease permission-widening are all covered and all detected |
| Failure reports generated for unresolved issues | ✅ none found unresolved — the one thing this phase did decline to build further (property test expansion) is explicitly justified above, not silently skipped |

## Test evidence

```
$ pytest tests -q
473 passed in 19.50s   (was 439 at the end of Phase 13; +26 adversarial, +5 replay, +3 rate-limit)

$ ruff check src apps/api/src apps/cli/src tests scripts
All checks passed!

$ pyright
0 errors, 0 warnings, 0 informations

$ pip-audit --desc
No known vulnerabilities found

$ pnpm audit   (before the Next.js upgrade)
24 vulnerabilities found
Severity: 2 low | 12 moderate | 10 high

$ pnpm audit   (after upgrading next/react and adding postcss/sharp overrides)
No known vulnerabilities found

$ cd apps/web && npx tsc --noEmit && npx eslint . --ext .ts,.tsx && npm run build
(clean; Next.js 15.5.21, zero code changes needed for the upgrade)

$ npx playwright test --reporter=list   (fresh server boot, fresh database, post-upgrade)
  ok  experiments.spec.ts › running a scenario from the launcher shows up in experiment results
  ok  smoke.spec.ts › operator console loads and nav works
  ok  task-lifecycle.spec.ts › commit-then-timeout task completes end to end through the UI
  ok  task-lifecycle.spec.ts › a task not yet disconnected shows no capsule
  4 passed
```

## Status

**Phase 14 complete.** All acceptance criteria met, all tests pass. A real,
actionable security finding (24 Next.js vulnerabilities, 10 high severity)
was found by actually running the audit tools rather than assuming
dependencies were fine, and fixed rather than merely documented — verified
against the real running application (build + e2e), not just "the version
number changed." Proceeding to Phase 15 (Final Audit and Evidence
Package).
