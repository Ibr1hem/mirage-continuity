"""Reconciliation report (spec section 31 step 12: "Persist reconciliation
report"). A read-oriented summary of a `ReconciliationRun`, including the
patent-critical metrics spec section 35 assigns to this component
(`duplicate_effect_rate`, `conflict_detection_rate` are computed from
`duplicate_effect_count`/`conflict_detection_count` at the experiment
level — Phase 11 — from counts this report already carries).
"""

from __future__ import annotations

from pydantic import BaseModel

from mirage.domain.enums import ReconciliationStatus
from mirage.domain.reconciliation import ReconciliationConflict


class ReconciliationReport(BaseModel):
    reconciliation_run_id: str
    task_id: str
    status: ReconciliationStatus
    canonical_branch_id: str | None
    conflicts: tuple[ReconciliationConflict, ...]
    duplicate_effect_count: int
    conflict_detection_count: int
    canonical_committed_effect_count: int
    resolution: str | None
