"""Result verification: resolving `COMMIT_UNKNOWN` (spec sections 24, 29,
31; invariants 5/6). This is the *only* sanctioned way a `COMMIT_UNKNOWN`
effect may move forward — by consulting the provider's own authoritative
record (`tool.query`), never by re-attempting the action.

Three outcomes:
- The provider shows the attempt succeeded -> `COMMITTED` with a verified
  receipt (this is the "commit-then-timeout" resolution: the original
  effect is confirmed, no duplicate is ever sent).
- The provider has no record at all -> `FAILED` (it genuinely never
  committed).
- The provider itself is still uncertain (rare, but modeled) -> no state
  change; the caller must verify again later. This is never silently
  collapsed into `FAILED` (invariant 5).
"""

from __future__ import annotations

from datetime import datetime

from mirage.domain.effect import CanonicalEffect, EffectAttempt, EffectReceipt
from mirage.domain.enums import EffectAttemptStatus, EffectState
from mirage.ports.tools import Tool


class VerificationError(Exception):
    pass


def verify_commit_unknown(
    effect: CanonicalEffect,
    attempt: EffectAttempt,
    tool: Tool,
    now: datetime,
) -> tuple[CanonicalEffect, EffectReceipt | None]:
    if effect.state != EffectState.COMMIT_UNKNOWN:
        raise VerificationError(
            f"effect {effect.id} is not COMMIT_UNKNOWN (state={effect.state.value}); nothing to verify"
        )

    idempotency_key = f"{effect.id}:{attempt.attempt_number}"
    provider_record = tool.query(idempotency_key)

    if provider_record is None:
        return effect.transition_to(EffectState.FAILED, now), None

    if provider_record.outcome == EffectAttemptStatus.SUCCEEDED:
        receipt = EffectReceipt.create(
            effect_id=effect.id,
            attempt_id=attempt.id,
            receipt_payload=provider_record.receipt_payload,
            now=now,
            provider_reference=provider_record.provider_reference,
        ).mark_verified(now)
        return effect.transition_to(EffectState.COMMITTED, now), receipt

    if provider_record.outcome == EffectAttemptStatus.COMMIT_UNKNOWN:
        # Still genuinely unresolved - invariant 5: never silently
        # collapsed into FAILED. No state change; caller must verify again.
        return effect, None

    return effect.transition_to(EffectState.FAILED, now), None
