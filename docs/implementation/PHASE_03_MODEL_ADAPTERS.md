# Phase 03 — Model Adapters: Completion Report

## Audit (repository state before this phase)

Phase 02 left a complete persistence layer with no way to actually invoke a
model — `src/mirage/models/` and `src/mirage/ports/` had no model-related
code beyond empty packages.

## What was built

- `mirage.ports.model`: the `ModelAdapter` Protocol (spec section 14.3) plus
  its data shapes — `ModelHealth`, `GenerationRequest`, `GenerationResult`,
  `StructuredGenerationRequest[T]` (a PEP 695 generic Pydantic model) — and
  the adapter-facing error hierarchy (`ModelError` →
  `ModelUnavailableError`, `ModelTimeoutError`, `StructuredOutputInvalidError`).
  Pure: no provider SDK import anywhere in this module.
- `mirage.models.prompts`: provider-independent structured-output machinery
  shared by every adapter — `build_structured_prompt` (embeds the target
  Pydantic model's JSON Schema in the prompt), `extract_json_object`
  (finds the first balanced, string-aware `{...}` block in arbitrary model
  output), `parse_structured_output`, and
  `generate_structured_via_retries` (the retry-then-give-up loop: spec
  section 13, "retry invalid structured output at most twice").
- `mirage.models.cloud_anthropic.AnthropicModelAdapter`: wraps
  `anthropic.AsyncAnthropic`. A client can be injected for testing; without
  one, a missing `ANTHROPIC_API_KEY` raises `ModelUnavailableError` with a
  clear message rather than failing deep inside the SDK. Transient errors
  (`APIConnectionError`, `RateLimitError`) are retried up to 3 attempts via
  Tenacity with exponential backoff; everything else propagates immediately.
  Calls are wrapped in `asyncio.wait_for` against the configured timeout,
  raising `ModelTimeoutError` on expiry.
- `mirage.models.local_ollama.OllamaModelAdapter`: wraps `httpx.AsyncClient`
  against the Ollama HTTP API (`/api/tags` for health, `/api/generate` for
  generation). Same transient-retry/timeout/unavailable-error shape as the
  Anthropic adapter, so the two are interchangeable behind `ModelAdapter`.
  `health()` reports the model unavailable (not just "server down") when
  Ollama is reachable but the configured model isn't pulled.
- `mirage.models.mock_model.MockModelAdapter`: in-memory adapter with no
  network at all — queued text/structured responses (including
  deliberately-invalid ones, to exercise the retry-then-abstain path) for
  use by tests and later phases that need a scripted model without hitting
  Anthropic or Ollama.
- `mirage.models.router`: `route_model(...)`, a pure deterministic function
  implementing spec section 15's routing rules. Two rule combinations the
  spec leaves unstated are resolved explicitly in the module docstring
  (see Assumptions below) rather than left ambiguous in code.

## Assumptions and deviations

- **Structured output uses prompt-and-parse, not a provider-specific
  guaranteed-JSON mechanism** (e.g. Claude tool-forcing). This keeps
  `generate_structured` identical in shape and testable across both
  adapters without depending on provider-specific schema features, at the
  cost of relying on the model actually following instructions — acceptable
  for a prototype where the retry-then-abstain path (spec section 13) exists
  precisely to handle that risk.
- **`route_model`'s connected + LOW-complexity case routes to the healthy
  local model, not the cloud model.** The spec only mandates cloud for
  moderate/high complexity while connected and says nothing about low
  complexity while connected; always defaulting to cloud there would make
  `task_complexity` have no effect whenever a connection is available,
  leaving Ollama with no role outside disconnection. Documented in
  `mirage/models/router.py`'s module docstring.
- **`AnthropicModelAdapter`'s injected-client parameter is typed `Any`, not
  a hand-written Protocol.** An earlier Protocol attempt failed pyright's
  structural check because `anthropic.AsyncAnthropic.messages` is a
  read-only property with an SDK-specific overloaded `create` signature;
  matching it exactly fights the type checker for no real safety benefit.
  Documented inline in `cloud_anthropic.py`.
- No settings-based factory wiring these adapters to `MirageSettings` yet —
  that belongs to whichever application/API layer first needs to construct
  a real adapter from environment configuration (Phase 04 or Phase 12), not
  to the adapters themselves.

## Acceptance criteria (spec section 49, Phase 03)

| Criterion | Result |
|---|---|
| Provider logic isolated | ✅ `anthropic`/`httpx`-to-Ollama specifics only in `mirage.models.*`; `mirage.ports.model` and `mirage.domain` import neither |
| Mock model tests pass | ✅ `tests/unit/test_models_mock.py` (8 tests) |
| Invalid structured output handled | ✅ Retry-then-`StructuredOutputInvalidError` tested for all three adapters (mock, Anthropic, Ollama) |
| Ollama health endpoint works | ✅ `tests/integration/test_model_ollama.py`: available, model-missing, and unreachable cases, via respx |
| Cloud API absence produces clear error | ✅ `test_missing_api_key_raises_clear_unavailable_error`, `test_health_reports_unavailable_without_api_key` |
| No domain dependency on provider SDK | ✅ unchanged from Phase 01/02; `scripts/verify_repository.py` still passes |

## Test evidence

```
$ pytest tests -q
147 passed in 7.48s   (was 100 at the end of Phase 02; +47 for Phase 03)

$ ruff check src apps/api/src apps/cli/src tests
All checks passed!

$ pyright
0 errors, 0 warnings, 0 informations

$ python scripts/verify_repository.py
Repository verification passed.
```

## Status

**Phase 03 complete.** All acceptance criteria met, all tests pass. Proceeding
to Phase 04 (Freeform Interpreter and Planner).
