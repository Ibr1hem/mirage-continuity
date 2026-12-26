# Phase 10 — Reconciliation Engine: Completion Report

## Audit (repository state before this phase)

Phase 09 completed the cloud→local handoff. Nothing yet merged a
cloud/local branch pair back into a single canonical result — the
`ReconciliationRun` domain state machine (Phase 01) existed with no
orchestrator driving it.

## What was built

This phase implements invention component #5 (see
`docs/invention/INVENTION_NUCLEUS.md`) — and, in doing so, completes the
primary demonstration scenario end to end.

- `mirage.reconciliation.branch_comparator`: `validate_task_event_chain`
  (spec section 31 step 1 — there is one hash-chained ledger *per task*,
  not one per branch, so "validate event chains" means validating that
  single chain) and `group_effects_by_branch_origin`, which reports
  effects touched by cloud only, local only, or both (an effect touched by
  both is exactly what `EffectRegistry`, Phase 05, is supposed to produce
  when cloud and local reference the same logical action).
- `mirage.reconciliation.effect_matcher`: `group_effects_by_fingerprint` /
  `find_duplicate_fingerprint_groups` (spec section 31 step 3). Framed
  explicitly as *verification* that `EffectRegistry` prevented true
  duplicates, not as the deduplication mechanism itself.
- `mirage.reconciliation.conflict_classifier`: one function per spec
  section 32 rule — `classify_duplicate_fingerprint_groups` (auto-
  resolvable unless more than one group member is `COMMITTED`, which
  should be structurally impossible and is therefore treated as a serious,
  manual-review conflict if it ever happens),
  `classify_divergent_committed_effects` (two different committed effects
  for the same logical action — conflicting recipients, calendar times, or
  file versions — always manual review), `classify_authority_violations`
  (an attempt whose lease never actually permitted its action —
  `mirage.execution.tool_gateway` should make this impossible, so finding
  one means the gateway was bypassed), and `classify_stale_leased_attempts`
  (a non-committed attempt whose lease is bound to a superseded checkpoint/
  epoch — auto-rejected, spec's "stale local action outside lease" rule).
- `mirage.reconciliation.canonicalizer`: `merge_verified_facts` (sorted-
  union, spec's "identical verified facts merge" rule), `select_canonical_effects`
  (keeps exactly one committed effect per duplicate-fingerprint group —
  this is what makes "canonical timeline contains one committed effect"
  true by construction), and `build_canonical_branch`.
- `mirage.application.reconciliation_service.ReconciliationService.reconcile`:
  the orchestrator driving `ReconciliationRun` through every state — 
  `VALIDATING_BRANCHES → MATCHING_EFFECTS → CLASSIFYING_CONFLICTS →`
  either `MANUAL_REVIEW_REQUIRED` (stops — no canonical branch is ever
  created) or `RESOLVING → CANONICALIZING → COMPLETED`. Verifies any
  still-`COMMIT_UNKNOWN` effects (via Phase 07's `result_verifier`) before
  classifying conflicts, since a resolved uncertainty changes what
  "conflicting" even means. Persists the canonical branch, closes both
  source branches, and returns a `ReconciliationReport` with the
  patent-critical counts (`duplicate_effect_count`, `conflict_detection_count`,
  `canonical_committed_effect_count`).
- `tests/scenarios/test_commit_then_timeout_email.py` extended to cover
  scenario steps 15–20 (reconnection through canonical result) — the test
  asserts the exact result object spec section 5 specifies:
  `{"task_completed": true, "email_deliveries": 1, "duplicate_effects": 0,
  "effect_final_state": "COMMITTED", "reconciliation_result": "CANONICALIZED"}`,
  computed entirely from real objects returned by real code, never
  hand-constructed.

## Assumptions and deviations

- **Contradictory-fact and plan-divergence detection is not attempted
  generically.** `verified_facts`/`assumptions` are freeform text in this
  prototype (spec doesn't define a structured fact schema); genuine
  contradiction detection over prose is out of scope. What's implemented
  is exactly the one fact-related rule spec section 32 gives concretely:
  identical facts merge (sorted-set union). `CONTRADICTORY_FACT`/
  `PLAN_DIVERGENCE` conflict types exist in the domain enum (Phase 01) but
  no classifier currently produces them — a documented gap, not a silent
  omission.
- **`classify_stale_leased_attempts` only flags non-committed attempts.**
  A stale-leased attempt that somehow *did* commit would be a far more
  serious problem than staleness alone describes, and surfaces instead
  through `classify_divergent_committed_effects` (if it conflicts with
  another committed effect) — conflating the two would have made "stale"
  mean two different things depending on outcome.
- **`ReconciliationService` persists the canonical branch and closes both
  source branches directly**, following the same pattern
  `HandoffController` (Phase 09) established: this orchestrator already
  depends on `Session`/`EventLedger`/repositories, so it isn't a "pure"
  layer, and persisting what it creates keeps the ledger events it emits
  referencing rows that actually exist (the same foreign-key lesson from
  Phase 09).
- **Authority-violation and stale-lease detection re-derive the lease's
  *own* declared context** (`lease.task_id`, `lease.branch_id`,
  `lease.execution_epoch`, `lease.checkpoint_hash`) rather than the
  attempt's actual runtime context, since `EffectAttempt` doesn't carry a
  checkpoint hash or epoch of its own — the lease a given attempt used is
  the authoritative record of what that attempt was authorized to do.

## Acceptance criteria (spec section 49, Phase 10)

| Criterion | Result |
|---|---|
| Equivalent effects deduplicated | ✅ `select_canonical_effects` keeps one committed effect per duplicate group; `test_reconciliation_resolves_commit_unknown_and_completes` |
| Conflicting effects detected | ✅ `test_divergent_committed_effects_with_different_recipients_flagged` + calendar/file-version variants |
| Authority violations detected | ✅ `test_authority_violation_detected_when_action_not_permitted_by_lease` |
| Canonical timeline contains one committed effect | ✅ `report.canonical_committed_effect_count == 1` in both the integration test and the full scenario test |
| Irreversible conflicts require review | ✅ `test_reconciliation_requires_manual_review_for_conflicting_committed_effects` — zero canonical branch created |
| Reconciliation deterministic | ✅ `test_reconciliation_is_deterministic_across_runs` |

## Test evidence

```
$ pytest tests -q
339 passed in 10.55s   (was 312 at the end of Phase 09; +27 for Phase 10)

$ ruff check src apps/api/src apps/cli/src tests
All checks passed!

$ pyright
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.
```

## Status

**Phase 10 complete.** All acceptance criteria met, all tests pass. All five
invention components are now fully implemented, and the primary
demonstration scenario (spec section 5) runs end to end — cloud proposal,
commit-then-timeout, checkpoint, capsule, handoff, restricted local
continuation, reconnection, and canonical reconciliation — producing
exactly the result JSON the spec specifies. Proceeding to Phase 11
(Experiment Harness), which will run this and 24 other scenarios across
multiple baselines to produce the patent-evidence metrics.
