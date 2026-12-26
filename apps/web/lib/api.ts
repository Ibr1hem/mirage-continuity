/**
 * Typed client for the MIRAGE HTTP API (spec section 36). Every response
 * is validated against the Zod schemas in `./types` before use - the API
 * layer is a trust boundary, not just a network detail, so a shape drift
 * between backend and frontend fails loudly here instead of surfacing as
 * a confusing `undefined` deep in a component.
 */
import { z } from "zod";
import {
  type Capsule,
  type Checkpoint,
  type EffectDetail,
  type ErrorEnvelope,
  type ExperimentReport,
  type ExperimentRun,
  type FailureMode,
  type LedgerEvent,
  type ReconciliationRun,
  type Task,
  canonicalEffectSchema,
  capsuleSchema,
  checkpointSchema,
  effectDetailSchema,
  errorEnvelopeSchema,
  experimentReportSchema,
  experimentRunSchema,
  ledgerEventSchema,
  reconciliationRunSchema,
  scenarioSummarySchema,
  systemModelsSchema,
  systemStatusSchema,
  taskSchema,
  type ScenarioSummary,
  type SystemStatus,
  type SystemModels,
} from "./types";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly envelope: ErrorEnvelope,
  ) {
    super(envelope.message);
    this.name = "ApiError";
  }
}

async function request<T>(
  path: string,
  schema: z.ZodType<T>,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
    cache: "no-store",
  });

  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const parsed = errorEnvelopeSchema.safeParse(body);
    throw new ApiError(
      response.status,
      parsed.success
        ? parsed.data
        : { error_code: "UNKNOWN_ERROR", message: response.statusText, request_id: null },
    );
  }

  if (response.status === 204) {
    return schema.parse(null);
  }

  const body: unknown = await response.json();
  return schema.parse(body);
}

async function requestVoid(path: string, init?: RequestInit): Promise<void> {
  await request(path, z.null(), init);
}

// --- Health / system -------------------------------------------------

export function getHealth() {
  return request("/api/v1/health", z.object({ status: z.string(), env: z.string() }));
}

export function getSystemStatus(): Promise<SystemStatus> {
  return request("/api/v1/system/status", systemStatusSchema);
}

export function getSystemModels(): Promise<SystemModels> {
  return request("/api/v1/system/models", systemModelsSchema);
}

// --- Tasks -------------------------------------------------------------

export interface CreateTaskInput {
  message: string;
  scenario?: {
    tool_failure_mode?: FailureMode;
    network_failure_mode?: FailureMode;
  };
  execution?: {
    cloud_model?: boolean;
    local_fallback?: boolean;
  };
}

export function createTask(input: CreateTaskInput) {
  return request(
    "/api/v1/tasks",
    z.object({ task_id: z.string(), status: z.string(), stream_url: z.string() }),
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function listTasks(): Promise<Task[]> {
  return request("/api/v1/tasks", z.array(taskSchema));
}

export function getTask(taskId: string): Promise<Task> {
  return request(`/api/v1/tasks/${taskId}`, taskSchema);
}

export function startTask(taskId: string): Promise<Task> {
  return request(`/api/v1/tasks/${taskId}/start`, taskSchema, { method: "POST" });
}

export function disconnectTask(taskId: string, localModelId?: string): Promise<Task> {
  return request(`/api/v1/tasks/${taskId}/disconnect`, taskSchema, {
    method: "POST",
    body: JSON.stringify({ local_model_id: localModelId ?? null }),
  });
}

export function reconnectTask(taskId: string): Promise<Task> {
  return request(`/api/v1/tasks/${taskId}/reconnect`, taskSchema, { method: "POST" });
}

export function getTimeline(taskId: string): Promise<LedgerEvent[]> {
  return request(`/api/v1/tasks/${taskId}/timeline`, z.array(ledgerEventSchema));
}

export function getCheckpoint(taskId: string): Promise<Checkpoint | null> {
  return request(`/api/v1/tasks/${taskId}/checkpoint`, checkpointSchema.nullable());
}

export function getCapsule(taskId: string): Promise<Capsule | null> {
  return request(`/api/v1/tasks/${taskId}/capsule`, capsuleSchema.nullable());
}

export function getEffects(taskId: string) {
  return request(`/api/v1/tasks/${taskId}/effects`, z.array(canonicalEffectSchema));
}

export function getEffectDetail(taskId: string, effectId: string): Promise<EffectDetail> {
  return request(`/api/v1/tasks/${taskId}/effects/${effectId}`, effectDetailSchema);
}

export function getReconciliation(taskId: string): Promise<ReconciliationRun[]> {
  return request(`/api/v1/tasks/${taskId}/reconciliation`, z.array(reconciliationRunSchema));
}

// --- Experiments ---------------------------------------------------------

export function listScenarios(): Promise<ScenarioSummary[]> {
  return request("/api/v1/experiments/scenarios", z.array(scenarioSummarySchema));
}

export interface RunExperimentsInput {
  mode: "all" | "scenario" | "baselines";
  scenario_name?: string;
}

export function runExperiments(input: RunExperimentsInput): Promise<ExperimentRun[]> {
  return request(`/api/v1/experiments/run`, z.array(experimentRunSchema), {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function listExperiments(): Promise<ExperimentRun[]> {
  return request("/api/v1/experiments", z.array(experimentRunSchema));
}

export function getExperiment(experimentId: string): Promise<ExperimentRun> {
  return request(`/api/v1/experiments/${experimentId}`, experimentRunSchema);
}

export function getExperimentReport(experimentId: string): Promise<ExperimentReport> {
  return request(`/api/v1/experiments/${experimentId}/report`, experimentReportSchema);
}

// --- Dev (only reachable when the backend has dev routes enabled) -------

export function devReset(): Promise<void> {
  return requestVoid("/api/v1/dev/reset", { method: "POST" });
}

export function devSetFailureMode(
  taskId: string,
  toolFailureMode: FailureMode,
): Promise<void> {
  return requestVoid("/api/v1/dev/failure-mode", {
    method: "POST",
    body: JSON.stringify({ task_id: taskId, tool_failure_mode: toolFailureMode }),
  });
}
