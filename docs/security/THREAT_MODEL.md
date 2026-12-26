# Threat Model

Status: drafted in Phase 00, finalized in Phase 14. This is a research
prototype threat model — it covers the mocked system as built, not a
production deployment.

## Assets

- Task/plan/checkpoint/capsule state (SQLite).
- Execution leases (authority to invoke simulated tools).
- Canonical effect records (source of truth for "did this external effect
  happen").
- Secrets: `ANTHROPIC_API_KEY`, any future provider credentials (env vars
  only, never committed — see `SECURITY.md`).

## Threats considered

| Threat | Mitigation |
|---|---|
| Model calls a tool directly, bypassing lease/effect checks | Tools are only reachable through `mirage.execution.tool_gateway`; model adapters have no tool-execution capability, only proposal (spec section 24) |
| Model claims an action succeeded that didn't commit | Output guardrails: a model cannot claim completion unless effect state is `COMMITTED` (spec section 42) |
| Local model granted more authority than cloud model | Lease policy enforces local ⊆ cloud action classes by default (spec section 22); tested explicitly in Phase 06 |
| Stale or revoked lease reused | Lease validity bound to checkpoint hash + execution epoch + nonce; revoked/expired leases never re-validate (Phase 06 property tests) |
| Duplicate external effect from retried/reworded request | Semantic effect identity (Phase 05) collapses equivalent effects to one fingerprint before any tool attempt |
| Event ledger tampering | Hash-chained ledger events (`previous_event_hash`); tampering detected on replay (Phase 02) |
| Capsule tampering in transit | `capsule_hash` / `checkpoint_hash` verified before a capsule is accepted for local rehydration (Phase 08–09) |
| Prompt injection via user message or tool output | Treated as inert data — no dynamic code execution, no shell execution, no arbitrary URL fetch from model output (spec section 42) |
| Secret leakage via logs | `mirage.security.redaction` strips secret-shaped keys and drops verbose/prompt fields before any log line is emitted |
| Path traversal via generated artifact names | Artifact paths validated/restricted (Phase 14, `mirage.security.validation`) |

## Out of scope

Real production authentication, real payment/financial systems, real email
delivery, multi-tenant isolation — all explicitly excluded by the prime
directive (spec sections 0, 4.2).
