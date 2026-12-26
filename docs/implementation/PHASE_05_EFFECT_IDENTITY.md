# Phase 05 — Semantic Effect Identity: Completion Report

## Audit (repository state before this phase)

Phase 04 left interpretation and planning working, but nothing computed an
identity for a proposed external effect — `CanonicalEffect.semantic_fingerprint`
(domain, Phase 01) existed as a field with no code that ever produced one.

## What was built

This phase implements invention component #4 (see
`docs/invention/INVENTION_NUCLEUS.md`).

- `mirage.execution.effect_normalizer.EffectNormalizer`: per-effect-type
  normalization (`normalize_email`, `normalize_create_file`,
  `normalize_update_file`, `normalize_calendar_event`) producing the
  `target`/`payload` structures spec section 23.3 shows. Recipient
  normalization uses `email.utils.parseaddr` (RFC 2822 address parsing) to
  extract an embedded address from "Name <email>" form, falling back to
  `ContactDirectory` alias resolution (Phase 04) and then to a lowercased
  literal — reusing the same deterministic-override principle as
  interpretation (invariant 19).
- `mirage.execution.effect_identity.compute_semantic_fingerprint`: the
  identity algorithm (spec section 23.4, steps 5–9 — steps 1–4 already
  happened inside the normalizer). Hashes `task_id`, `logical_action_id`,
  `effect_type`, and the normalized `target`/`payload` through
  `mirage.security.integrity.canonical_json_dumps` + `sha256_hex`, then
  prefixes with the effect type (`SEND_EMAIL:9f1ab...`).
- `mirage.execution.effect_registry.EffectRegistry`: `register_or_get` —
  the actual duplicate-prevention mechanism (invariant 10). Computes the
  fingerprint, looks up an existing `CanonicalEffect` with the same
  fingerprint for the same task, and returns it unchanged if found instead
  of creating a second row.

## Assumptions and deviations (read this before touching the hash algorithm)

- **`checkpoint_hash` and `execution_epoch` are excluded from the
  fingerprint hash**, even though spec section 23.1 lists them as
  "canonicalization inputs." Including them would break the primary
  demonstration scenario itself (spec section 5): the cloud branch
  proposes a send at epoch 1/checkpoint A; after handoff, the local branch
  and then reconciliation must recognize the *same* logical effect at a
  new epoch/checkpoint, or `duplicate_effects` could never be provably
  zero across a handoff. Section 23.1 is read here as "data the
  `CanonicalEffect` record carries" (both fields remain populated on the
  record for audit/lease-binding purposes), not "data folded into the
  hash." This is the single most important design decision in this phase
  and is documented at length in `effect_identity.py`'s module docstring —
  read it before changing the hash inputs.
- **`purpose` is normalized as a slug, not as prose.** Discovered by an
  actual test failure: normalizing "Deliver Summary" and "deliver_summary"
  with the same whitespace-collapsing logic used for `subject`/`title`
  produced *different* strings ("deliver summary" vs "deliver_summary"),
  which would have made two obviously-equivalent proposals collide-fail
  the "equivalent wording -> same identity" property this phase exists to
  guarantee. Fixed by adding `_normalize_slug` (collapses both whitespace
  and underscores to a single underscore) specifically for `purpose`,
  while `subject`/`title` keep space-collapsing prose normalization.
- **Recipient extraction uses `email.utils.parseaddr`, not a hand-written
  regex.** The first implementation used a regex `.search()`, which a
  Hypothesis property test caught silently mis-normalizing `/0@A.COM` and
  `0@A.COM` to the same address (the regex's charset excluded `/`, so
  `.search()` just skipped it and matched starting one character in).
  `parseaddr` structurally parses RFC 2822 address syntax instead of
  scanning for a substring match, so it doesn't have this failure mode.
  This was caught by the Hypothesis property test fuzzing `st.emails()`,
  not by a directed unit test — concrete evidence for keeping the property
  tests in the suite going forward.

## Acceptance criteria (spec section 49, Phase 05)

| Criterion | Result |
|---|---|
| Equivalent wording maps to same identity | ✅ `test_equivalent_wording_produces_same_identity`; property test with Hypothesis-generated whitespace/case variation |
| Recipient alias maps correctly | ✅ `test_recipient_alias_maps_to_same_identity` (Ahmed/Ahmad/أحمد/AHMED@... all → one fingerprint) |
| Different targets do not collide | ✅ `test_different_recipient_produces_different_identity`, `test_different_target_resource_produces_different_identity`, `test_different_calendar_time_produces_different_identity` |
| Different content hashes do not collide | ✅ `test_different_attachment_content_hash_produces_different_identity` |
| Property tests pass | ✅ `tests/property/test_effect_identity_properties.py` (4 properties, Hypothesis) |
| Fingerprints deterministic | ✅ `test_fingerprint_is_deterministic`; canonical JSON key-order property test |

## Test evidence

```
$ pytest tests -q
208 passed in 8.45s   (was 182 at the end of Phase 04; +26 for Phase 05)

$ ruff check src apps/api/src apps/cli/src tests
All checks passed!

$ pyright
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.
```

## Status

**Phase 05 complete.** All acceptance criteria met, all tests pass. Proceeding
to Phase 06 (Execution Leases).
