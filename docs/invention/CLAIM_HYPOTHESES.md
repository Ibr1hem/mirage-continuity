# Claim Hypotheses

Working hypotheses for patent claims, to be validated against the finished
implementation and experiment results in Phase 15. These are hypotheses, not
filed claims, and must not be presented as legal conclusions.

1. **Semantic-state handoff, not chat replay.** A method for transferring
   in-progress AI agent execution state between heterogeneous models via a
   typed capsule that separates verified facts, plan progress, pending
   actions, and permissions — as opposed to transferring raw conversation
   history or hidden model state.

2. **Canonical semantic effect identity.** A method for computing a
   content-addressed identity for an intended external effect (e.g., "send
   this email to this resolved recipient with this content") that is
   invariant to wording, model, request formatting, and attempt metadata,
   used to prevent duplicate commitment of equivalent effects across models
   and branches.

3. **Restricted-authority execution lease bound to causal epoch.** A method
   for scoping a receiving model's tool-execution authority to an explicit,
   expiring, revocable lease bound to a specific checkpoint hash and
   execution epoch, such that a stale or revoked lease can never authorize
   execution in a newer epoch.

4. **Uncertain-commit state as a first-class value.** Treating
   `COMMIT_UNKNOWN` (acknowledgement lost after a possible commit) as a
   distinct, non-`FAILED`, non-retryable-by-default state that must be
   resolved by verification against the effect provider before any
   compensating or duplicate action is taken.

5. **Deterministic branch reconciliation.** A method for merging two
   divergent execution branches (cloud, local) that matches effects by
   semantic fingerprint rather than branch-local IDs, and produces one
   canonical timeline while flagging genuinely conflicting irreversible
   effects for manual review rather than silently merging them.

## Validation plan

Each hypothesis above is tested by specific experiment scenarios (spec
section 34) and measured by specific metrics (spec section 35,
`duplicate_effect_rate`, `incorrect_resume_rate`, `conflict_detection_rate`).
See `docs/invention/PATENT_EVIDENCE_INDEX.md` for the finalized traceability
table.
