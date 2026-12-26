# Phase 04 — Freeform Interpreter and Planner: Completion Report

## Audit (repository state before this phase)

Phase 03 left working model adapters with no application-layer use of
them yet — no interpretation, no planning, no plan validation.

## What was built

- `mirage.security.validation`: `normalize_user_message` — NFC Unicode
  normalization, trims whitespace, enforces a maximum length, rejects
  empty input. This is the "Input normalization" pipeline step (spec
  section 12); prompt-injection-shaped text is deliberately *not* stripped
  (spec section 42 treats it as inert data, handled by always embedding
  the normalized message inside a fixed instruction template rather than
  concatenating it as instructions).
- `mirage.models.schemas`: `RequestInterpretation` (+ `Subgoal`,
  `InterpretedEntity`, `RequestType`, `SubgoalType`, `EntityType`,
  `ResolutionStatus` — spec section 13) and `PlanGenerationResponse`. The
  latter reuses the domain `PlanStep` type directly instead of a parallel
  proposal schema, since every field the model needs already exists there
  with sensible defaults.
- `src/mirage/config/action_aliases.json` + `mirage.application.alias_resolver.AliasResolver`:
  versioned, config-driven action-verb aliases in English and Arabic (spec
  section 17). Deliberately small and deterministic — not a freeform NLU
  system (spec section 16) — used only as a fallback classifier in the
  planner, never as the primary interpretation mechanism.
- `fixtures/documents/contact_directory.json` +
  `mirage.application.contact_directory.ContactDirectory`: fixture contact
  resolution (spec section 19), matching by primary name or by English/
  Arabic alias, case-insensitively.
- `mirage.application.interpreter_service.InterpreterService`: normalizes
  the message, calls `model.generate_structured(..., RequestInterpretation)`
  (retry-then-abstain already lives in the model port from Phase 03), and
  then **always** re-resolves `PERSON` entities against `ContactDirectory`,
  overriding whatever the model claimed — a concrete enforcement of
  invariant 19 (deterministic rules override model suggestions), not just
  a docstring claim. Raises `InterpretationAbstainedError` when structured
  generation is exhausted. Returns original and normalized text separately
  (invariant 17).
- `mirage.application.planner_service.PlannerService`: calls
  `model.generate_structured(..., PlanGenerationResponse)`, then forces
  every step's `status` to `PENDING` regardless of what the model
  returned, and fills in a missing `action_class` via `AliasResolver` as a
  fallback (again, the model's proposal is not treated as final authority).
  Raises `PlanningAbstainedError` on exhausted retries.
- `mirage.execution.plan_validator`: deterministic checks per spec section
  21 — unique/acyclic step IDs and dependencies, known tool names (a
  forward-declared allowlist Phase 07's tool gateway will share), external-
  effect and high-risk steps carrying a `logical_action_id`, a required
  `RESPOND` step, maximum step count, and (when an interpretation is
  supplied) that proposing an external effect requires every entity to
  already be resolved.

## Assumptions and deviations

- **`PlanGenerationResponse` reuses domain `PlanStep` directly** rather
  than a separate "proposal" schema, since the fields and defaults already
  line up; `PlannerService` still re-asserts `status=PENDING` explicitly
  so a freshly generated plan can never inherit a bogus execution state
  from the model.
- **`KNOWN_TOOL_NAMES` in `plan_validator.py` is a forward-declared
  allowlist** (`virtual_file.read`, `virtual_file.write`, `mock_email.send`,
  `mock_calendar.create`) matching spec section 13's example and the tools
  Phase 07 will register — there is no tool gateway yet to consult, so this
  constant is the interim source of truth and should be reconciled with
  (or replaced by) the real tool registry once Phase 07 lands.
- **"Required entities are resolved" is checked at the plan level, not
  per-step**: if *any* `PROPOSE_EFFECT` step exists, *all* interpretation
  entities must be `RESOLVED`. A stricter per-step linkage (which specific
  entity a given effect step targets) isn't structurally available yet;
  this is a reasonable, conservative approximation for the prototype's
  scope and is documented in `plan_validator.py`.
- **The alias resolver's role is a fallback, not the interpretation
  mechanism** — the model does freeform understanding; `AliasResolver`
  only fills in `action_class` when the model's plan step proposal omitted
  it, satisfying spec section 16 ("no giant keyword engine") and section
  17 ("no model-created alias activation") simultaneously.
- No live Anthropic/Ollama calls were used for these tests; both
  `InterpreterService` and `PlannerService` are tested against
  `MockModelAdapter`, consistent with spec section 47 ("Cloud model
  adapter mocked", "Ollama adapter mocked").

## Acceptance criteria (spec section 49, Phase 04)

| Criterion | Result |
|---|---|
| Freeform request becomes valid structured interpretation | ✅ `test_interpreter_service.py` |
| Plan generated with typed steps | ✅ `test_planner_service.py` |
| Invalid plan rejected | ✅ `test_plan_validator.py` (9 rejection cases) |
| Unresolved entity handled | ✅ `test_interpret_marks_unknown_person_unresolved_even_if_model_claims_resolved`; `test_effect_step_with_unresolved_entity_rejected` |
| Maximum steps enforced | ✅ `test_max_steps_exceeded_rejected` |
| Arabic and English aliases work | ✅ `test_alias_resolver.py`, `test_contact_directory.py` (both directions, both languages) |

## Test evidence

```
$ pytest tests -q
182 passed in 7.48s   (was 147 at the end of Phase 03; +35 for Phase 04)

$ ruff check src apps/api/src apps/cli/src tests
All checks passed!

$ pyright
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.
```

## Status

**Phase 04 complete.** All acceptance criteria met, all tests pass. Proceeding
to Phase 05 (Semantic Effect Identity) — the first of the patent's five
core invention components to be implemented.
