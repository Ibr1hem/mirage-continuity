/**
 * Maps a backend status string to one of the six semantic tones from
 * spec section 39's visual language. Pure lookup logic only - the actual
 * Tailwind classes for each tone live in `components/StatusBadge.tsx` so
 * Tailwind's content scanner (which only globs `app/`, `components/`,
 * `features/`) can see them as static strings.
 */
export type Tone = "cloud" | "local" | "canonical" | "warning" | "conflict" | "verified" | "muted";

const TASK_STATUS_TONE: Record<string, Tone> = {
  CREATED: "muted",
  INTERPRETING: "cloud",
  PLANNING: "cloud",
  RUNNING_CLOUD: "cloud",
  CHECKPOINTING: "canonical",
  HANDOFF_PENDING: "canonical",
  RUNNING_LOCAL: "local",
  RECONNECTING: "canonical",
  RECONCILING: "canonical",
  COMPLETED: "verified",
  FAILED: "conflict",
  ABSTAINED: "warning",
  CANCELLED: "muted",
};

const EFFECT_STATE_TONE: Record<string, Tone> = {
  PROPOSED: "muted",
  NORMALIZED: "muted",
  AUTHORIZED: "muted",
  COMMITTING: "cloud",
  COMMIT_UNKNOWN: "warning",
  COMMITTED: "verified",
  REJECTED: "conflict",
  FAILED: "conflict",
  COMPENSATION_REQUIRED: "warning",
  COMPENSATED: "verified",
};

const RECONCILIATION_STATUS_TONE: Record<string, Tone> = {
  CREATED: "muted",
  VALIDATING_BRANCHES: "cloud",
  MATCHING_EFFECTS: "cloud",
  CLASSIFYING_CONFLICTS: "cloud",
  RESOLVING: "canonical",
  CANONICALIZING: "canonical",
  COMPLETED: "verified",
  FAILED: "conflict",
  MANUAL_REVIEW_REQUIRED: "warning",
};

export function taskStatusTone(status: string): Tone {
  return TASK_STATUS_TONE[status] ?? "muted";
}

export function effectStateTone(state: string): Tone {
  return EFFECT_STATE_TONE[state] ?? "muted";
}

export function reconciliationStatusTone(status: string): Tone {
  return RECONCILIATION_STATUS_TONE[status] ?? "muted";
}

export function modelHealthTone(available: boolean): Tone {
  return available ? "verified" : "conflict";
}

/**
 * A ledger event's tone, derived from its `event_type` string (dotted
 * names like `effect.commit_unknown`, `reconciliation.completed` — see
 * `mirage.domain.enums.EventType`). No endpoint exposes branch *type* per
 * `branch_id` on a timeline event, only `branch_id` itself, so the
 * timeline visualization colors by what actually happened, not by which
 * branch it happened on.
 */
export function eventTone(eventType: string): Tone {
  if (/(failed|rejected|tamper|conflict)/.test(eventType)) return "conflict";
  if (/(commit_unknown|abstained|manual_review)/.test(eventType)) return "warning";
  if (/(committed|completed|validated)/.test(eventType)) return "verified";
  if (/(handoff|capsule|checkpoint|reconciliation)/.test(eventType)) return "canonical";
  return "cloud";
}
