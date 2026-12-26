# Phase 08 — Checkpoints and Capsules: Completion Report

## Audit (repository state before this phase)

Phase 01 defined `Checkpoint`/`ContinuityCapsule` as pure data types; no
code yet constructed one correctly (with a real, verifiable hash) or
validated one. Phase 02's storage layer could persist either type once
built, but nothing built them.

## What was built

This phase implements invention components #1 and #2 (see
`docs/invention/INVENTION_NUCLEUS.md`).

- `mirage.continuity.state_hasher.compute_state_hash`: canonical-JSON-then-
  SHA-256 over a checkpoint's declared fields (reusing
  `mirage.security.integrity.content_hash`, the same primitive event
  ledger hashing and effect identity both use). List-valued fields are
  sorted before hashing — a checkpoint's completed steps, facts, etc. are
  sets ("which of these hold"), not ordered sequences.
- `mirage.continuity.checkpoint_builder.build_checkpoint`: the only
  sanctioned way to construct a `Checkpoint` — guarantees `state_hash` is
  always derived from the checkpoint's own fields, never set
  independently. Documents the nine checkpoint-creation trigger points
  from spec section 27 (deciding *when* to call this belongs to whichever
  service orchestrates execution — Phase 09 is the first real caller).
- `mirage.continuity.capsule_builder.{compute_capsule_hash,build_capsule}`:
  `build_capsule` derives `completed_steps`/`active_step`/`verified_facts`/
  `assumptions`/`uncertain_effects`/`pending_actions` directly from the
  source `Checkpoint` rather than accepting them as independent parameters
  that could drift from the checkpoint they claim to represent.
  `compute_capsule_hash` covers every capsule field except `id`/
  `created_at`/the hash itself — unlike the effect fingerprint (Phase 05,
  which deliberately excludes epoch/checkpoint for cross-branch
  deduplication), a capsule's integrity hash exists purely to detect
  tampering, so there's no reason to exclude anything.
- `mirage.continuity.capsule_validator.validate_capsule`: every check from
  spec section 28. Self-contained checks (hash integrity, no committed
  effect listed as pending, no action class both allowed and prohibited,
  every referenced step exists in the plan snapshot) need only the
  capsule itself; checks needing live system state (branch existence,
  current epoch, latest known checkpoint/parent-capsule hash) take that
  state as optional keyword arguments rather than reaching into a
  repository directly — keeping the validator a pure, easily-tested
  function.
- `mirage.continuity.capsule_inspector.build_inspector_view`: the DTO
  mapping a capsule onto spec section 40.3's six inspector tabs
  (Objective, Plan, Facts, Effects, Permissions, Integrity — "Raw JSON" is
  `capsule.model_dump(mode="json")` directly). No FastAPI/UI dependency;
  Phase 12/13 will expose and render it.

## Assumptions and deviations

- **"Capsule independent of provider hidden state" is verified by field-
  set comparison**, not a runtime scan: `test_capsule_schema_has_no_hidden_provider_state_fields`
  asserts `ContinuityCapsule.model_fields.keys()` equals exactly the set
  spec section 28's example lists. Since there is no field for chain-of-
  thought, KV cache, or any provider-internal value on the type at all,
  no code path could smuggle one in — the guarantee is structural, not a
  behavior to test at runtime.
- **Branch-existence and current-epoch checks in `validate_capsule` are
  optional parameters, not repository lookups.** Consistent with keeping
  `mirage.continuity` free of storage/infrastructure dependencies; the
  caller (Phase 09) supplies whatever live context it already has.
- **"Checkpoint must contain enough information for another model to
  continue without original hidden state" is a structural guarantee, not
  a runtime check**: every field a capsule needs (objective, plan
  snapshot, progress, facts, permissions) is already a required, typed
  field on `ContinuityCapsule`; there is no way to construct one missing
  them.

## Acceptance criteria (spec section 49, Phase 08)

| Criterion | Result |
|---|---|
| Safe checkpoints generated | ✅ `build_checkpoint` always produces a correct, self-consistent `state_hash`; `test_checkpoint_builder.py` |
| Capsule contains required state | ✅ `test_build_capsule_derives_progress_fields_from_checkpoint`; field-set test |
| Tampering detected | ✅ `test_tampered_capsule_hash_detected` |
| Stale capsule rejected | ✅ `test_stale_execution_epoch_rejected`, `test_stale_checkpoint_hash_rejected`, `test_stale_parent_capsule_hash_rejected` |
| Capsule independent of provider hidden state | ✅ `test_capsule_schema_has_no_hidden_provider_state_fields` |
| Capsule round-trip serialization works | ✅ `test_capsule_round_trip_serialization`; `test_capsule_persistence.py` (through real SQLite storage) |

## Test evidence

```
$ pytest tests -q
300 passed in 9.54s   (was 272 at the end of Phase 07; +28 for Phase 08)

$ ruff check src apps/api/src apps/cli/src tests
All checks passed!

$ pyright
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.
```

## Status

**Phase 08 complete.** All acceptance criteria met, all tests pass. All five
invention components now have at least their core mechanism implemented;
Phase 09 wires checkpoint/capsule construction into an actual cloud-to-
local handoff.
