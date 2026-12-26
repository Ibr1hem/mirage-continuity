# Prior Art Boundaries

This document records what MIRAGE is deliberately **not** claiming novelty
over, to keep the invention nucleus (see `INVENTION_NUCLEUS.md`) sharply
scoped. It is a working boundary list, not a formal prior-art search.

## Known adjacent techniques MIRAGE builds on but does not claim

- **Idempotency keys / request-ID deduplication** (common in payment and
  messaging APIs). MIRAGE's semantic effect identity is distinguished from
  this by being computed from normalized *intended meaning* (recipient,
  purpose, artifact content hash) rather than from a request identifier or
  raw payload — it survives changes in wording, model, and request shape
  (Baseline C in `docs/experiments/BASELINES.md` exists specifically to
  demonstrate this gap).
- **Checkpointing in distributed systems / workflow engines** (e.g., saga
  patterns, workflow retries). MIRAGE's checkpoint is semantic (typed facts,
  plan state, uncertain effects) rather than a serialized execution frame or
  raw retry cursor.
- **Model context transfer / prompt chaining.** Passing a summary or
  transcript between LLM calls is common practice. MIRAGE is distinguished by
  the explicit separation of verified vs. inferred state, and by binding
  transferred authority to a lease rather than passing raw tool credentials
  or unrestricted capability.
- **Two-phase commit / distributed transactions.** MIRAGE does not implement
  2PC. `COMMIT_UNKNOWN` handling is closer to reconciliation-after-the-fact
  than to transactional consensus, because the external effect providers
  (real email/calendar systems) are not assumed to support a commit protocol.

## What must stay in-scope for the novelty argument

- The combination of (a) semantic checkpoint, (b) model-independent capsule,
  (c) scoped execution lease bound to a causal epoch, (d) canonical semantic
  effect identity, and (e) deterministic branch reconciliation, applied
  specifically to **cross-model AI agent handoff under uncertain external
  effect commitment**, is the claimed combination — not any single
  technique in isolation.

This document should be revisited once a real prior-art search is performed;
until then, treat it as an internal scoping aid only.
