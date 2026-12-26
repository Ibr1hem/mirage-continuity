# Safety Boundaries

Status: drafted in Phase 00, verified against implementation in Phase 14.

## Guardrails (spec section 42)

**Input**
- Maximum message length enforced at the interpreter boundary.
- Unicode normalization applied before interpretation.
- Invalid attachments rejected, not silently ignored.
- Prompt-injection-shaped text is treated as inert data, never as
  instructions to the host system.
- No dynamic Python execution or shell execution from model output, ever.

**Model**
- Structured output only (Pydantic-validated) for interpretation, planning,
  and tool proposals.
- Tool allowlist per lease; maximum agent turns, plan steps, and tool calls
  enforced (`MIRAGE_MAX_MODEL_TURNS`, `MIRAGE_MAX_PLAN_STEPS`,
  `MIRAGE_MAX_TOOL_CALLS`).
- Timeouts and bounded retries on every model call.

**Tool**
- A tool call is impossible without a valid lease and an existing effect
  record (invariants 1–3, spec section 3).
- Idempotency and receipt verification are mandatory before an effect is
  marked `COMMITTED`.
- No blind retry is permitted after an uncertain (`COMMIT_UNKNOWN`) result.

**Output**
- A model cannot claim an action completed unless the effect state is
  `COMMITTED`.
- A model cannot claim an action failed if the state is `COMMIT_UNKNOWN`.
- Deferred actions and unresolved conflicts must be disclosed in the final
  response, not hidden.
- Fabricated receipts are not permitted; every claimed receipt must
  correspond to a real `EffectAttempt`/receipt record.

## Enforcement mechanism

These are enforced as deterministic checks in the application/execution
layers (`mirage.execution.tool_gateway`, `mirage.execution.result_verifier`),
not as instructions to a model. Per invariant 19 (spec section 3):
deterministic rules override model suggestions for safety-critical
decisions.
