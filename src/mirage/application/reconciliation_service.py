"""Reconciliation orchestration (spec section 31). Drives the
`ReconciliationRun` state machine through branch validation, `COMMIT_UNKNOWN`
verification, effect matching, conflict classification, and — only when
nothing requires manual review — canonicalization.

    Validate event chains          <- mirage.reconciliation.branch_comparator
    Validate checkpoint hashes      (implicit: leases/effects carry their
                                    own checkpoint_hash, cross-checked in
                                    classify_stale_leased_attempts)
    Group effects by fingerprint    <- mirage.reconciliation.effect_matcher
    Detect equivalent actions       <- mirage.reconciliation.conflict_classifier
    Detect contradictory state      <- classify_divergent_committed_effects
    Detect authority violations     <- classify_authority_violations
    Verify COMMIT_UNKNOWN effects   <- mirage.execution.result_verifier
    Classify conflicts              <- this module, orchestrating the above
    Apply resolution rules          <- mirage.reconciliation.canonicalizer
    Produce canonical event sequence + Create canonical branch
                                    <- this module + canonicalizer
    Persist reconciliation report   <- this module

If any classified conflict is not auto-resolvable, the run stops at
`MANUAL_REVIEW_REQUIRED` — canonicalization is never reached, so a
canonical branch is never created for an unresolved conflict.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy.orm import Session

from mirage.domain.branch import ExecutionBranch
from mirage.domain.checkpoint import Checkpoint
from mirage.domain.effect import CanonicalEffect, EffectAttempt
from mirage.domain.enums import (
    ActionClass,
    BranchStatus,
    EffectState,
    EventType,
    ReconciliationStatus,
)
from mirage.domain.lease import ExecutionLease
from mirage.domain.reconciliation import ReconciliationConflict, ReconciliationRun
from mirage.execution.result_verifier import verify_commit_unknown
from mirage.ports.tools import Tool
from mirage.reconciliation.branch_comparator import validate_task_event_chain
from mirage.reconciliation.canonicalizer import (
    build_canonical_branch,
    merge_verified_facts,
    select_canonical_effects,
)
from mirage.reconciliation.conflict_classifier import (
    ClassifiedConflict,
    classify_authority_violations,
    classify_divergent_committed_effects,
    classify_duplicate_fingerprint_groups,
    classify_stale_leased_attempts,
)
from mirage.reconciliation.effect_matcher import find_duplicate_fingerprint_groups
from mirage.reconciliation.reconciliation_report import ReconciliationReport
from mirage.storage.event_ledger import EventLedger, LedgerTamperError
from mirage.storage.repositories import (
    SqlBranchRepository,
    SqlEffectRepository,
    SqlReconciliationRepository,
)


class ReconciliationService:
    def reconcile(
        self,
        session: Session,
        ledger: EventLedger,
        task_id: str,
        cloud_branch: ExecutionBranch,
        local_branch: ExecutionBranch,
        effects: list[CanonicalEffect],
        attempts: list[EffectAttempt],
        leases: list[ExecutionLease],
        action_class_by_effect: dict[str, ActionClass],
        tool_name_by_effect: dict[str, str],
        tools: dict[str, Tool],
        cloud_checkpoint: Checkpoint,
        local_checkpoint: Checkpoint,
        now: datetime,
    ) -> ReconciliationReport:
        recon_repo = SqlReconciliationRepository(session)
        branch_repo = SqlBranchRepository(session)
        effect_repo = SqlEffectRepository(session)

        run = ReconciliationRun.create(task_id, cloud_branch.id, local_branch.id, now)
        ledger.append(session, task_id, None, EventType.RECONCILIATION_STARTED, {}, now)
        run = run.transition_to(ReconciliationStatus.VALIDATING_BRANCHES, now)

        try:
            validate_task_event_chain(session, ledger, task_id)
        except LedgerTamperError as exc:
            run = run.transition_to(ReconciliationStatus.FAILED, now)
            recon_repo.save(run)
            ledger.append(
                session, task_id, None, EventType.RECONCILIATION_FAILED, {"reason": str(exc)}, now
            )
            return self._report(run, effects)

        run = run.transition_to(ReconciliationStatus.MATCHING_EFFECTS, now)

        attempts_by_effect: dict[str, list[EffectAttempt]] = {}
        for attempt in attempts:
            attempts_by_effect.setdefault(attempt.effect_id, []).append(attempt)

        # Step 7: verify any still-uncertain effects before classifying
        # conflicts - a resolved COMMIT_UNKNOWN changes what "conflicting"
        # even means.
        resolved_effects: list[CanonicalEffect] = []
        for effect in effects:
            if effect.state == EffectState.COMMIT_UNKNOWN:
                tool_name = tool_name_by_effect.get(effect.id)
                tool = tools.get(tool_name) if tool_name else None
                effect_attempts = sorted(
                    attempts_by_effect.get(effect.id, ()), key=lambda a: a.attempt_number
                )
                if tool is not None and effect_attempts:
                    verified_effect, receipt = verify_commit_unknown(
                        effect, effect_attempts[-1], tool, now
                    )
                    effect_repo.save_effect(verified_effect)
                    if receipt is not None:
                        effect_repo.save_receipt(receipt)
                    resolved_effects.append(verified_effect)
                    continue
            resolved_effects.append(effect)

        duplicate_groups = find_duplicate_fingerprint_groups(resolved_effects)

        run = run.transition_to(ReconciliationStatus.CLASSIFYING_CONFLICTS, now)
        conflicts: list[ClassifiedConflict] = []
        conflicts += classify_duplicate_fingerprint_groups(duplicate_groups)
        conflicts += classify_divergent_committed_effects(resolved_effects)
        conflicts += classify_authority_violations(
            attempts, {lease.id: lease for lease in leases}, action_class_by_effect
        )
        conflicts += classify_stale_leased_attempts(
            attempts,
            {lease.id: lease for lease in leases},
            {effect.id: effect for effect in resolved_effects},
            canonical_checkpoint_hash=local_checkpoint.state_hash,
            canonical_execution_epoch=local_branch.execution_epoch,
        )

        for conflict in conflicts:
            ledger.append(
                session,
                task_id,
                None,
                EventType.CONFLICT_DETECTED,
                {"conflict_type": conflict.conflict_type.value, "description": conflict.description},
                now,
            )

        run = run.with_conflicts(
            tuple(
                ReconciliationConflict(
                    conflict_type=c.conflict_type,
                    description=c.description,
                    related_effect_ids=c.related_effect_ids,
                )
                for c in conflicts
            )
        )

        if any(not c.auto_resolvable for c in conflicts):
            run = run.transition_to(ReconciliationStatus.MANUAL_REVIEW_REQUIRED, now)
            recon_repo.save(run)
            return self._report(run, resolved_effects)

        run = run.transition_to(ReconciliationStatus.RESOLVING, now)
        # Automatic rule: identical verified facts merge. Kept for callers
        # that want the merged set even though it isn't stored on
        # ReconciliationRun itself (no field for it — facts live on
        # checkpoints/capsules, not on the reconciliation record).
        merge_verified_facts(cloud_checkpoint.verified_facts, local_checkpoint.verified_facts)
        canonical_effects = select_canonical_effects(resolved_effects, duplicate_groups)

        run = run.transition_to(ReconciliationStatus.CANONICALIZING, now)
        canonical_branch = build_canonical_branch(
            task_id, local_branch.id, local_branch.execution_epoch + 1, now
        )
        branch_repo.save(canonical_branch)
        for branch in (cloud_branch, local_branch):
            if branch.status != BranchStatus.CLOSED:
                branch_repo.save(branch.transition_to(BranchStatus.CLOSED, now))

        run = run.transition_to(ReconciliationStatus.COMPLETED, now)
        run = run.model_copy(
            update={"canonical_branch_id": canonical_branch.id, "resolution": "canonicalized"}
        )
        recon_repo.save(run)
        ledger.append(
            session, task_id, canonical_branch.id, EventType.RECONCILIATION_COMPLETED, {}, now
        )

        return self._report(run, canonical_effects)

    @staticmethod
    def _report(run: ReconciliationRun, effects: Sequence[CanonicalEffect]) -> ReconciliationReport:
        committed = [e for e in effects if e.state == EffectState.COMMITTED]
        distinct_fingerprints = {e.semantic_fingerprint for e in committed}
        duplicate_effect_count = max(len(committed) - len(distinct_fingerprints), 0)
        return ReconciliationReport(
            reconciliation_run_id=run.id,
            task_id=run.task_id,
            status=run.status,
            canonical_branch_id=run.canonical_branch_id,
            conflicts=run.conflicts,
            duplicate_effect_count=duplicate_effect_count,
            conflict_detection_count=len(run.conflicts),
            canonical_committed_effect_count=len(distinct_fingerprints),
            resolution=run.resolution,
        )
