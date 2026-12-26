# Phase 06 — Execution Leases: Completion Report

## Audit (repository state before this phase)

Phase 01 defined `ExecutionLease` and its state machine; Phase 05 gave
effects an identity. Nothing yet issued a lease, decided what it should
allow, or validated a proposed action against one.

## What was built

This phase implements invention component #3 (see
`docs/invention/INVENTION_NUCLEUS.md`).

- `mirage.execution.lease_authority`: default cloud/local policies (spec
  section 22) — `DEFAULT_CLOUD_ALLOWED_ACTIONS` (READ, SEARCH, GENERATE,
  CREATE_FILE, UPDATE_FILE, SEND_EXTERNAL_MESSAGE, CREATE_CALENDAR_EVENT)
  and `DEFAULT_LOCAL_ALLOWED_ACTIONS` (READ, SEARCH, GENERATE, CREATE_FILE),
  the latter a structurally-enforced subset of the former (invariant 9,
  tested directly). Neither default grants DELETE/PUBLISH/TRANSFER — spec
  section 22 doesn't list them for either branch, and none of Phase 07's
  three tools need them.
- `LeaseAuthority.issue(...)`: builds an `ExecutionLease` from a branch
  type's default policy, or from an explicit `policy_override` — the
  "explicit experiment fixture" escape hatch spec section 22 names for
  granting a local branch a higher-risk action deliberately. There is no
  automatic path to escalation; only an explicit, named parameter at the
  call site.
- `validate_lease_for_action(lease, context)`: the actual authorization
  check. Denies (raises `LeaseValidationError`) unless the lease is
  `ACTIVE`, unexpired, matches `task_id`/`branch_id`/`execution_epoch`/
  `checkpoint_hash` exactly, and the requested `action_class`/`tool_name`
  are within scope. Default-deny: an action class in neither the allow-
  list nor the prohibit-list (e.g. `UPDATE_FILE` under the local policy)
  is still denied — absence of an explicit grant is a denial, not a
  fallback to permit.
- `LeaseAuthority.revoke`/`expire_if_due`: thin wrappers over the domain
  state machine's `transition_to` (Phase 01 already guarantees a revoked
  lease can never return to `ACTIVE`).
- `LeaseAuthority.verify_integrity`: recomputes `integrity_hash` from the
  lease's current fields and compares. Documented honestly as tamper-
  *evidence*, not tamper-*proofing* — an attacker who rewrites both the
  fields and the hash together defeats it, same as any co-located
  checksum; this is acceptable for the prototype's threat model.

## Assumptions and deviations

- **`checkpoint_hash`/`execution_epoch` mismatch is checked for exact
  equality, not just "staleness in one direction."** Any change — cloud
  moving epochs forward, or a checkpoint being superseded — invalidates
  the lease and forces re-issuance. This is the conservative, safe default
  for a prototype: it's stricter than the spec strictly requires
  ("a stale checkpoint cannot authorize a *newer* epoch") but never
  permits a case the spec forbids.
- **`policy_override` performs no subset-of-cloud validation.** An earlier
  draft rejected any local override that exceeded the cloud policy's
  scope, but spec section 22 explicitly allows overriding local to a
  *higher*-risk action "only in an explicit experiment fixture" — i.e.
  the override *is* the mechanism for authorized escalation, not a bug to
  guard against. Invariant 9 ("never silently more") is enforced on the
  *default* path (tested structurally: `DEFAULT_LOCAL_ALLOWED_ACTIONS ⊆
  DEFAULT_CLOUD_ALLOWED_ACTIONS`), which is what "silently" refers to.
- `LeaseAuthority.issue` does not itself emit `lease.issued`/`lease.rejected`
  ledger events — that wiring belongs to whichever service actually
  orchestrates issuance within a task's execution (Phase 09's handoff
  controller is the first caller with ledger access).

## Acceptance criteria (spec section 49, Phase 06)

| Criterion | Result |
|---|---|
| Cloud and local scopes differ | ✅ `test_cloud_and_local_default_scopes_differ` |
| Prohibited local action denied | ✅ `test_prohibited_local_action_denied` |
| Expired lease denied | ✅ `test_expired_lease_denied` + property test (any epoch/action, any time past expiry) |
| Revoked lease denied | ✅ `test_revoked_lease_denied` + property test (any action/tool) |
| Stale checkpoint denied | ✅ `test_stale_checkpoint_denied`, `test_stale_execution_epoch_denied` |
| Tests cover all lease states | ✅ `test_all_non_active_lease_states_are_denied` parametrized over EXPIRED/REVOKED/CONSUMED/INVALID |

## Test evidence

```
$ pytest tests -q
234 passed in 8.70s   (was 208 at the end of Phase 05; +26 for Phase 06)

$ ruff check src apps/api/src apps/cli/src tests
All checks passed!

$ pyright
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.
```

## Status

**Phase 06 complete.** All acceptance criteria met, all tests pass. Proceeding
to Phase 07 (Simulated Tools and Failure Injection).
