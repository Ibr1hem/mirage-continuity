/**
 * Zod schemas mirroring the backend's Pydantic domain entities
 * (`mirage.domain.*`, exposed as-is by `mirage_api`'s read endpoints - see
 * `apps/api/src/mirage_api/schemas.py`'s own docstring on why). Every
 * effect-type-specific / scenario-specific field (canonical_target,
 * canonical_payload, request_payload, receipt_payload, configuration,
 * metrics, result) is deliberately `z.record(z.string(), z.unknown())` /
 * `z.unknown()` rather than exhaustively typed - the backend itself stores
 * these as opaque `dict[str, Any]` because their shape depends on effect
 * type or scenario family, not because we didn't bother typing them.
 */
import { z } from "zod";

export const taskStatusSchema = z.enum([
  "CREATED",
  "INTERPRETING",
  "PLANNING",
  "RUNNING_CLOUD",
  "CHECKPOINTING",
  "HANDOFF_PENDING",
  "RUNNING_LOCAL",
  "RECONNECTING",
  "RECONCILING",
  "COMPLETED",
  "FAILED",
  "ABSTAINED",
  "CANCELLED",
]);
export type TaskStatus = z.infer<typeof taskStatusSchema>;

export const failureModeSchema = z.enum([
  "NONE",
  "FAIL_BEFORE_COMMIT",
  "COMMIT_THEN_TIMEOUT",
  "DELAY_ACKNOWLEDGEMENT",
  "CORRUPTED_RECEIPT",
  "DISCONNECT_BEFORE_TOOL",
  "DISCONNECT_DURING_TOOL",
  "DISCONNECT_AFTER_TOOL",
  "STALE_CAPSULE",
  "LEASE_EXPIRED",
  "LEASE_REVOKED",
  "LOCAL_MODEL_UNAVAILABLE",
]);
export type FailureMode = z.infer<typeof failureModeSchema>;

export const effectStateSchema = z.enum([
  "PROPOSED",
  "NORMALIZED",
  "AUTHORIZED",
  "COMMITTING",
  "COMMIT_UNKNOWN",
  "COMMITTED",
  "REJECTED",
  "FAILED",
  "COMPENSATION_REQUIRED",
  "COMPENSATED",
]);
export type EffectState = z.infer<typeof effectStateSchema>;

export const reconciliationStatusSchema = z.enum([
  "CREATED",
  "VALIDATING_BRANCHES",
  "MATCHING_EFFECTS",
  "CLASSIFYING_CONFLICTS",
  "RESOLVING",
  "CANONICALIZING",
  "COMPLETED",
  "FAILED",
  "MANUAL_REVIEW_REQUIRED",
]);
export type ReconciliationStatus = z.infer<typeof reconciliationStatusSchema>;

export const taskSchema = z.object({
  id: z.string(),
  original_user_message: z.string(),
  normalized_user_message: z.string(),
  objective: z.string().nullable(),
  status: taskStatusSchema,
  active_branch_id: z.string().nullable(),
  active_plan_version: z.number().nullable(),
  created_at: z.string(),
  updated_at: z.string(),
  completed_at: z.string().nullable(),
});
export type Task = z.infer<typeof taskSchema>;

export const ledgerEventSchema = z.object({
  id: z.string(),
  task_id: z.string(),
  branch_id: z.string().nullable(),
  event_type: z.string(),
  sequence: z.number(),
  causal_parent_id: z.string().nullable(),
  payload: z.record(z.string(), z.unknown()),
  payload_hash: z.string(),
  previous_event_hash: z.string().nullable(),
  recorded_at: z.string(),
});
export type LedgerEvent = z.infer<typeof ledgerEventSchema>;

export const checkpointSchema = z.object({
  id: z.string(),
  task_id: z.string(),
  branch_id: z.string(),
  sequence: z.number(),
  plan_version: z.number(),
  completed_step_ids: z.array(z.string()),
  active_step_id: z.string().nullable(),
  verified_facts: z.array(z.string()),
  assumptions: z.array(z.string()),
  pending_actions: z.array(z.string()),
  uncertain_effect_ids: z.array(z.string()),
  state_hash: z.string(),
  created_at: z.string(),
});
export type Checkpoint = z.infer<typeof checkpointSchema>;

export const planStepSchema = z.object({
  id: z.string(),
  type: z.string(),
  description: z.string(),
  dependencies: z.array(z.string()),
  status: z.string(),
  tool_name: z.string().nullable(),
  risk_level: z.string(),
  action_class: z.string().nullable(),
  logical_action_id: z.string().nullable(),
  result_reference: z.string().nullable(),
});

export const planSchema = z.object({
  id: z.string(),
  task_id: z.string(),
  version: z.number(),
  steps: z.array(planStepSchema),
  completion_conditions: z.array(z.string()),
  created_by_model: z.string(),
  created_at: z.string(),
});

export const capsuleSchema = z.object({
  id: z.string(),
  schema_version: z.string(),
  task_id: z.string(),
  source_branch_id: z.string(),
  execution_epoch: z.number(),
  objective: z.string(),
  constraints: z.array(z.string()),
  plan_snapshot: planSchema,
  completed_steps: z.array(z.string()),
  active_step: z.string().nullable(),
  verified_facts: z.array(z.string()),
  assumptions: z.array(z.string()),
  evidence_references: z.array(z.string()),
  committed_effects: z.array(z.string()),
  uncertain_effects: z.array(z.string()),
  pending_actions: z.array(z.string()),
  allowed_action_classes: z.array(z.string()),
  prohibited_action_classes: z.array(z.string()),
  checkpoint_hash: z.string(),
  parent_capsule_hash: z.string().nullable(),
  capsule_hash: z.string(),
  created_at: z.string(),
});
export type Capsule = z.infer<typeof capsuleSchema>;

export const canonicalEffectSchema = z.object({
  id: z.string(),
  task_id: z.string(),
  logical_action_id: z.string(),
  effect_type: z.string(),
  canonical_target: z.record(z.string(), z.unknown()),
  canonical_payload: z.record(z.string(), z.unknown()),
  semantic_fingerprint: z.string(),
  checkpoint_hash: z.string().nullable(),
  execution_epoch: z.number(),
  state: effectStateSchema,
  created_at: z.string(),
  updated_at: z.string(),
});
export type CanonicalEffect = z.infer<typeof canonicalEffectSchema>;

export const effectAttemptSchema = z.object({
  id: z.string(),
  effect_id: z.string(),
  branch_id: z.string(),
  lease_id: z.string(),
  attempt_number: z.number(),
  request_payload: z.record(z.string(), z.unknown()),
  request_hash: z.string(),
  provider_request_id: z.string().nullable(),
  status: z.string(),
  started_at: z.string(),
  completed_at: z.string().nullable(),
  error_code: z.string().nullable(),
});
export type EffectAttempt = z.infer<typeof effectAttemptSchema>;

export const effectReceiptSchema = z.object({
  id: z.string(),
  effect_id: z.string(),
  attempt_id: z.string(),
  provider_reference: z.string().nullable(),
  receipt_payload: z.record(z.string(), z.unknown()),
  verified: z.boolean(),
  verified_at: z.string().nullable(),
  created_at: z.string(),
});
export type EffectReceipt = z.infer<typeof effectReceiptSchema>;

export const effectDetailSchema = z.object({
  effect: canonicalEffectSchema,
  attempts: z.array(effectAttemptSchema),
  receipts: z.array(effectReceiptSchema),
  duplicate_effect_ids: z.array(z.string()),
});
export type EffectDetail = z.infer<typeof effectDetailSchema>;

export const reconciliationConflictSchema = z.object({
  conflict_type: z.string(),
  description: z.string(),
  related_effect_ids: z.array(z.string()),
  related_branch_ids: z.array(z.string()),
});

export const reconciliationRunSchema = z.object({
  id: z.string(),
  task_id: z.string(),
  cloud_branch_id: z.string(),
  local_branch_id: z.string(),
  status: reconciliationStatusSchema,
  conflicts: z.array(reconciliationConflictSchema),
  resolution: z.string().nullable(),
  canonical_branch_id: z.string().nullable(),
  started_at: z.string(),
  completed_at: z.string().nullable(),
});
export type ReconciliationRun = z.infer<typeof reconciliationRunSchema>;

export const experimentRunSchema = z.object({
  id: z.string(),
  scenario_name: z.string(),
  baseline_name: z.string(),
  configuration: z.record(z.string(), z.unknown()),
  status: z.string(),
  metrics: z.record(z.string(), z.number()),
  result: z.record(z.string(), z.unknown()),
  started_at: z.string(),
  completed_at: z.string().nullable(),
});
export type ExperimentRun = z.infer<typeof experimentRunSchema>;

export const experimentReportSchema = z.object({
  scenario_runs: z.array(z.record(z.string(), z.unknown())),
  baseline_comparison: z.array(z.record(z.string(), z.unknown())),
  summary: z.object({
    scenario_count: z.number(),
    scenario_completion_rate: z.number(),
    scenario_duplicate_effect_total: z.number(),
    baseline_duplicate_rates: z.record(z.string(), z.number()),
  }),
});
export type ExperimentReport = z.infer<typeof experimentReportSchema>;

export const modelHealthSchema = z.object({
  model_id: z.string(),
  available: z.boolean(),
  latency_ms: z.number().nullable(),
  error: z.string().nullable(),
});
export type ModelHealth = z.infer<typeof modelHealthSchema>;

export const systemModelsSchema = z.object({
  cloud: modelHealthSchema,
  local: modelHealthSchema,
});
export type SystemModels = z.infer<typeof systemModelsSchema>;

export const systemStatusSchema = z.object({
  env: z.string(),
  dev_routes_enabled: z.boolean(),
  cloud_model: z.string(),
  local_model: z.string(),
  database_url: z.string(),
});
export type SystemStatus = z.infer<typeof systemStatusSchema>;

export const scenarioSummarySchema = z.object({
  name: z.string(),
  description: z.string(),
  family: z.string(),
  seed: z.number(),
  tool_failure_mode: failureModeSchema,
});
export type ScenarioSummary = z.infer<typeof scenarioSummarySchema>;

export const errorEnvelopeSchema = z.object({
  error_code: z.string(),
  message: z.string(),
  request_id: z.string().nullable(),
});
export type ErrorEnvelope = z.infer<typeof errorEnvelopeSchema>;
