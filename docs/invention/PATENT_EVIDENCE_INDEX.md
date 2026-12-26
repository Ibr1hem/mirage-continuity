# Patent Evidence Index

Status: **finalized (Phase 15).** Every row below points to a real,
currently-existing artifact — file paths were re-verified against the
actual repository, not carried over from an earlier draft, as part of
Phase 15's audit. Experiment evidence cites real scenario names from
`mirage.simulation.scenarios.SCENARIOS` (Phase 11) and real results from
`artifacts/reports/experiment_report.md` (regenerable via `make
experiments`), not estimates.

| Claim hypothesis | Implementation module(s) | Tests | Experiment evidence |
|---|---|---|---|
| 1. Semantic-state handoff | `mirage.domain.checkpoint`, `mirage.domain.capsule`, `mirage.continuity.checkpoint_builder`, `mirage.continuity.capsule_builder`, `mirage.continuity.capsule_validator`, `mirage.continuity.handoff_controller`, `mirage.continuity.rehydrator`, `mirage.application.task_service` (orchestrates `disconnect`/`reconnect`) | `tests/unit/test_state_hasher.py`, `tests/unit/test_checkpoint_builder.py`, `tests/unit/test_capsule_builder.py`, `tests/unit/test_capsule_validator.py`, `tests/unit/test_rehydrator.py`, `tests/integration/test_capsule_persistence.py`, `tests/integration/test_handoff_controller.py`, `tests/integration/test_task_service.py`, `tests/scenarios/test_commit_then_timeout_email.py`, `tests/api/test_tasks.py` (HTTP), `apps/web/tests/task-lifecycle.spec.ts` (browser) | Scenarios `commit_then_timeout`, `stale_capsule`, `capsule_hash_tampering`, `cloud_reconnects_with_changed_plan`, `local_model_unavailable` — see `docs/experiments/FAILURE_SCENARIOS.md` items 3, 11, 15, 20-21 |
| 2. Canonical semantic effect identity | `mirage.execution.effect_normalizer`, `mirage.execution.effect_identity`, `mirage.execution.effect_registry` | `tests/unit/test_effect_normalizer.py`, `tests/unit/test_effect_identity.py`, `tests/integration/test_effect_registry.py`, `tests/property/test_effect_identity_properties.py`, `tests/adversarial/test_effect_state_and_duplicate_injection.py` | Scenarios `same_action_different_wording`, `same_action_recipient_alias`, `same_attachment_different_filename`, `different_attachment_content`, `cloud_and_local_produce_equivalent_effects` — MIRAGE: **0% duplicate rate**; baselines A-D (chat history transfer, prompt replay, request-ID idempotency, workflow retry): **100% duplicate rate** on the same comparable scenarios (`docs/experiments/BASELINES.md`) |
| 3. Restricted-authority execution lease | `mirage.domain.lease`, `mirage.execution.lease_authority` | `tests/unit/test_domain_lease.py`, `tests/unit/test_lease_authority.py`, `tests/property/test_lease_validation_properties.py`, `tests/adversarial/test_capsule_and_lease_tampering.py` | Scenarios `expired_lease`, `revoked_lease` — both correctly denied (`conflict_detection_count: 1`, `task_completed: True` meaning "denial was the correct outcome") |
| 4. Uncertain-commit as first-class state | `mirage.domain.effect` (`COMMIT_UNKNOWN` state, no edge back to `COMMITTING`), `mirage.execution.tool_gateway` (`BlindRetryError`), `mirage.execution.result_verifier` | `tests/unit/test_domain_effect.py`, `tests/integration/test_tool_gateway.py`, `tests/integration/test_result_verifier.py`, `tests/adversarial/test_effect_state_and_duplicate_injection.py` | Scenarios `commit_then_timeout`, `disconnect_during_tool_call`, `delayed_acknowledgement`, `corrupted_receipt`, `local_model_attempts_resend`, `duplicate_provider_receipt` — every one resolves to exactly one committed effect, zero duplicates |
| 5. Deterministic branch reconciliation | `mirage.reconciliation.branch_comparator`, `mirage.reconciliation.effect_matcher`, `mirage.reconciliation.conflict_classifier`, `mirage.reconciliation.canonicalizer`, `mirage.application.reconciliation_service` | `tests/unit/test_branch_comparator.py`, `tests/unit/test_effect_matcher.py`, `tests/unit/test_conflict_classifier.py`, `tests/unit/test_canonicalizer.py`, `tests/integration/test_reconciliation_service.py`, `tests/replay/test_event_ledger_replay.py`, `tests/scenarios/test_commit_then_timeout_email.py` | Scenarios `cloud_and_local_produce_conflicting_effects`, `two_local_continuation_attempts`, `event_chain_tampering` — conflicting effects correctly flagged `MANUAL_REVIEW_REQUIRED` (never silently merged, invariant 13), tampered chains correctly reach `FAILED` before any canonical branch is created |

## Cross-cutting evidence (not specific to one claim)

- **Full mechanism, one command:** `python scripts/run_demo.py --scenario
  commit-then-timeout-email` runs the primary scenario end to end and
  prints every stage (interpretation → plan → propose → COMMIT_UNKNOWN →
  handoff → capsule → local lease denial → reconnect → verify → canonical
  result) — see `docs/implementation/PHASE_15_FINAL_AUDIT.md` for a
  captured transcript.
- **Full mechanism, real browser:** `apps/web/tests/task-lifecycle.spec.ts`
  drives the same primary scenario through the actual operator UI against
  real running `uvicorn`/`next dev` servers.
- **25/25 scenarios, 5 baselines:** `python scripts/run_experiments.py
  --all --seed 42` — `artifacts/reports/experiment_report.md` (regenerated
  fresh for Phase 15, not carried over from Phase 11's run).

See `docs/invention/CLAIM_HYPOTHESES.md` for the full text of each
hypothesis and `FINAL_IMPLEMENTATION_REPORT.md` for the project-level
synthesis (Definition of Done checklist, known limitations, reproduction
instructions).
