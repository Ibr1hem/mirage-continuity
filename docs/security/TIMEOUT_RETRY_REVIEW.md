# Timeout and Retry Review (Phase 14 deliverable)

Reviews every place this codebase retries or times out a network call, and
whether each is bounded, transient-only, and never applied where invariant
6 ("no blind retry after uncertainty") would be at risk.

## Cloud model calls (`mirage.models.cloud_anthropic.AnthropicModelAdapter`)

- Retried via `tenacity`: `retry_if_exception(_is_transient)`,
  `stop_after_attempt(3)`, `wait_exponential(multiplier=0.1, max=1.0)`,
  `reraise=True`.
- `_is_transient` only matches `anthropic.APIConnectionError` and
  `anthropic.RateLimitError` — never a generic exception, so a real request
  error (bad params, invalid model name, content-policy rejection) fails
  fast on the first attempt instead of being retried three times for no
  reason.
- The whole retry loop is wrapped in `asyncio.wait_for(..., timeout=
  self._timeout_seconds)` (`MIRAGE_CLOUD_TIMEOUT_SECONDS`, default 60s) —
  bounded total wall-clock time regardless of how many transient retries
  fire, converted to `ModelTimeoutError` on expiry.
- **Verdict: sound.** Bounded attempts, bounded total time, narrow retry
  predicate.

## Local model calls (`mirage.models.local_ollama.OllamaModelAdapter`)

- Same shape: `retry_if_exception_type((httpx.ConnectError, httpx.ReadError,
  httpx.RemoteProtocolError))`, `stop_after_attempt(3)`,
  `wait_exponential(multiplier=0.1, max=1.0)`.
- `httpx.TimeoutException` is caught *outside* the retry decorator and
  converted straight to `ModelTimeoutError` — a slow-but-connected Ollama
  instance isn't retried into a longer total wait than
  `MIRAGE_LOCAL_TIMEOUT_SECONDS` (default 120s) already allows for one
  attempt.
- **Verdict: sound**, same reasoning as the cloud adapter.

## Structured generation retries (`mirage.models.prompts.
generate_structured_via_retries`, used by both `InterpreterService` and
`PlannerService`)

- `request.max_retries` (default 2, per spec section 13: "retry invalid
  structured output at most twice") bounds parse/validation retries
  *on top of* whichever model adapter is underneath — each of those
  `max_retries + 1` attempts still goes through the adapter's own bounded
  network retry above, so worst-case total attempts is bounded, not
  multiplicative-unbounded.
- Exhausting retries raises `StructuredOutputInvalidError`, which both
  `InterpreterService.interpret` and `PlannerService.generate_plan` catch
  and convert to an explicit abstain (`InterpretationAbstainedError` /
  `PlanningAbstainedError`) rather than ever returning a best-effort guess.
- **Verdict: sound.**

## Tool execution (`mirage.execution.tool_gateway.ToolGateway.execute`)

- **No retry logic exists here at all — by design, not by omission.**
  `execute` performs exactly one attempt. A second attempt requires the
  caller to invoke `execute` again with an incremented `attempt_number`,
  and `execute` unconditionally raises `BlindRetryError` if the effect is
  already `COMMIT_UNKNOWN` or `COMMITTED` (invariant 6/11) before doing
  anything else — there is no retry path that could ever bypass this
  check, since the check is the *first* thing `execute` does.
- Resolving a `COMMIT_UNKNOWN` effect only ever happens through
  `mirage.execution.result_verifier.verify_commit_unknown`, which queries
  the provider's own authoritative record — it never blindly re-invokes
  the tool.
- **Verdict: sound**, and this is the one place a generic "add retries for
  robustness" instinct would have been actively wrong; deliberately absent.

## Handoff and reconciliation (`HandoffController`, `ReconciliationService`)

- Neither retries anything. Both are synchronous, single-pass state
  machines over already-fetched data; the only "waiting" in the whole
  continuity mechanism is for connectivity to return, which is an external
  event the caller (or, in the demo, an operator clicking "Reconnect")
  observes and acts on — not something this code polls or retries for.

## Conclusion

No code changes were needed. Every retry loop in the codebase is bounded
in attempt count, bounded in total wall-clock time, restricted to
genuinely transient exception types, and — most importantly — retries
never cross the one boundary where invariant 6 requires their absence
(tool execution after an uncertain outcome). This review is the Phase 14
deliverable; it found no defect to fix.
