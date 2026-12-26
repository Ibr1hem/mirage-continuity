"use client";

import { Panel } from "@/components/Panel";
import { StatusBadge } from "@/components/StatusBadge";
import { useExperiments, useScenarios, useSystemModels, useSystemStatus, useTasks } from "@/lib/queries";
import { modelHealthTone } from "@/lib/status-colors";

const NON_TERMINAL = new Set([
  "CREATED",
  "INTERPRETING",
  "PLANNING",
  "RUNNING_CLOUD",
  "CHECKPOINTING",
  "HANDOFF_PENDING",
  "RUNNING_LOCAL",
  "RECONNECTING",
  "RECONCILING",
]);

/** Spec section 40.6. "Current failure mode" has no single global reading
 * once scenario config moved to per-task (spec section 37) - shown here
 * as the most recently *run* scenario's configured tool failure mode,
 * labeled honestly rather than implied to be a live global toggle. */
export default function SystemStatusPage() {
  const status = useSystemStatus();
  const models = useSystemModels();
  const tasks = useTasks();
  const experiments = useExperiments();
  const scenarios = useScenarios();

  const activeTaskCount = (tasks.data ?? []).filter((t) => NON_TERMINAL.has(t.status)).length;
  const mostRecentRun = experiments.data?.[experiments.data.length - 1];
  const lastScenario = scenarios.data?.find((s) => s.name === mostRecentRun?.scenario_name);

  return (
    <div className="flex flex-col gap-4">
      <Panel title="Model Health">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="border border-graphite-700 p-3">
            <div className="mb-1 flex items-center justify-between">
              <span className="text-xs text-gray-500">Cloud model</span>
              {models.data && (
                <StatusBadge
                  label={models.data.cloud.available ? "available" : "unavailable"}
                  tone={modelHealthTone(models.data.cloud.available)}
                />
              )}
            </div>
            <p className="text-sm text-gray-200">{models.data?.cloud.model_id ?? "…"}</p>
            {models.data?.cloud.error && <p className="mt-1 text-xs text-conflict">{models.data.cloud.error}</p>}
            {models.data?.cloud.latency_ms != null && (
              <p className="mt-1 text-xs text-gray-500">{models.data.cloud.latency_ms}ms</p>
            )}
          </div>
          <div className="border border-graphite-700 p-3">
            <div className="mb-1 flex items-center justify-between">
              <span className="text-xs text-gray-500">Local (Ollama) model</span>
              {models.data && (
                <StatusBadge
                  label={models.data.local.available ? "available" : "unavailable"}
                  tone={modelHealthTone(models.data.local.available)}
                />
              )}
            </div>
            <p className="text-sm text-gray-200">{models.data?.local.model_id ?? "…"}</p>
            {models.data?.local.error && <p className="mt-1 text-xs text-conflict">{models.data.local.error}</p>}
            {models.data?.local.latency_ms != null && (
              <p className="mt-1 text-xs text-gray-500">{models.data.local.latency_ms}ms</p>
            )}
          </div>
        </div>
      </Panel>

      <Panel title="System">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="border border-graphite-700 p-3">
            <p className="text-[10px] uppercase tracking-widest text-gray-500">Database</p>
            <p className={`text-sm font-medium ${tasks.isError ? "text-conflict" : tasks.isSuccess ? "text-verified" : "text-gray-400"}`}>
              {tasks.isError ? "unreachable" : tasks.isSuccess ? "reachable" : "checking…"}
            </p>
            <p className="mt-1 truncate text-xs text-gray-500">{status.data?.database_url}</p>
          </div>
          <div className="border border-graphite-700 p-3">
            <p className="text-[10px] uppercase tracking-widest text-gray-500">Active tasks</p>
            <p className="text-lg font-semibold text-gray-100">{activeTaskCount}</p>
          </div>
          <div className="border border-graphite-700 p-3">
            <p className="text-[10px] uppercase tracking-widest text-gray-500">Environment</p>
            <p className="text-sm font-medium text-gray-200">{status.data?.env ?? "…"}</p>
            <p className="mt-1 text-xs text-gray-500">
              dev routes: {status.data?.dev_routes_enabled ? "enabled" : "disabled"}
            </p>
          </div>
          <div className="border border-graphite-700 p-3">
            <p className="text-[10px] uppercase tracking-widest text-gray-500">Last simulated failure mode</p>
            <p className="text-sm font-medium text-gray-200">{lastScenario?.tool_failure_mode ?? "(none run yet)"}</p>
            {mostRecentRun && <p className="mt-1 truncate text-xs text-gray-500">{mostRecentRun.scenario_name}</p>}
          </div>
        </div>
      </Panel>
    </div>
  );
}
