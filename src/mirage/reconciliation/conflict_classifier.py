"""Conflict classification (spec section 31 step 8; section 32's automatic
vs. manual-review rules).

Each classifier function below implements one concrete, deterministic rule
from spec section 32 — not a generic "detect any conflict" heuristic.
Facts and plan-step contradictions are freeform text in this prototype, so
genuine NLP-style contradiction detection is out of scope; what's
implemented here is exactly what's mechanically checkable from typed data:
duplicate fingerprints, divergent committed effects for the same logical
action, and lease/authority mismatches.
"""

from __future__ import annotations

from dataclasses import dataclass

from mirage.domain.effect import CanonicalEffect, EffectAttempt
from mirage.domain.enums import ActionClass, ConflictType, EffectState, EffectType
from mirage.domain.lease import ExecutionLease
from mirage.execution.lease_authority import (
    LeaseValidationContext,
    LeaseValidationError,
    validate_lease_for_action,
)
from mirage.reconciliation.effect_matcher import (
    EffectFingerprintGroup,
    group_effects_by_logical_action,
)


@dataclass(frozen=True)
class ClassifiedConflict:
    conflict_type: ConflictType
    description: str
    related_effect_ids: tuple[str, ...] = ()
    auto_resolvable: bool = False


def classify_duplicate_fingerprint_groups(
    groups: list[EffectFingerprintGroup],
) -> list[ClassifiedConflict]:
    """Automatic rule: "Equivalent duplicate proposal with one committed
    effect -> retain committed effect once." A group with more than one
    committed effect is a bug-shaped conflict (Phase 05's registry should
    prevent this) and is never silently resolved (invariant 13)."""
    conflicts = []
    for group in groups:
        committed = [e for e in group.effects if e.state == EffectState.COMMITTED]
        if len(committed) <= 1:
            conflicts.append(
                ClassifiedConflict(
                    conflict_type=ConflictType.DUPLICATE_EQUIVALENT_EFFECT,
                    description=(
                        f"{len(group.effects)} equivalent proposal(s) for fingerprint "
                        f"{group.fingerprint}"
                    ),
                    related_effect_ids=tuple(e.id for e in group.effects),
                    auto_resolvable=True,
                )
            )
        else:
            conflicts.append(
                ClassifiedConflict(
                    conflict_type=ConflictType.IRREVERSIBLE_EFFECT_CONFLICT,
                    description=(
                        f"multiple committed effects share fingerprint {group.fingerprint}"
                    ),
                    related_effect_ids=tuple(e.id for e in committed),
                    auto_resolvable=False,
                )
            )
    return conflicts


def _classify_divergent_kind(effects: list[CanonicalEffect]) -> ConflictType:
    effect_type = effects[0].effect_type
    if effect_type == EffectType.SEND_EMAIL:
        recipients = {tuple(e.canonical_target.get("recipients", ())) for e in effects}
        if len(recipients) > 1:
            return ConflictType.IRREVERSIBLE_EFFECT_CONFLICT
    if effect_type == EffectType.CREATE_CALENDAR_EVENT:
        times = {e.canonical_target.get("start_time") for e in effects}
        if len(times) > 1:
            return ConflictType.IRREVERSIBLE_EFFECT_CONFLICT
    if effect_type in (EffectType.CREATE_FILE, EffectType.UPDATE_FILE):
        hashes = {e.canonical_payload.get("content_hash") for e in effects}
        if len(hashes) > 1:
            return ConflictType.RESOURCE_VERSION_CONFLICT
    return ConflictType.IRREVERSIBLE_EFFECT_CONFLICT


def classify_divergent_committed_effects(effects: list[CanonicalEffect]) -> list[ClassifiedConflict]:
    """Manual review: two branches each committed a *different* (different
    fingerprint) effect for the same logical action — e.g. conflicting
    recipients, conflicting calendar times, conflicting artifact versions.
    Always manual review (spec section 32); never auto-merged."""
    conflicts = []
    for logical_action_id, group in group_effects_by_logical_action(effects).items():
        committed = [e for e in group if e.state == EffectState.COMMITTED]
        distinct_fingerprints = {e.semantic_fingerprint for e in committed}
        if len(committed) > 1 and len(distinct_fingerprints) > 1:
            conflicts.append(
                ClassifiedConflict(
                    conflict_type=_classify_divergent_kind(committed),
                    description=(
                        f"multiple distinct committed effects for logical action "
                        f"'{logical_action_id}'"
                    ),
                    related_effect_ids=tuple(e.id for e in committed),
                    auto_resolvable=False,
                )
            )
    return conflicts


def classify_authority_violations(
    attempts: list[EffectAttempt],
    leases_by_id: dict[str, ExecutionLease],
    action_class_by_effect: dict[str, ActionClass],
) -> list[ClassifiedConflict]:
    """An attempt is an authority violation if the lease it references
    never actually permitted the action class it attempted.
    `mirage.execution.tool_gateway` validates this *before* any attempt is
    made, so finding one here means something bypassed the gateway
    entirely (direct DB write, tampering) — always manual review."""
    conflicts = []
    for attempt in attempts:
        lease = leases_by_id.get(attempt.lease_id)
        action_class = action_class_by_effect.get(attempt.effect_id)
        if lease is None or action_class is None:
            continue
        try:
            validate_lease_for_action(
                lease,
                LeaseValidationContext(
                    task_id=lease.task_id,
                    branch_id=lease.branch_id,
                    execution_epoch=lease.execution_epoch,
                    checkpoint_hash=lease.checkpoint_hash,
                    action_class=action_class,
                    now=attempt.started_at,
                ),
            )
        except LeaseValidationError as exc:
            if "prohibited" in str(exc) or "not permitted" in str(exc):
                conflicts.append(
                    ClassifiedConflict(
                        conflict_type=ConflictType.AUTHORITY_VIOLATION,
                        description=(
                            f"attempt {attempt.id} used lease {lease.id} for unauthorized "
                            f"action {action_class.value}"
                        ),
                        related_effect_ids=(attempt.effect_id,),
                        auto_resolvable=False,
                    )
                )
    return conflicts


def classify_stale_leased_attempts(
    attempts: list[EffectAttempt],
    leases_by_id: dict[str, ExecutionLease],
    effects_by_id: dict[str, CanonicalEffect],
    canonical_checkpoint_hash: str,
    canonical_execution_epoch: int,
) -> list[ClassifiedConflict]:
    """Automatic rule: "Stale local action outside lease -> reject local
    action." An attempt whose lease is bound to a checkpoint/epoch the
    final canonical timeline has since superseded is stale — reject it
    automatically, but only when it never actually committed (a stale
    lease that somehow produced a COMMITTED effect is far more serious
    than this rule covers and surfaces via the divergent-effect checks
    instead)."""
    conflicts = []
    for attempt in attempts:
        lease = leases_by_id.get(attempt.lease_id)
        effect = effects_by_id.get(attempt.effect_id)
        if lease is None or effect is None or effect.state == EffectState.COMMITTED:
            continue
        is_stale = (
            lease.checkpoint_hash != canonical_checkpoint_hash
            or lease.execution_epoch != canonical_execution_epoch
        )
        if is_stale:
            conflicts.append(
                ClassifiedConflict(
                    conflict_type=ConflictType.STALE_STATE,
                    description=(
                        f"attempt {attempt.id} used a lease bound to a superseded "
                        "checkpoint/epoch"
                    ),
                    related_effect_ids=(attempt.effect_id,),
                    auto_resolvable=True,
                )
            )
    return conflicts
