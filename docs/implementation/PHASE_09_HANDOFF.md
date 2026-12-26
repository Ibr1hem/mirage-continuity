# Phase 09 — Handoff Controller: Completion Report

## Audit (repository state before this phase)

Phases 05–08 built every component the handoff needs (effect identity,
leases, tools/gateway, checkpoints/capsules) but nothing yet wired them
together into an actual cloud-to-local transition. `src/mirage/continuity/`
had builders and validators, but no orchestrator.

## What was built

- `mirage.ports.connectivity.ConnectivityChecker` +
  `mirage.simulation.network.SimulatedConnectivity`: a controllable
  connected/disconnected flag (deterministic, not real network state) —
  the mechanism behind spec section 26's `DISCONNECT_*` failure modes.
- `mirage.continuity.rehydrator`: `RehydrationPayload` (spec section 30's
  exact field list — objective, plan, completed steps, active step,
  verified facts, uncertain effects, allowed tools, prohibited actions,
  expected response format) and `build_rehydration_prompt`, which renders
  it as plain text any model can consume. `RehydrationPayload`'s field set
  is asserted by test to be exactly this list — the same structural
  no-hidden-state guarantee `ContinuityCapsule` uses (Phase 08).
- `mirage.continuity.handoff_controller.HandoffController.handoff`: the
  full spec section 29 pipeline — pauses the cloud branch, builds and
  validates a capsule from a caller-supplied checkpoint, creates the local
  branch (`execution_epoch = cloud_epoch + 1`), issues the local lease
  (Phase 06), builds the rehydration payload, and records every step to
  the event ledger (`handoff.started` → `branch.paused` →
  `capsule.created` → `capsule.validated` → `branch.created` →
  `lease.issued` → `handoff.completed`). Raises `HandoffAbstainedError` —
  with no local branch or lease ever created — if capsule validation
  fails.
- `tests/scenarios/test_commit_then_timeout_email.py`: the primary
  demonstration scenario (spec section 5) executed end to end through
  step 14 — cloud proposes the email, `COMMIT_THEN_TIMEOUT` leaves it
  `COMMIT_UNKNOWN`, a checkpoint and capsule are built, handoff creates a
  restricted local branch, and the local model is shown structurally
  unable to resend: both because the local lease's scope denies
  `SEND_EXTERNAL_MESSAGE` outright, and — independently — because the
  effect is still `COMMIT_UNKNOWN`, so the gateway's blind-retry guard
  (Phase 07) refuses regardless of lease scope. `duplicate_effects == 0`
  is asserted directly against the persisted effect table. Reconnection
  and reconciliation (scenario steps 15–20) are Phase 10's job.

## Assumptions and deviations

- **`HandoffController` persists branches directly** (via
  `SqlBranchRepository`, constructed internally from the `session`
  parameter it already receives), rather than staying a pure function.
  This was necessary, not a style choice: `ledger_events.branch_id` has a
  foreign-key constraint on `branches.id`, so a branch must exist in
  storage before any ledger event can reference it. This was caught by
  actually running the tests, not by design review — the first version
  raised `IntegrityError` on the `branch.created` event. The lease itself
  is *not* persisted here; it's returned on `HandoffResult` for the caller
  to persist alongside whatever else it commits in the same transaction.
- **The checkpoint is a required parameter to `handoff()`, not something
  the controller selects itself.** "Local branch uses latest valid
  checkpoint" is satisfied by composition: the caller queries
  `SqlCheckpointRepository.latest_for_branch` (Phase 02) and passes the
  result in; `handoff()` validates that the checkpoint actually belongs to
  the given task/branch (raising `ValueError` otherwise) but doesn't do
  the query itself. This keeps checkpoint *selection* (a repository
  concern) separate from handoff *orchestration* (a business-logic
  concern) — demonstrated directly in
  `test_handoff_uses_latest_checkpoint_from_repository`.
- **Capsule `execution_epoch` is the new (post-handoff) epoch, not the
  cloud branch's current epoch** — `cloud_branch.execution_epoch + 1`.
  Spec section 28's example capsule (built from `branch_cloud_001`)
  declares `"execution_epoch": 2`, confirming the capsule declares the
  epoch it *authorizes continuation at*, not the epoch it was captured
  from. `Checkpoint` itself carries no epoch field at all (spec section
  9.5's field list has none) — epoch is purely a capsule/branch/lease
  concept.
- Task state transitions (e.g. to `ABSTAINED` on `HandoffAbstainedError`)
  are left to the caller — `HandoffController` doesn't hold a task
  repository, consistent with keeping it focused on the handoff mechanics
  spec section 29 actually describes.

## Acceptance criteria (spec section 49, Phase 09)

| Criterion | Result |
|---|---|
| Handoff completes under injected disconnect | ✅ `test_successful_handoff_produces_paused_cloud_and_restricted_local_branch`; full scenario test |
| Local branch uses latest valid checkpoint | ✅ `test_handoff_uses_latest_checkpoint_from_repository` |
| Local model cannot resend uncertain email | ✅ Scenario test step 14(b): `BlindRetryError` on the `COMMIT_UNKNOWN` effect |
| Local prohibited actions blocked | ✅ Scenario test step 14(a): `LeaseValidationError` from the restricted local lease |
| Failed capsule validation causes abstention | ✅ `test_failed_capsule_validation_raises_abstained_and_persists_no_local_branch` — zero local branches persisted |
| Event ledger records complete handoff | ✅ `test_ledger_records_complete_handoff_sequence` — exact 7-event sequence verified via `replay_timeline` |

## Test evidence

```
$ pytest tests -q
312 passed in 10.02s   (was 300 at the end of Phase 08; +12 for Phase 09)

$ ruff check src apps/api/src apps/cli/src tests
All checks passed!

$ pyright
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.
```

## Status

**Phase 09 complete.** All acceptance criteria met, all tests pass — including
the primary demonstration scenario itself, end to end through the local
handoff. Proceeding to Phase 10 (Reconciliation Engine), which completes
the scenario: reconnection, verifying the original committed effect, and
producing one canonical history.
